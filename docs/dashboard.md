# CedroDB Dashboard

The dashboard is a local web interface for the embedded database. It is deliberately a separate image from the CLI: the CLI stays a short-lived command, while the dashboard owns one database handle and serves a browser UI.

## Run it

```sh
docker volume create cedrodb-data
docker run --rm -v cedrodb-data:/data uppython19/cedrodb:0.9.1 init
docker run --rm -p 8080:8080 -v cedrodb-data:/data uppython19/cedrodb-dashboard:0.2.0
```

Open <http://localhost:8080>. The first dashboard release provides:

- database statistics and collection inventory;
- document browsing with bounded pages;
- a safe query console for `stats`, `diagnostics`, `find`, `get`, and text `search`;
- a RAG retrieval workspace with ranked evidence and source keys;
- role-based access: `viewer` can inspect, `analyst` can query/search, and `admin` can write;
- a local-only architecture with no hosted data plane.

## Roles and login

Enable authentication with a local admin account:

```sh
docker run --rm -p 8080:8080 \
  -e CEDRODB_ADMIN_USER=admin \
  -e CEDRODB_ADMIN_PASSWORD='use-a-long-password' \
  -v cedrodb-data:/data uppython19/cedrodb-dashboard:0.2.0
```

For multiple users, pass `CEDRODB_USERS_JSON`:

```sh
-e 'CEDRODB_USERS_JSON={"luis":{"password":"...","role":"admin"},"analyst":{"password":"...","role":"analyst"},"reader":{"password":"...","role":"viewer"}}'
```

This dashboard is intended for local development and trusted networks. It has no TLS termination or external identity provider; put it behind your own reverse proxy before using it across an untrusted network. CedroDB remains an embedded, single-process database, so the dashboard should be the owner of the database directory while it is running.

## Docker Compose

Use the repository template to start the official image:

```sh
docker compose -f docker-compose.dashboard.yml up -d
```

The template defaults to `admin` / `admin` only to make a first local boot easy. Change both values in a `.env` file before sharing the port:

```env
CEDRODB_ADMIN_USER=your-admin
CEDRODB_ADMIN_PASSWORD=use-a-long-unique-password
CEDRODB_DASHBOARD_PORT=8080
```

For Internet access, publish it through a reverse proxy with HTTPS and access controls. Do not expose the development port directly.
