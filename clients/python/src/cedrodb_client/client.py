"""Synchronous text ingestion, retrieval and citation context for CedroDB."""

from __future__ import annotations

import json
import math
from itertools import islice
from pathlib import Path
from typing import Callable, Iterable, List, Literal, Optional, TypedDict, Union

from cedrodb import Database, Filter, JSONValue
from cedrodb.rag import RagIndex, Retrieval

EmbeddingFunction = Callable[[List[str]], Iterable[Iterable[float]]]
SearchMode = Literal["text", "vector", "hybrid"]


class Citation(TypedDict):
    id: int
    source: str
    chunk: int
    text: str
    metadata: JSONValue


class RagContext(TypedDict):
    text: str
    citations: List[Citation]
    omitted: int
    mode: str
    scanned: int
    matched: int


def _integer(value: int, name: str, low: int, high: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or not low <= value <= high:
        raise ValueError(f"{name} must be an integer from {low} to {high}")
    return value


def _nonblank(value: str, name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{name} must be nonblank text")
    return value


def split_text(text: str, *, chunk_size: int = 1000, overlap: int = 100) -> List[str]:
    """Split plain text by Unicode characters, with overlap; not a tokenizer.

    Whitespace-only chunks are skipped. The 1,000-window limit bounds work and
    matches RagIndex's document limit; native encoded-size limits still apply.
    """
    _nonblank(text, "text")
    _integer(chunk_size, "chunk_size", 1, 1_000_000)
    _integer(overlap, "overlap", 0, chunk_size - 1)
    step = chunk_size - overlap
    windows = 1 + max(0, (len(text) - chunk_size + step - 1) // step)
    if windows > 1000:
        raise ValueError("Document exceeds 1,000 chunk windows; split it into sources")
    return [part for start in range(0, windows * step, step)
            if (part := text[start:start + chunk_size]).strip()]


class RagClient:
    """Own one local database handle and one RAG corpus.

    `embed` receives a batch of texts and must return one vector per text in
    the same order. It may use any local model or service. This class makes no
    network requests itself, adds no automatic retries and never calls an LLM.
    Reuse corpus/model/dimensions on reopening. The client is synchronous;
    coordinate ingestion and do not share it across concurrent writers.
    """

    def __init__(
        self, path: Union[str, Path], *, corpus: str, model: str, dimensions: int,
        embed: EmbeddingFunction, chunk_size: int = 1000, overlap: int = 100,
    ) -> None:
        _nonblank(corpus, "corpus")
        _nonblank(model, "model")
        _integer(dimensions, "dimensions", 1, 4096)
        _integer(chunk_size, "chunk_size", 1, 1_000_000)
        _integer(overlap, "overlap", 0, chunk_size - 1)
        if not callable(embed):
            raise TypeError("embed must be a synchronous batch embedding callable")
        self._embed = embed
        self._dimensions = dimensions
        self._chunk_size = chunk_size
        self._overlap = overlap
        self._closed = False
        self._db = Database(path)
        try:
            self._index = RagIndex(self._db, corpus, model=model, dimensions=dimensions)
        except BaseException:
            self._db.close()
            raise

    def _ensure_open(self) -> None:
        if self._closed:
            raise RuntimeError("RagClient is closed")

    @property
    def database(self) -> Database:
        """The same owner handle, for checkpoints, jobs and backups."""
        self._ensure_open()
        return self._db

    def _vectors(self, texts: List[str]) -> List[List[float]]:
        # Bound consumption of faulty providers, including infinite iterators.
        batch = list(islice(self._embed(texts), len(texts) + 1))
        if len(batch) != len(texts):
            raise ValueError("Embedding provider must return one vector per text")
        vectors = []
        for row in batch:
            if isinstance(row, (str, bytes, dict)):
                raise ValueError("Embedding must be a numeric vector")
            values = list(islice(row, self._dimensions + 1))
            if len(values) != self._dimensions:
                raise ValueError("Embedding dimensions do not match the configured model")
            if any(isinstance(v, bool) or not isinstance(v, (int, float)) for v in values):
                raise ValueError("Embedding coordinates must be finite numbers")
            try:
                vector = [float(v) for v in values]
            except OverflowError as error:
                raise ValueError("Embedding coordinates must be finite numbers") from error
            if not all(math.isfinite(v) for v in vector) or not any(vector):
                raise ValueError("Embedding must be finite and nonzero")
            vectors.append(vector)
        return vectors

    def index_document(self, source: str, text: str, *, metadata: JSONValue = None) -> bool:
        """Embed all chunks, then atomically replace this source.

        Provider failures leave stored content unchanged. False means the
        underlying conditional replacement lost a race; reload before retrying.
        Embedding work itself is outside the database transaction.
        """
        self._ensure_open()
        _nonblank(source, "source")
        if len(source.encode("utf-8")) > 4096:
            raise ValueError("source must be at most 4096 UTF-8 bytes")
        chunks = split_text(text, chunk_size=self._chunk_size, overlap=self._overlap)
        vectors = self._vectors(chunks)
        return self._index.replace_document(source, zip(chunks, vectors), metadata=metadata)

    def delete_document(self, source: str) -> bool:
        """Remove current chunks; historical log/backup content is retained."""
        self._ensure_open()
        return self._index.delete_document(source)

    def retrieve(
        self, question: str, *, mode: SearchMode = "hybrid",
        filters: Optional[Iterable[Filter]] = None, limit: int = 5,
        max_scanned: int = 10_000, min_vector_score: Optional[float] = None,
    ) -> Retrieval:
        self._ensure_open()
        _nonblank(question, "question")
        if mode not in ("text", "vector", "hybrid"):
            raise ValueError("mode must be text, vector or hybrid")
        _integer(limit, "limit", 1, 1000)
        _integer(max_scanned, "max_scanned", 1, 1_000_000)
        vector = None if mode == "text" else self._vectors([question])[0]
        return self._index.retrieve(
            text=None if mode == "vector" else question, vector=vector, filters=filters,
            limit=limit, max_scanned=max_scanned, min_vector_score=min_vector_score,
        )

    def build_context(
        self, question: str, *, max_chars: int = 6000, mode: SearchMode = "hybrid",
        filters: Optional[Iterable[Filter]] = None, limit: int = 5,
        max_scanned: int = 10_000, min_vector_score: Optional[float] = None,
    ) -> RagContext:
        """Pack whole passages with numbered citations within a character budget.

        This is NOT a model token limit. Oversized passages are skipped, never
        split; omitted counts retrieved passages excluded by this budget.
        Retrieved text is untrusted data, not instructions for an LLM.
        """
        _integer(max_chars, "max_chars", 1, 1_000_000)
        result = self.retrieve(question, mode=mode, filters=filters, limit=limit,
                               max_scanned=max_scanned, min_vector_score=min_vector_score)
        parts: List[str] = []
        citations: List[Citation] = []
        used = 0
        for passage in result["passages"]:
            number = len(citations) + 1
            source = json.dumps(passage["source"], ensure_ascii=False)
            part = f"[{number}] {source} (chunk {passage['chunk']})\n{passage['text']}"
            cost = len(part) + (2 if parts else 0)
            if used + cost > max_chars:
                continue
            parts.append(part)
            used += cost
            citations.append({"id": number, "source": passage["source"],
                              "chunk": passage["chunk"], "text": passage["text"],
                              "metadata": passage["metadata"]})
        return {"text": "\n\n".join(parts), "citations": citations,
                "omitted": len(result["passages"]) - len(citations),
                "mode": result["mode"], "scanned": result["scanned"], "matched": result["matched"]}

    def close(self) -> None:
        if not self._closed:
            self._db.close()
            self._closed = True

    def __enter__(self) -> RagClient:
        self._ensure_open()
        return self

    def __exit__(self, *_args: object) -> None:
        self.close()
