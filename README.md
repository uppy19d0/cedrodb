# CedroDB

<img src="docs/assets/cedrodb-logo.png" alt="CedroDB logo" width="160" />

**Local storage for agent checkpoints, searchable memory and recoverable work.**

CedroDB is an embedded database with a Rust engine and native Node.js/TypeScript and Python libraries. Save an agent checkpoint and its document/outbox writes in one transaction, reject stale checkpoint revisions, and retrieve local memory using text, supplied embeddings or both. Documents, jobs, backups and a durable changefeed share one storage format.

**CedroDB is a serious pre-1.0 public product.** It is delivered through tested releases with an explicit local-first scope and a stable operational toolkit. Review the single-process and memory boundaries against your workload; CedroDB makes no blanket superiority claims against SQLite, MDBX, UnQLite or DuckDB.

[CLI commands](docs/cli.md) · [Performance tools](docs/performance.md) · [Installation guide](docs/installation.md) · [Agents and retrieval](docs/agents.md) · [Research](docs/ai-research.md) · [Node API](bindings/node/README.md) · [Python API](bindings/python/README.md) · [Backups](docs/backups.md) · [Recipes](docs/use-cases.md) · [Local jobs](docs/jobs.md) · [Changelog](CHANGELOG.md) · [Road to 1.0](docs/roadmap.md) · [Live examples](https://www.ltavarez.me/labs/cedrodb)

## Quick start

```sh
npm install cedrodb@0.9.1        # Node.js 18+
python -m pip install cedrodb==0.9.1   # Python 3.9+
```

```python
from cedrodb import Database

with Database('./app.cedro') as db:
    notes = db.collection('notes')
    notes.put_many({'a': {'state': 'pending'}, 'b': {'state': 'sent'}})
    notes.create_index('state')
    page = notes.find_page([{'field': 'state', 'op': 'eq', 'value': 'pending'}])
    print(page['records'])
```

For Node.js see the [quick start](https://github.com/uppy19d0/cedrodb/blob/main/bindings/node/README.md#quick-start).

> **What it is not**
>
> - **Single process.** One open handle owns a database directory; there is no multi-process access, server or replication.
> - **Data in RAM.** All live documents and indexes are held in memory (default state limit 64 MiB); it cannot hold more data than fits in memory, and reopening replays the whole log.
> - **Public 0.x scope.** Review on-disk and API compatibility when upgrading; use the release notes and run restore drills for important data.
> - **Durable by default, at a cost.** Every commit calls `fsync` (`sync_all`) before it becomes visible; this protects against process kill, not a guarantee against every power-loss or hardware fault.
> - **No SQL.** Choose SQLite or another mature database when you need SQL, multi-process access or data larger than memory.
>
> Measured comparison, including where SQLite wins (reopen time, peak memory): [docs/benchmarks.md](https://github.com/uppy19d0/cedrodb/blob/main/docs/benchmarks.md) (written in Spanish). Single machine, synthetic data; not a general claim.

## Application fit

| Application | CedroDB provides | The application still owns |
| --- | --- | --- |
| Local assistants and agent tools | Revision-fenced checkpoints, atomic state/results/outbox writes, text/vector/hybrid retrieval | Models, embeddings, tool authorization, context selection and execution orchestration |
| Offline forms and desktop tools | JSON documents, consistent backup files and checked restoration | Validation, encryption, off-device copies and conflict resolution |
| Local integrations | A document and outbox event in one atomic batch; durable resume cursors | Delivery, checkpoints and destination deduplication |
| Background reports and deferred imports | Persistent jobs, leased ownership, retries and atomic result writes | Worker lifecycle, capacity, recovery scheduling and external idempotency |
| Small catalogs and operational tools | JSON Pointer filters, equality indexes and keyset pages | Schema, index recreation after opening and a memory budget |
| Maintenance before upgrades | Full-history backups and integrity checks without silent repair | Scheduling, restore drills and retention |

One open handle owns a database directory. Operations within it serialize through a mutex and all live documents remain in RAM. Choose an established database when you need mature production guarantees, SQL, multi-process access or data larger than the available memory.

## Install

Install Node.js from [npm](https://www.npmjs.com/package/cedrodb/v/0.9.1):

```sh
npm install cedrodb@0.9.1
```

Install Python from [PyPI](https://pypi.org/project/cedrodb/0.9.1/). Pip selects a compatible wheel when available; direct release downloads remain available from [the platform selector](https://www.ltavarez.me/labs/cedrodb).

```sh
python -m pip install cedrodb==0.9.1
```

Python supports 3.9+; its source distribution needs Rust 1.85+ and a platform linker. Node supports 18+, includes binaries for macOS ARM64/x64, Linux x64 with compatible glibc and Windows x64, and needs Rust 1.88+ for its source fallback. [Distribution details](docs/native-libraries.md).

## Docker CLI

Build the CLI image from this checkout and check its native runtime:

```sh
docker build -t cedrodb:0.9.1 .
docker run --rm cedrodb:0.9.1 doctor
```

Use a volume mounted at `/data` to persist databases. See the
[Docker guide](docs/docker.md) for commands, backups and Docker Hub publishing.
The image runs the CLI; it does not start a network server.

## Python integration client

CedroDB is the database; **cedrodb-client** is an optional, separately versioned
Python integration layer. Its `RagClient` splits text, calls your batch embedding
function, indexes documents and builds bounded context with numbered citations.
It uses CedroDB 0.9.1+ and does not provide an LLM or another storage engine.

The public 0.1.0 client is available from `clients/python` and as a wheel
on [the project page](https://www.ltavarez.me/cedrodb#python-client). It is not
published on PyPI or preinstalled in Docker image 0.9.1.

```sh
python -m pip install ./clients/python
```

[Client API, embedding adapter and examples](clients/python/README.md).

## Local RAG: from documents to cited context

CedroDB stores chunks, metadata and application-supplied embeddings. Its Python
`RagIndex` helper replaces a source atomically and retrieves passages with source
references using text, vector or hybrid search. Your application extracts and
splits documents, generates embeddings, chooses context and calls the LLM.

Use it for a bounded local knowledge base, agent memory and recoverable ingestion
work. Checkpoints, persistent jobs and verified backups share the same Rust
engine. Retrieval is exact and live data stays in RAM; benchmark your corpus and
plan around the documented single-process limits.

- [RAG tutorial and runnable Python example](docs/rag.md)
- [Docker Hub: CLI for AMD64 and ARM64](https://hub.docker.com/r/uppython19/cedrodb)
- [Docker Hub: Dashboard for AMD64 and ARM64](https://hub.docker.com/r/uppython19/cedrodb-dashboard)
- [Docker Hub overview source](docs/docker-hub.md)

## Diagnose queries and memory retrieval

Inspect the live owner handle, then execute a query with an actual plan and native timing:

```python
report = db.diagnostics()
profile = db.collection('support-memory').profile_search(
    text='refund policy',
    filters=[{'field': 'tenant', 'op': 'eq', 'value': 'shop-1'}],
)
print(profile['elapsed_micros'], profile['plan'])
print(report['session'])
```

The Node equivalents are `db.diagnostics()`, `collection.profileQuery(options)` and
`collection.profileSearch(options)`. Profiles include the ordinary result page;
they execute once and do not append a log transaction. Session counters cover
queries, searches and nonempty shared commit attempts; they reset on reopening.

Run the included Python tools against an isolated temporary workload:

```sh
python -m cedrodb doctor
python -m cedrodb benchmark --records 1000 --iterations 30
```

The benchmark checks result equality before reporting timings, compares actual
scan work with/without an equality index, and records native/SDK latency samples,
batch writes, index construction and reopening. It opens no application database.
[Metric definitions, monitoring and methodology](docs/performance.md).

## Save a document and its event together

```js
import { Database } from 'cedrodb';

const db = new Database('./orders.cedro'); // A directory.
try {
  db.batch([
    { kind: 'put', collection: 'orders', key: 'order:1',
      value: { status: 'paid', amount: 120 } },
    { kind: 'put', collection: 'outbox', key: 'event:1',
      value: { type: 'order.paid', orderId: 'order:1' } },
  ]);
  db.collection('orders').createIndex('status');
  const paid = db.collection('orders').findPage({
    filters: [{ field: 'status', op: 'eq', value: 'paid' }],
  });
  const changes = db.changes({ since: 0, limit: 50 });
  console.log(paid.records, changes.nextCursor);
} finally {
  db.close();
}
```

Persist a consumer cursor after processing. A crash between delivery and checkpoint persistence can cause delivery again. Consumers must be idempotent; no exactly-once external effects are promised.

## Back up before upgrading an offline application

```python
from cedrodb import Database

with Database('./field-data.cedro') as db:
    db.collection('forms').put('form:1', {'status': 'draft', 'site': 'SDQ'})
    report = db.verify()
    db.backup('./before-upgrade.cedrobak')  # Must not exist.

Database.restore_backup('./before-upgrade.cedrobak', './restored.cedro')
with Database('./restored.cedro') as restored:
    assert restored.collection('forms').get('form:1')['site'] == 'SDQ'
```

Backups preserve the complete log and transaction cursors. The versioned container checks its expected length and CRC32; restoration validates it before creating a new destination. CRC32 detects accidental corruption, not malicious modification. Backup and verification hold the engine mutex. [Recovery procedures and limits](docs/backups.md).

## Search memory and save agent progress

```python
from cedrodb import Database

with Database('./assistant.cedro') as db:
    memory = db.collection('support-memory')
    memory.put('refund-policy', {
        'text': 'Refunds are available within 30 days.',
        'embedding': [1.0, 0.0],  # Synthetic demo; supply real embeddings.
        'model': 'demo-v1', 'tenant': 'shop-1',
    })
    page = memory.search(
        text='refund', vector=[1.0, 0.0],
        filters=[{'field': 'tenant', 'op': 'eq', 'value': 'shop-1'},
                 {'field': 'model', 'op': 'eq', 'value': 'demo-v1'}],
    )
    agents = db.agent('support')
    previous = agents.get('conversation:42')
    saved = agents.checkpoint(
        'conversation:42', {'memory_keys': [hit['key'] for hit in page['hits']]},
        expected_revision=previous['revision'] if previous else None,
        operations=[{'kind': 'put', 'collection': 'outbox',
                     'key': 'conversation:42:answer',
                     'value': {'type': 'answer.ready'}}],
    )
    assert saved['applied']
```

A stale revision changes neither the checkpoint nor its outbox writes. Text search uses BM25, vector search uses exact cosine similarity, and hybrid search combines both rankings using reciprocal rank fusion. Filters run before scoring; equality indexes can narrow the scan. Exceeding the scan budget returns an error rather than a partial top-k. Your application supplies embeddings; CedroDB makes no model or network calls. [Full contracts and boundaries](docs/agents.md). For document ingestion and citation-ready retrieval in Python, see the [local RAG guide](docs/rag.md).

## Features in 0.7

- JSON documents, explicit collection/key names and atomic cross-collection batches.
- Versioned append-only frames with length checks, CRC32 and `sync_all` before changes become visible.
- Incomplete-tail recovery; complete corrupted frames produce an error.
- AND filters (`eq`, `ne`, `gt`, `gte`, `lt`, `lte`, `exists`), nested JSON Pointers, equality indexes and ordered keyset pages.
- Atomic compare-and-exchange, numeric aggregates and operational statistics.
- [Conditional cross-document batches](docs/conditional-batches.md) for guarded stock reservations and idempotent request keys.
- Durable changefeed with complete transactions and bounded encoded pages.
- Read-only integrity checks, consistent full-history backup files and validated restoration without overwriting existing destinations.
- Persistent [local job queues](docs/jobs.md): priorities, scheduling, leases, retry limits, stale-worker fencing and atomic result acknowledgements.
- Scoped agent checkpoints with revision checks and atomic document/outbox operations.
- Text/BM25, exact vector/cosine and hybrid/RRF retrieval with metadata prefilters, deterministic ties and explicit scan budgets.
- Exact floating-point parsing across replay, backups and SDK JSON boundaries.
- Collection/index inventory, content limits, session counters and query/search profiles with actual candidate/scan work.
- Isolated Python benchmark and runtime diagnostic commands.
- Native SDKs, TypeScript ESM/CommonJS types, Python type hints and shared Node/Python storage.

Indexes are session-local: recreate them after opening. Separate calls/pages do not share a snapshot. APIs are synchronous; use a worker for disk-heavy work when the application's main thread must stay responsive.

## Resource and compatibility boundaries

| Default encoded-content limit | Value |
| --- | --- |
| Document | 1 MiB |
| Transaction payload | 16 MiB |
| Live state | 64 MiB |
| JSON depth | 64 levels |
| Query page | 1–1,000 records |
| Equality indexes per handle | 64 |

These are not RSS limits: maps, indexes, decoded JSON, result copies and temporary verification state consume additional RAM. Changefeed offsets use eight bytes per transaction. The log/backups retain history; compaction and automatic retention are not implemented.

JavaScript rejects unsafe integers instead of rounding Rust/Python data. Python supports integers in [-2^63, 2^64−1]. Structural equality treats exactly equivalent integer/float values within ±2^53 alike, with booleans distinct. Aggregates use `f64` and can lose integer precision above 2^53; use an appropriate exact representation for accounting.

The 0.6 log remains compatible with 0.2. Backup containers are separate. See [architecture](docs/architecture.md), [migration notes](docs/migrations.md) and [benchmark protocol](docs/benchmarks.md).

SQL, MVCC, replication, encryption, multi-process database access and a C ABI are not implemented. Durability depends on OS/filesystem/device synchronization. A commit I/O failure poisons the handle: close/reopen to resolve the uncertain outcome before retrying. Process-kill tests do not certify physical power-loss behavior.

## Build and contribute

```sh
cargo test --locked
cargo clippy --locked --all-targets -- -D warnings
cargo run --locked --example portfolio_demo
```

The core currently targets Rust 1.74+; SDK source builds require the higher versions above. Rust is not published on crates.io; use a local path dependency. The [roadmap](docs/roadmap.md) defines the evidence gates for 1.0. Crash recovery tests, malformed-input cases and interoperability reproductions are especially useful contributions.

## License

MIT. Dependencies retain their respective licenses.
