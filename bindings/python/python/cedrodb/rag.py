"""Document ingestion and citation-ready retrieval for local RAG."""

from __future__ import annotations

from collections.abc import Mapping
from hashlib import sha256
from itertools import islice
import json
from typing import Iterable, Optional, TypedDict
from uuid import uuid4

from . import (
    Condition, Database, Filter, JSONValue, MISSING, SearchMode, _finite_number,
    _queue_integer, _string,
)

_MAX_CHUNKS = 1000


class Passage(TypedDict):
    key: str
    source: str
    chunk: int
    text: str
    metadata: JSONValue
    score: float
    text_score: Optional[float]
    vector_score: Optional[float]


class Retrieval(TypedDict):
    passages: list[Passage]
    mode: SearchMode
    scanned: int
    matched: int


class RagIndex:
    """Manage a corpus of pre-chunked sources with application-supplied embeddings.

    Reuse the same corpus, model and dimensions when reopening. Use a new model
    identifier for a new embedding revision, even if its dimensions are unchanged.
    """

    def __init__(self, db: Database, corpus: str, *, model: str, dimensions: int):
        self._db = db
        self._dimensions = _queue_integer(dimensions, "dimensions", 1, 4096)
        corpus = _string(corpus, "corpus")
        model = _string(model, "model")
        if not corpus.strip() or not model.strip():
            raise ValueError("corpus and model must not be blank")
        scope = json.dumps([corpus, model, self._dimensions])
        prefix = "cedro-rag-v1:" + sha256(scope.encode("utf-8")).hexdigest()
        self._chunks = db.collection(prefix + ":chunks")
        self._sources = db.collection(prefix + ":sources")

    def _embedding(self, vector: Iterable[float]) -> list[float]:
        if isinstance(vector, (str, bytes, Mapping)):
            raise TypeError("embedding must be an iterable of numbers")
        coordinates = [_finite_number(item, "embedding coordinate")
                       for item in islice(vector, self._dimensions + 1)]
        if len(coordinates) != self._dimensions or not any(coordinates):
            raise ValueError("embedding must match the configured dimensions and be nonzero")
        return coordinates

    def replace_document(
        self,
        source: str,
        chunks: Iterable[tuple[str, Iterable[float]]],
        *,
        metadata: JSONValue = None,
    ) -> bool:
        """Atomically replace a source. Returns False if a concurrent edit won."""
        return self._replace(source, chunks, metadata, deleting=False)

    def delete_document(self, source: str) -> bool:
        """Delete all current chunks of a source. An already absent source succeeds."""
        return self._replace(source, (), None, deleting=True)

    def _replace(
        self,
        source: str,
        chunks: Iterable[tuple[str, Iterable[float]]],
        metadata: JSONValue,
        *,
        deleting: bool,
    ) -> bool:
        source = _string(source, "source")
        if not source.strip() or len(source.encode("utf-8")) > 4096:
            raise ValueError("source must contain nonblank text and at most 4096 UTF-8 bytes")
        source_key = sha256(source.encode("utf-8")).hexdigest()
        previous = self._sources.get(source_key, MISSING)
        if deleting and previous is MISSING:
            return True

        operations = []
        count = 0
        for index, (text, vector) in enumerate(chunks):
            if index >= _MAX_CHUNKS:
                raise ValueError(f"a document supports at most {_MAX_CHUNKS} chunks")
            if not _string(text, "chunk text").strip():
                raise ValueError("chunk text must not be blank")
            operations.append({
                "kind": "put", "collection": self._chunks.name, "key": f"{source_key}:{index}",
                "value": {"source": source, "chunk": index, "text": text, "metadata": metadata,
                          "embedding": self._embedding(vector)},
            })
            count += 1
        if not deleting and count == 0:
            raise ValueError("a document must contain at least one chunk")

        condition: Condition = {
            "kind": "absent", "collection": self._sources.name, "key": source_key,
        }
        if previous is not MISSING:
            condition = {
                "kind": "equals", "collection": self._sources.name, "key": source_key,
                "value": previous,
            }
            for index in range(count, previous["count"]):
                operations.append({"kind": "delete", "collection": self._chunks.name,
                                   "key": f"{source_key}:{index}"})

        source_operation = {"kind": "delete", "collection": self._sources.name, "key": source_key}
        if not deleting:
            source_operation.update(kind="put", value={"count": count, "revision": uuid4().hex})
        operations.append(source_operation)
        return self._db.conditional_batch([condition], operations)["applied"]

    def retrieve(
        self,
        *,
        text: Optional[str] = None,
        vector: Optional[Iterable[float]] = None,
        filters: Optional[Iterable[Filter]] = None,
        limit: int = 5,
        max_scanned: int = 10_000,
        min_vector_score: Optional[float] = None,
    ) -> Retrieval:
        """Return ranked passages with source references and channel scores."""
        page = self._chunks.search(
            text=text,
            vector=None if vector is None else self._embedding(vector),
            filters=filters,
            limit=limit,
            max_scanned=max_scanned,
            min_vector_score=min_vector_score,
        )
        passages = []
        for hit in page["hits"]:
            value = hit["value"]
            passages.append({
                "key": hit["key"], "source": value["source"], "chunk": value["chunk"],
                "text": value["text"], "metadata": value["metadata"], "score": hit["score"],
                "text_score": hit["text_score"], "vector_score": hit["vector_score"],
            })
        return {"passages": passages, "mode": page["mode"],
                "scanned": page["scanned"], "matched": page["matched"]}
