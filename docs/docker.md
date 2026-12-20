# Docker image

This image packages the Python CLI and native Rust engine built from this
checkout. It runs one command and exits; CedroDB remains an embedded,
single-process database with no network server or exposed port.

## Windows, macOS and Linux

The Docker Hub image `uppython19/cedrodb:0.9.1` targets `linux/amd64` and
`linux/arm64`. Docker selects the matching architecture automatically:

| Host | Docker runtime | Image architecture |
| --- | --- | --- |
| Windows x64 | Docker Desktop in Linux container mode (for example WSL 2) | AMD64 |
| macOS Intel | Docker Desktop | AMD64 |
| macOS Apple Silicon | Docker Desktop | ARM64 |
| Linux x64 / ARM64 | Docker Engine | AMD64 / ARM64 |

These are Linux containers. They do not run in Windows container mode or as
standalone macOS/Windows executables. Windows ARM64 depends on a compatible
Docker Desktop installation with Linux ARM64 container support.

Use the same commands in PowerShell, macOS Terminal or a Linux shell:

```sh
docker pull uppython19/cedrodb:0.9.1
docker run --rm uppython19/cedrodb:0.9.1 --version
docker volume create cedrodb-data
docker run --rm -v cedrodb-data:/data uppython19/cedrodb:0.9.1 init
```

For [multi-platform images](https://docs.docker.com/build/building/multi-platform/),
a single tag contains the manifests for both architectures.

## Build and check

Start Docker Desktop (macOS/Windows) or Docker Engine (Linux), then run from the
repository root:

```sh
docker build -t cedrodb:0.9.1 .
docker run --rm cedrodb:0.9.1 --version
docker run --rm cedrodb:0.9.1 doctor
python3 scripts/check-docker.py cedrodb:0.9.1
```

The multi-stage build compiles the local Python binding with its Cargo lockfile.
The runtime contains Python and the installed wheel; Rust and compilation tools
stay in the builder. The image uses UID/GID `10001:10001`.

## Keep data across commands

Use the same named volume for every command:

```sh
docker volume create cedrodb-data
docker run --rm -v cedrodb-data:/data cedrodb:0.9.1 init
docker run --rm -v cedrodb-data:/data cedrodb:0.9.1 put users luis --value '{"name":"Luis"}'
docker run --rm -v cedrodb-data:/data cedrodb:0.9.1 get users luis
docker run --rm -v cedrodb-data:/data cedrodb:0.9.1 verify
docker run --rm -v cedrodb-data:/data cedrodb:0.9.1 backup /data/snapshot.cedrobak
docker run --rm -v cedrodb-data:/data cedrodb:0.9.1 restore /data/snapshot.cedrobak --db /data/restored
```

`CEDRODB_PATH` defaults to `/data/db`. Override it with `-e CEDRODB_PATH=/data/other`
or pass `--db` after the CLI command. Run `init` only for a new database. Existing
backup files and restore destinations are not overwritten. Backups in the same
volume are useful for testing; copy production backups to separate storage.

For JSON input through a pipe, add Docker's `-i` option and use CLI `--stdin`.
For host bind mounts, make the directory writable by UID/GID `10001:10001`, or
use `--user "$(id -u):$(id -g)"` with a host-owned writable directory. Only one
process/container may own a database at a time.

Without a volume or bind mount, data belongs to the disposable container and is
lost when that container is removed. No anonymous volume is created implicitly.

## Publish to Docker Hub

Create a Docker Hub repository named `cedrodb` under your account or organization.
Replace `YOUR_DOCKERHUB_USER` with that namespace, and run the checks above first:

```sh
export DOCKERHUB_USER=YOUR_DOCKERHUB_USER
docker login
docker tag cedrodb:0.9.1 "$DOCKERHUB_USER/cedrodb:0.9.1"
docker push "$DOCKERHUB_USER/cedrodb:0.9.1"
```

This publishes the architecture built locally. For both Linux AMD64 and ARM64,
use a Buildx builder that supports those platforms (Docker Desktop includes
emulation):

```sh
docker buildx build --platform linux/amd64 --load -t cedrodb:0.9.1-amd64 .
python3 scripts/check-docker.py cedrodb:0.9.1-amd64
docker buildx build --platform linux/arm64 --load -t cedrodb:0.9.1-arm64 .
python3 scripts/check-docker.py cedrodb:0.9.1-arm64
docker buildx build --platform linux/amd64,linux/arm64 -t "$DOCKERHUB_USER/cedrodb:0.9.1" --push .
```

Keep the image tag aligned with the Python package version in the checkout.
Publish `latest` only when you deliberately want it to point to this release.
Docker Hub credentials are supplied by `docker login`, never through build args
or files in the image.
