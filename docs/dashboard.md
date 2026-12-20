# CedroDB Dashboard

The dashboard is a local web interface for the embedded database. It is deliberately a separate image from the CLI: the CLI stays a short-lived command, while the dashboard owns one database handle and serves a browser UI.

## Run it

```sh
docker volume create cedrodb-data
docker run --rm -v cedrodb-data:/data uppython19/cedrodb:0.9.1 init
docker run --rm -p 8080:8080 -v cedrodb-data:/data uppython19/cedrodb-dashboard:0.1.0
```

Open <http://localhost:8080>. The first dashboard release provides:

- database statistics and collection inventory;
- document browsing with bounded pages;
- text retrieval through CedroDB's BM25 search;
- result scores and raw JSON values;
- a local-only architecture with no hosted data plane.

The dashboard is intended for local development and trusted networks. It currently has no authentication or TLS. Do not expose it directly to the public internet. CedroDB remains an embedded, single-process database, so the dashboard should be the owner of the database directory while it is running.
