<img src="https://raw.githubusercontent.com/uppy19d0/cedrodb/main/docs/assets/cedrodb-logo.png" alt="CedroDB" width="160" />

# CedroDB Dashboard

**Official local web console for CedroDB.**

Explore collections, inspect JSON documents, run safe database operations, monitor engine diagnostics, and retrieve RAG evidence from a professional browser interface. The dashboard opens one local CedroDB database directly; it does not upload documents to a hosted service.

## Quick start

```sh
docker volume create cedrodb-data
docker run --rm -v cedrodb-data:/data uppython19/cedrodb:0.9.1 init
docker run --rm --name cedrodb-dashboard \
  -p 8080:8080 \
  -e CEDRODB_ADMIN_USER=admin \
  -e CEDRODB_ADMIN_PASSWORD='change-this-password' \
  -v cedrodb-data:/data \
  uppython19/cedrodb-dashboard:0.2.2
```

Open **http://localhost:8080** and sign in with the credentials you configured.

### Docker Compose

The repository includes `docker-compose.dashboard.yml`:

```sh
docker compose -f docker-compose.dashboard.yml up -d
```

For a first local boot it defaults to `admin` / `admin`. This is intentionally convenient, not secure. Create a `.env` file and change both values before sharing or publishing the port:

```env
CEDRODB_ADMIN_USER=your-admin
CEDRODB_ADMIN_PASSWORD=use-a-long-unique-password
CEDRODB_DASHBOARD_PORT=8080
```

## What is included

- **Overview:** document count, collections, log size, cursor position and collection health.
- **Collections:** browse bounded pages of JSON documents and inspect raw values.
- **Query Console:** run `stats`, `diagnostics`, `find`, `get` and text `search` operations against native CedroDB APIs.
- **RAG Search:** retrieve ranked evidence with BM25 scores and source keys before calling your LLM.
- **Diagnostics:** inspect query, search and commit counters plus runtime limits.
- **Responsive interface:** desktop navigation and mobile bottom navigation.

## Roles

Configure one administrator with `CEDRODB_ADMIN_USER` and `CEDRODB_ADMIN_PASSWORD`, or configure several local users with `CEDRODB_USERS_JSON`:

```sh
-e 'CEDRODB_USERS_JSON={"owner":{"password":"...","role":"admin"},"analyst":{"password":"...","role":"analyst"},"reader":{"password":"...","role":"viewer"}}'
```

| Role | Permissions |
| --- | --- |
| `viewer` | Overview, collections, documents and diagnostics |
| `analyst` | Viewer permissions plus query console and RAG search |
| `admin` | Analyst permissions plus database writes through the API |

If no credentials are configured, the console runs in local unauthenticated mode. Use authentication whenever the port is reachable beyond your own machine.

## Platforms and persistence

The image is published as a multi-platform manifest for **linux/amd64** and **linux/arm64**. Docker Desktop selects the correct variant on Windows and macOS; Docker Engine does the same on Linux. Mount `/data` to keep the database after the container exits.

The dashboard owns the database handle while it is running. Do not open the same database directory from another process at the same time: CedroDB is an embedded, single-process database.

## Security scope

This image provides local role-based login and HTTP-only sessions. It does not terminate TLS and does not integrate with an external identity provider. For a shared environment, place it behind a reverse proxy with HTTPS, network access controls and your organization’s identity layer.

## Español

**Dashboard web oficial para CedroDB.** Explora colecciones, documentos JSON, diagnósticos, queries y evidencia para RAG desde el navegador. La interfaz abre una base local directamente y no sube tus datos a un servicio externo.

```sh
docker volume create cedrodb-data
docker run --rm -v cedrodb-data:/data uppython19/cedrodb:0.9.1 init
docker run --rm --name cedrodb-dashboard -p 8080:8080 \
  -e CEDRODB_ADMIN_USER=admin \
  -e CEDRODB_ADMIN_PASSWORD='cambia-esta-clave' \
  -v cedrodb-data:/data \
  uppython19/cedrodb-dashboard:0.2.2
```

Abre **http://localhost:8080**. Los roles son `viewer` (lectura), `analyst` (queries y búsqueda RAG) y `admin` (acceso completo). Usa `/data` como volumen persistente y coloca la imagen detrás de HTTPS si la expones fuera de tu equipo.

El archivo `docker-compose.dashboard.yml` permite definir las credenciales desde `.env`. Por comodidad, el valor inicial es `admin` / `admin`; cámbialo siempre antes de publicar el puerto en Internet. Usa un reverse proxy con HTTPS, control de acceso y una red privada.

## Project links

- [CedroDB CLI and SDK image](https://hub.docker.com/r/uppython19/cedrodb)
- [Source code and issues](https://github.com/uppy19d0/cedrodb)
- [Dashboard documentation](https://github.com/uppy19d0/cedrodb/blob/main/docs/dashboard.md)
- [RAG guide](https://github.com/uppy19d0/cedrodb/blob/main/docs/rag.md)
- [Product page](https://www.ltavarez.me/cedrodb)

License: [MIT](https://github.com/uppy19d0/cedrodb/blob/main/LICENSE).
