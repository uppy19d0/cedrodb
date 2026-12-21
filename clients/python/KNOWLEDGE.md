# Local RAG and retrieval inspection

Client 0.2.0. Use Python 3.11 in a virtual environment
from the CedroDB checkout. The downloadable 0.1.0 wheel only exposes RagClient.

```sh
python -m pip install './clients/python[files,server]'
ollama pull nomic-embed-text
cedro-knowledge --db ./support ingest ./documents
cedro-knowledge --db ./support serve
```

Start Ollama locally first. Put trusted UTF-8 Markdown, text, CSV with
headers, saved HTML or text PDFs in documents. The reader skips unsupported
extensions in directories. Scanned PDFs require external OCR. Input size is
limited to 8 MiB per file. PDF decompression can consume more memory.
Use a dedicated corpus per directory. Relative paths identify sources.
Reimporting replaces one source at a time. Earlier files remain committed
on failure. Remove missing sources explicitly with delete_document.

For HTTPS ingestion call `db.ingest_web(url, fetch_html=fetch)` with a trusted
application fetcher returning HTML bytes. Restrict hosts and redirects, use
timeouts and enforce a streaming limit of 8 MiB. Avoid URLs with secrets as
the URL becomes a stored citation. The REST interface cannot fetch URLs.

Open http://127.0.0.1:8787 for the Spanish inspector or /docs for REST.
POST /search accepts `{"question":"Refund terms","mode":"hybrid","limit":5}`.
The inspector shows returned candidates, channel scores and exclusions from
the character budget. Retrieval time includes embedding. Scores depend on
the mode. They are not probabilities. /metrics exposes a Prometheus histogram
for Grafana, with mode as its only application label.

The server has no authentication. Keep it on loopback on a trusted machine.
Every local process with access can query the corpus. Stop the server before
opening the same database from Python, MCP or Dashboard.

## Python

```python
from cedrodb_client import KnowledgeBase

with KnowledgeBase("./support") as db:
    report = db.inspect("Refund terms", max_chars=3000)
    print(report["context"], report["citations"])
    # Optional generation after running ollama pull llama3.2
    print(db.ask("Refund terms", model="llama3.2")["answer"])
```

Check model citations against the returned sources. Generated answers can
be wrong. Pin the embedding model revision and dimensions when deploying.
The default uses nomic-embed-text with 768 dimensions on localhost port 11434.
Supply embed, model and dimensions together to change providers. Use a
different model identifier when changing the vector space.

Pass rerank(question, texts) to inspect as a callable returning one finite
score per passage. The client retrieves up to three times the requested
limit, then sorts descending and packs whole passages.

## Optional integrations

Install the corresponding extras from the checkout.

- `[mcp]` exposes a single read tool via `cedro-knowledge --db /absolute/path mcp`
  over stdio. Only connect trusted clients with access to the full corpus.
- `[frameworks]` provides `from cedrodb_client.tools import langchain, llama_index`.
  Call `langchain(db).invoke(question)` or `llama_index(db).retrieve(question)`.
- `[ann]` may require a C++ compiler. Run `db.build_ann()` followed by
  `db.approximate(question, limit=5)`. HNSW uses additional RAM, is unfiltered
  and must be rebuilt after any write or reopen. Use exact retrieval when
  metadata filters are required. Evaluate recall on your own dataset.

## Export current passages

`db.export_live_corpus("current.bak")` exports the selected corpus into a
new history. It excludes deleted passages, other collections, agent state,
jobs and previous cursors. Keep the original database and its full backup.
Restore with `Database.restore_backup("current.bak", "./new-db")` into a new
directory and verify the content before switching. The export and HNSW
helpers depend on the v1 RagIndex internal schema. Retest on SDK upgrades.
