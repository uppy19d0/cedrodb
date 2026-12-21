# CedroDB stability contract

CedroDB follows Semantic Versioning. The `1.0.0` release will freeze the public contracts listed here; incompatible changes require a major release.

## Stable surface

- Rust `Database`, collection, query, search, agent, queue, backup and changefeed APIs.
- Node.js and Python bindings, including error codes and JSON shapes.
- CLI commands, `--json` output, exit codes and `cedrodb doctor`.
- The on-disk log and verified backup readers for every released format fixture.
- Docker image behavior, `/data` persistence and documented environment variables.
- The storage baseline documented in [`docs/format-v1.md`](format-v1.md); a new
  incompatible format requires a versioned migration and new fixtures.

## Deliberate boundaries

CedroDB remains an embedded, single-process, local-first database. Live documents and indexes use memory, the log grows until an explicit retention/compaction policy exists, and the engine does not provide SQL, replication, an embedding provider or an LLM. These are product boundaries, not implicit guarantees.

## Release gate

The stable release requires passing the Rust and SDK matrix, clean-environment artifact smoke tests, format fixtures, failure-injection tests, fuzz smoke tests, interoperability checks, security review, a published security policy and reproducible artifact verification. A green unit-test run alone is not sufficient evidence for `1.0.0`.
