#!/usr/bin/env python3
"""Small, dependency-free web dashboard for a local CedroDB database."""
from __future__ import annotations

import argparse
import json
import mimetypes
import os
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

from cedrodb import Database

ROOT = Path(__file__).resolve().parent


def json_bytes(value: object) -> bytes:
    return json.dumps(value, ensure_ascii=False).encode("utf-8")


class DashboardHandler(BaseHTTPRequestHandler):
    server_version = "CedroDBDashboard/0.1.0"

    def _send(self, status: int, body: bytes, content_type: str) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _json(self, status: int, value: object) -> None:
        self._send(status, json_bytes(value), "application/json; charset=utf-8")

    def _error(self, status: int, message: str) -> None:
        self._json(status, {"error": message})

    def do_GET(self) -> None:  # noqa: N802
        parsed = urlparse(self.path)
        if parsed.path == "/api/health":
            self._json(HTTPStatus.OK, {"ok": True, "version": "0.1.0"})
            return
        if parsed.path.startswith("/api/"):
            self._api(parsed.path, parse_qs(parsed.query))
            return
        self._static(parsed.path)

    def do_POST(self) -> None:  # noqa: N802
        parsed = urlparse(self.path)
        if not parsed.path.startswith("/api/"):
            self._error(HTTPStatus.NOT_FOUND, "Not found")
            return
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if size > 16 * 1024 * 1024:
                raise ValueError("request is too large")
            payload = json.loads(self.rfile.read(size) or b"{}")
            parts = [unquote(part) for part in parsed.path.split("/") if part]
            if len(parts) != 4 or parts[:2] != ["api", "collections"]:
                raise ValueError("expected /api/collections/{collection}/{key}")
            collection, key = parts[2:]
            self.server.database.collection(collection).put(key, payload.get("value"))
            self._json(HTTPStatus.OK, {"ok": True, "collection": collection, "key": key})
        except Exception as exc:  # keep the browser API predictable
            self._error(HTTPStatus.BAD_REQUEST, str(exc))

    def _api(self, path: str, query: dict[str, list[str]]) -> None:
        try:
            if path == "/api/stats":
                self._json(HTTPStatus.OK, self.server.database.stats())
                return
            if path == "/api/diagnostics":
                self._json(HTTPStatus.OK, self.server.database.diagnostics())
                return
            if path == "/api/collections":
                diagnostics = self.server.database.diagnostics()
                self._json(HTTPStatus.OK, diagnostics["collections"])
                return
            parts = [unquote(part) for part in path.split("/") if part]
            if len(parts) == 3 and parts[:2] == ["api", "collections"]:
                collection = self.server.database.collection(parts[2])
                limit = min(max(int(query.get("limit", ["50"])[0]), 1), 200)
                after = query.get("after", [None])[0]
                self._json(HTTPStatus.OK, collection.find_page(limit=limit, after=after))
                return
            if path == "/api/search":
                collection = query.get("collection", [""])[0]
                text = query.get("q", [""])[0]
                if not collection or not text:
                    raise ValueError("collection and q are required")
                limit = min(max(int(query.get("limit", ["10"])[0]), 1), 100)
                self._json(HTTPStatus.OK, self.server.database.collection(collection).search(text=text, limit=limit))
                return
            self._error(HTTPStatus.NOT_FOUND, "Not found")
        except Exception as exc:
            self._error(HTTPStatus.BAD_REQUEST, str(exc))

    def _static(self, path: str) -> None:
        relative = "index.html" if path in ("", "/") else path.lstrip("/")
        candidate = (ROOT / relative).resolve()
        if ROOT not in candidate.parents and candidate != ROOT:
            self._error(HTTPStatus.NOT_FOUND, "Not found")
            return
        if not candidate.is_file():
            self._error(HTTPStatus.NOT_FOUND, "Not found")
            return
        content_type = mimetypes.guess_type(candidate.name)[0] or "application/octet-stream"
        self._send(HTTPStatus.OK, candidate.read_bytes(), content_type)

    def log_message(self, fmt: str, *args: object) -> None:
        print(f"[dashboard] {fmt % args}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Serve the CedroDB local dashboard")
    parser.add_argument("--db", default=os.environ.get("CEDRODB_PATH", "/data/db"))
    parser.add_argument("--host", default=os.environ.get("CEDRODB_DASHBOARD_HOST", "127.0.0.1"))
    parser.add_argument("--port", type=int, default=int(os.environ.get("CEDRODB_DASHBOARD_PORT", "8080")))
    args = parser.parse_args()
    with Database(args.db) as database:
        server = ThreadingHTTPServer((args.host, args.port), DashboardHandler)
        server.database = database  # type: ignore[attr-defined]
        print(f"CedroDB Dashboard listening on http://{args.host}:{args.port}")
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            server.server_close()


if __name__ == "__main__":
    main()
