<img src="https://raw.githubusercontent.com/uppy19d0/cedrodb/main/docs/assets/cedrodb-logo.png" alt="CedroDB" width="160" />

# CedroDB

**Base de datos local para documentos, RAG y estado de agentes.**

Embedded Rust storage for local RAG, hybrid retrieval, agent checkpoints and persistent jobs. Python CLI image for Linux AMD64 and ARM64.

CedroDB guarda documentos JSON y permite buscarlos por texto, por vectores o combinando ambos. Su motor Rust se integra en aplicaciones Python y Node.js. Esta imagen incluye el SDK de Python y la CLI: ejecuta un comando y termina. No levanta un servidor HTTP ni necesita publicar puertos.

[Página del proyecto](https://www.ltavarez.me/cedrodb) · [Código y soporte](https://github.com/uppy19d0/cedrodb) · [CLI](https://github.com/uppy19d0/cedrodb/blob/main/docs/cli.md) · [Guía RAG](https://github.com/uppy19d0/cedrodb/blob/main/docs/rag.md)

---

# English

Official Docker Hub repositories: [CLI/database](https://hub.docker.com/r/uppython19/cedrodb) and [Dashboard](https://hub.docker.com/r/uppython19/cedrodb-dashboard).

**Local database for documents, RAG, and agent state.**

CedroDB is an embedded Rust database for local retrieval-augmented generation, hybrid search, agent checkpoints, persistent jobs, and verifiable backups. It stores JSON documents and searches them with full-text BM25, exact cosine similarity, or Reciprocal Rank Fusion (RRF). The Docker image includes the Python SDK and CLI; it runs a command and exits, with no HTTP server or exposed ports.

## Quick start

Tag `0.9.1` supports **linux/amd64** and **linux/arm64**. Docker selects the right architecture automatically. On Windows, use Docker Desktop with Linux containers. On macOS, use Docker Desktop on Intel or Apple Silicon. On Linux, use Docker Engine.

```sh
docker pull uppython19/cedrodb:0.9.1
docker run --rm uppython19/cedrodb:0.9.1 --version
docker volume create cedrodb-data
docker run --rm -v cedrodb-data:/data uppython19/cedrodb:0.9.1 init
docker run --rm -v cedrodb-data:/data uppython19/cedrodb:0.9.1 stats
```

Keep the same volume for subsequent commands. The default database is `/data/db`; without a volume, data disappears when the container is removed.

## Dashboard web (optional)

Run the separate dashboard image when you want a browser interface similar to a lightweight OpenSearch Dashboard:

```sh
docker run --rm -p 8080:8080 -v cedrodb-data:/data uppython19/cedrodb-dashboard:0.3.0
```

Open `http://localhost:8080` to inspect statistics, collections, JSON documents, a safe query console and BM25/RAG search results. The dashboard supports `viewer`, `analyst` and `admin` roles through local environment configuration. It is local-first: it opens the database directly, never uploads your data, and keeps the CLI image unchanged. Put it behind a reverse proxy before exposing it to an untrusted network.

## What it provides for RAG

RAG retrieves relevant evidence and gives it to an LLM before generation. CedroDB handles local storage and retrieval; your application remains responsible for extracting files, splitting text, creating embeddings, choosing the LLM, and presenting citations.

- Hybrid retrieval with BM25, exact cosine similarity, and RRF.
- Document metadata, source/chunk identifiers, filters, and scores.
- Python `cedrodb.rag.RagIndex` for replacing, deleting, and retrieving document chunks transactionally.
- No external model or embedding provider is required or imposed.
- Persistent agent checkpoints, atomic batches, outbox events, durable jobs, and verified backups.

## Python RAG client

CedroDB is the database; **cedrodb-client** is an optional Python integration layer. Version 0.1.0 splits text, calls the embedding function you provide, indexes documents, retrieves passages, and builds citation-ready context. It does not include an LLM or a second storage engine.

```sh
python -m pip install https://www.ltavarez.me/downloads/cedrodb/cedrodb_client-0.1.0-py3-none-any.whl
```

See the [Python client examples](https://github.com/uppy19d0/cedrodb/tree/main/clients/python). The client is distributed as source and a wheel, not on PyPI, and is not preinstalled in this Docker image.

## Current scope

CedroDB 0.9 is a **public product release with an explicit local-first scope**. It is a single-process embedded database; active documents and indexes are held in RAM, vector retrieval is exact rather than ANN, and the default search budget is 10,000 candidates. It does not provide SQL, replication, integrated encryption, PDF extraction, embeddings, or LLM generation. Validate memory, latency, and retrieval quality with your corpus.

Project links: [website](https://www.ltavarez.me/cedrodb) · [source and support](https://github.com/uppy19d0/cedrodb) · [RAG guide](https://github.com/uppy19d0/cedrodb/blob/main/docs/rag.md)

---

## Empieza con Docker

La etiqueta `0.9.1` contiene **linux/amd64** y **linux/arm64**. Docker elige la variante correspondiente. En Windows usa Docker Desktop en modo de contenedores Linux; en macOS funciona con Docker Desktop en Intel y Apple Silicon. En Linux utiliza Docker Engine.

Estos comandos funcionan en PowerShell y en terminales de macOS/Linux:

```sh
docker pull uppython19/cedrodb:0.9.1
docker run --rm uppython19/cedrodb:0.9.1 --version
docker run --rm uppython19/cedrodb:0.9.1 --help
docker volume create cedrodb-data
docker run --rm -v cedrodb-data:/data uppython19/cedrodb:0.9.1 init
docker run --rm -v cedrodb-data:/data uppython19/cedrodb:0.9.1 stats
```

Ejecuta `init` una sola vez sobre una base nueva. Conserva el mismo volumen en los siguientes comandos: la base predeterminada es `/data/db`. Sin un volumen, los datos desaparecen al eliminar el contenedor. La imagen se ejecuta como usuario `10001:10001`; los directorios del host montados deben permitirle escribir.

## Dashboard web (opcional)

Si quieres explorar CedroDB desde el navegador, usa la imagen separada del dashboard:

```sh
docker run --rm -p 8080:8080 -v cedrodb-data:/data uppython19/cedrodb-dashboard:0.3.0
```

Abre `http://localhost:8080` para ver estadísticas, colecciones, documentos JSON, una consola segura de queries y resultados de búsqueda BM25/RAG. El dashboard admite roles `viewer`, `analyst` y `admin` mediante variables de entorno locales. Es local: abre la base directamente, no sube tus datos y mantiene intacta la imagen de la CLI. Usa un reverse proxy antes de exponerlo a una red no confiable.

### Guarda y recupera un documento

Guarda este contenido en un archivo local `document.json`:

```json
{"text":"Las devoluciones se aceptan durante 30 días.","locale":"es"}
```

En macOS/Linux:

```sh
cat document.json | docker run --rm -i -v cedrodb-data:/data uppython19/cedrodb:0.9.1 put notes returns --stdin
```

En PowerShell:

```powershell
Get-Content -Raw document.json | docker run --rm -i -v cedrodb-data:/data uppython19/cedrodb:0.9.1 put notes returns --stdin
```

Después, en cualquier terminal:

```sh
docker run --rm -v cedrodb-data:/data uppython19/cedrodb:0.9.1 get notes returns
docker run --rm -v cedrodb-data:/data uppython19/cedrodb:0.9.1 search notes --text devoluciones
docker run --rm -v cedrodb-data:/data uppython19/cedrodb:0.9.1 verify
```

## Qué aporta a un RAG

RAG significa recuperar información para darle contexto a un modelo antes de generar una respuesta. CedroDB cubre el almacenamiento y la recuperación local; tu aplicación elige el modelo y construye la respuesta.

| Etapa | Responsabilidad |
| --- | --- |
| Leer PDF, web o archivos y dividir el texto | Tu aplicación extrae y prepara los fragmentos. |
| Calcular embeddings | Tu modelo local o proveedor genera los vectores de documentos y consultas. |
| Guardar y recuperar evidencia | CedroDB almacena fragmentos y metadatos y combina BM25, coseno exacto y RRF. |
| Responder con fuentes | Tu aplicación selecciona el contexto, llama al LLM y conserva las referencias. |

El SDK Python incluye `cedrodb.rag.RagIndex` para reemplazar los fragmentos de una fuente en una sola transacción, eliminar sus fragmentos activos y recuperar pasajes con `source`, `chunk`, texto, metadatos y puntuaciones. Cada corpus se organiza por modelo y dimensiones. Los filtros ayudan a seleccionar documentos, pero la autorización de usuarios pertenece a tu aplicación.

Consulta el [ejemplo RAG ejecutable](https://github.com/uppy19d0/cedrodb/blob/main/bindings/python/examples/rag_retrieval.py). Usa vectores sintéticos para demostrar la API; no mide la calidad semántica de un modelo. Para ejecutar un script propio dentro de esta imagen, monta su directorio en `/app` y cambia el entrypoint a `python`.

## Más allá de la búsqueda

- **Retomar agentes:** checkpoints JSON con revisión esperada para rechazar escrituras obsoletas.
- **Confirmar estado y eventos juntos:** lotes atómicos y outbox; la entrega externa y su deduplicación las controla la aplicación.
- **Recuperar trabajo pendiente:** colas persistentes con prioridad, leases y reintentos; tú ejecutas los workers.
- **Mover y comprobar datos:** backups del historial completo, restauración verificada y formato compartido por Python y Node.js.
- **Entender el coste de una consulta:** diagnósticos y perfiles de búsquedas con candidatos examinados y tiempos del motor.
- **Elegir tus modelos:** el motor no llama servicios externos ni impone un proveedor de embeddings. El carácter local del flujo completo depende de los modelos y servicios que conectes.

## Respaldos

```sh
docker run --rm -v cedrodb-data:/data uppython19/cedrodb:0.9.1 backup /data/snapshot.cedrobak
docker run --rm -v cedrodb-data:/data uppython19/cedrodb:0.9.1 restore /data/snapshot.cedrobak --db /data/restored
```

El archivo de respaldo y el destino de restauración deben ser nuevos. Guarda también copias fuera del volumen original.

## Alcance actual

CedroDB 0.9 es una **versión pública de producto con alcance local explícito**. Un solo proceso posee la base; sus operaciones se serializan y los documentos e índices activos viven en RAM. El estado codificado tiene un límite predeterminado de 64 MiB; no es un límite de memoria RSS.

La recuperación vectorial es exacta, no un índice ANN. El presupuesto de búsqueda predeterminado es de 10 000 candidatos: si se supera, la operación devuelve un error. Mide recuperación, memoria y latencia con tu corpus. No incluye generación de embeddings, LLM, extracción de PDF, SQL, replicación, cifrado integrado ni compactación del historial. Borrar un documento no elimina sus versiones históricas del log ni de los backups.

Para un servicio compartido entre procesos o un corpus que exceda la RAM, evalúa una base o servicio de búsqueda adecuado a esos requisitos. Recuperar fuentes no garantiza que un LLM las cite correctamente: valida la evidencia y permite respuestas sin resultado.

## Cliente Python para integrar RAG

CedroDB es la base de datos; **cedrodb-client** es una capa opcional de integración.
Su primera versión pública, 0.1.0, divide texto, utiliza una función de
embeddings que tú conectas, indexa documentos y construye contexto con referencias.
No incluye un LLM ni un segundo motor de almacenamiento.

```sh
python -m pip install https://www.ltavarez.me/downloads/cedrodb/cedrodb_client-0.1.0-py3-none-any.whl
```

Consulta [el cliente Python y sus ejemplos](https://github.com/uppy19d0/cedrodb/tree/main/clients/python).
Se distribuye como código fuente y wheel, no en PyPI. **No viene preinstalado en
esta imagen Docker 0.9.1**: úsalo en tu entorno Python o en una imagen de aplicación
derivada. Su dependencia es la base de datos `cedrodb>=0.9.1,<0.10`.

## SDKs y licencia

```sh
python -m pip install cedrodb==0.9.1
npm install cedrodb@0.9.1
```

El helper `RagIndex` pertenece al SDK Python; Node.js ofrece búsqueda y checkpoints mediante sus APIs de colecciones y agentes. La imagen Docker incluye Python, no Node.js.

Licencia [MIT](https://github.com/uppy19d0/cedrodb/blob/main/LICENSE). Creado por [Luis Tavarez](https://www.ltavarez.me). Los componentes de terceros conservan sus licencias.
