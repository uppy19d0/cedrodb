# syntax=docker/dockerfile:1

FROM rust:1.85-bookworm AS builder

RUN apt-get update \
    && apt-get install -y --no-install-recommends python3 python3-venv \
    && rm -rf /var/lib/apt/lists/*
RUN python3 -m venv /opt/build \
    && /opt/build/bin/pip install --no-cache-dir 'maturin>=1.15,<2'

WORKDIR /build
COPY Cargo.toml LICENSE ./
COPY src/ src/
COPY bindings/python/ bindings/python/
RUN python3 bindings/python/scripts/prepare_core.py \
    && /opt/build/bin/maturin build --release --locked \
       --manifest-path bindings/python/Cargo.toml \
       --interpreter /opt/build/bin/python --out /wheels

FROM python:3.11-slim-bookworm AS runtime

LABEL org.opencontainers.image.title="CedroDB CLI" \
      org.opencontainers.image.description="Embedded CedroDB storage and Python CLI" \
      org.opencontainers.image.source="https://github.com/uppy19d0/cedrodb" \
      org.opencontainers.image.licenses="MIT"

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    CEDRODB_PATH=/data/db

RUN --mount=type=bind,from=builder,source=/wheels,target=/wheels \
    pip install --no-cache-dir --no-index /wheels/*.whl
COPY LICENSE /usr/local/share/licenses/cedrodb/LICENSE
RUN groupadd --gid 10001 cedrodb \
    && useradd --uid 10001 --gid cedrodb --no-create-home --home-dir /data cedrodb \
    && mkdir /data \
    && chown cedrodb:cedrodb /data

USER 10001:10001
WORKDIR /data
ENTRYPOINT ["cedrodb"]
CMD ["--help"]
