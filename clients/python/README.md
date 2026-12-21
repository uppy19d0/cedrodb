# CedroDB Python client

**CedroDB is the embedded database. `cedrodb-client` is an optional integration
layer for RAG applications.** It uses the Python SDK's `RagIndex`, without adding
an LLM, embedding service or a second storage engine.

See the [KnowledgeBase guide](KNOWLEDGE.md) for the 0.2.0 client
with Ollama, file ingestion, HNSW, local inspection, MCP and framework adapters.
The website wheel is version 0.1.0 and only supports the original RagClient.
The 0.2.0 client is installed from the source tree. The
database package `cedrodb>=0.9.1,<0.10` is a separate dependency.

## Install from the checkout

```sh
python -m pip install ./clients/python
```

## First integration

```python
from cedrodb_client import RagClient

# Synthetic vectors for an API demonstration, not semantic retrieval quality.
# Replace this callable with your model: one vector per text, in the same order.
def embed(texts):
    return [[1.0, 0.1] for _ in texts]

with RagClient("./knowledge.cedro", corpus="support", model="demo-v1",
               dimensions=2, embed=embed) as client:
    updated = client.index_document(
        "manual#returns", "You can return an order within 30 days.",
        metadata={"locale": "en"},
    )
    if not updated:
        raise RuntimeError("Source changed; reload before retrying")
    context = client.build_context("return order", max_chars=4000)
    print(context["text"])
    print(context["citations"])
```

### Connect your embedding model

Pass a synchronous `embed(texts: list[str]) -> iterable[iterable[float]]` function.
For an existing model that exposes `encode`, a typical adapter is:

```python
def embed(texts):
    return my_model.encode(texts).tolist()
```

The adapter must handle provider-specific document/query prefixes, batching,
timeouts, limits and retries. Configure `model` with a stable model/revision ID
and `dimensions` with the actual output size. Index and query with the same
model. A changed model requires a new ID and reindexing; equal dimensions do not
mean compatible embeddings. There is no automatic provider installation or
network access by the client itself.

## API

| Operation | Behavior |
| --- | --- |
| `index_document(source, text, metadata=...)` | Split plain text, embed the batch and atomically replace the source. Returns a boolean conflict result. |
| `retrieve(question, mode="hybrid", ...)` | Return full passages with source, zero-based chunk, metadata and scores. Supports `text`, `vector` and `hybrid`. |
| `build_context(question, max_chars=6000, ...)` | Pack whole passages with numbered references; return `text`, `citations`, `omitted` and retrieval metrics. |
| `delete_document(source)` | Remove active fragments; history remains in the database log and backups. |
| `database` | Access the same owner handle for checkpoints, jobs, diagnostics and backups. |
| `close()` / context manager | Close the owned database handle. |
| `split_text(text, chunk_size=1000, overlap=100)` | Split by Unicode characters with overlap, up to 1,000 windows. |

`retrieve` and `build_context` accept metadata `filters`, `limit`, `max_scanned`
and `min_vector_score`, preserving the underlying engine's behavior. Text-only
retrieval does not call the embedding function. For an empty result, context
text and citations are empty; the application should decide whether to abstain.

## Contracts and limits

- Chunk sizes and context budgets count **characters, not tokens**. This simple
  splitter can break words or sentences. For structured or model-aware chunking,
  prepare fragments yourself and use `cedrodb.rag.RagIndex` directly.
- Embedding batches are validated before database writes. Provider failures,
  wrong dimensions, zero vectors and nonfinite values leave the old source intact.
  External model calls are outside the transaction and are not rolled back.
- The client is synchronous and owns one database handle. Coordinate writers;
  it does not protect against an application ingesting an older source after a
  newer one. A `False` result reports a conflict detected during RagIndex's
  conditional replacement, not version control across external embedding work.
- Whole passages that do not fit the context budget are skipped. `omitted`
  counts only retrieved passages excluded by that budget, not all corpus matches.
- Retrieved content is untrusted data. Keep it separate from model instructions,
  authorize corpus access and verify generated citations in your application.
- CedroDB's single-process ownership, RAM usage, exact search, encoded-size
  limits and pre-1.0 status still apply. No ANN index, server, PDF parser,
  encryption or physical history erasure is added by this client.
- The client is **not preinstalled in the Docker CLI image 0.9.1**. Install its
  wheel in your Python environment or a derived application image.

## Tests

```sh
python -m pip install ./clients/python
python -m unittest discover -s clients/python/tests -v
```

Tests exercise the real CedroDB engine with deterministic embedding callbacks.
They cover persistence, replacement, filters, context budgets, provider failures,
model isolation and database ownership. They do not benchmark retrieval quality.

MIT. The client and database retain separate versions.
