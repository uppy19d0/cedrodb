#!/usr/bin/env python3
"""Local CedroDB dashboard API and static server."""
from __future__ import annotations

import argparse
import json
import mimetypes
import os
import secrets
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

from cedrodb import Database

ROOT = Path(__file__).resolve().parent
ROLES = {"viewer": 1, "analyst": 2, "admin": 3}


def json_bytes(value: object) -> bytes:
    return json.dumps(value, ensure_ascii=False).encode("utf-8")


def load_users() -> tuple[dict[str, dict[str, str]], bool]:
    raw = os.environ.get("CEDRODB_USERS_JSON", "")
    if raw:
        parsed = json.loads(raw)
        if not isinstance(parsed, dict):
            raise ValueError("CEDRODB_USERS_JSON must be an object")
        users = parsed
    elif os.environ.get("CEDRODB_ADMIN_PASSWORD"):
        users = {os.environ.get("CEDRODB_ADMIN_USER", "admin"): {"password": os.environ["CEDRODB_ADMIN_PASSWORD"], "role": "admin"}}
    else:
        return ({"admin": {"password": "admin", "role": "admin"}}, True)
    result: dict[str, dict[str, str]] = {}
    for username, item in users.items():
        if isinstance(item, str):
            item = {"password": item, "role": "viewer"}
        if not isinstance(item, dict) or item.get("role") not in ROLES or not item.get("password"):
            raise ValueError(f"Invalid user configuration for {username}")
        result[str(username)] = {"password": str(item["password"]), "role": str(item["role"])}
    return result, False


class DashboardHandler(BaseHTTPRequestHandler):
    server_version = "CedroDBDashboard/0.2.0"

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

    def _cookie(self, name: str) -> str | None:
        for item in self.headers.get("Cookie", "").split(";"):
            key, _, value = item.strip().partition("=")
            if key == name:
                return value
        return None

    def _user(self) -> dict[str, str] | None:
        token = self._cookie("cedrodb_session")
        return self.server.sessions.get(token) if token else None

    def _required(self, minimum: str = "viewer") -> bool:
        if not self.server.users:
            return True
        user = self._user()
        if not user:
            self._error(HTTPStatus.UNAUTHORIZED, "Login required")
            return False
        if ROLES[user["role"]] < ROLES[minimum]:
            self._error(HTTPStatus.FORBIDDEN, f"Role {minimum} required")
            return False
        return True

    def do_GET(self) -> None:  # noqa: N802
        parsed = urlparse(self.path)
        if parsed.path in ("/api/auth/status", "/api/me"):
            self._json(HTTPStatus.OK, {"auth_enabled": True, "default_credentials": self.server.default_credentials, "user": self._user()})
            return
        if parsed.path.startswith("/api/"):
            if not self._required():
                return
            self._api(parsed.path, parse_qs(parsed.query))
            return
        self._static(parsed.path)

    def do_POST(self) -> None:  # noqa: N802
        parsed = urlparse(self.path)
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if size > 16 * 1024 * 1024:
                raise ValueError("request is too large")
            payload = json.loads(self.rfile.read(size) or b"{}")
            if parsed.path == "/api/login":
                username, password = str(payload.get("username", "")), str(payload.get("password", ""))
                record = self.server.users.get(username)
                if self.server.users and (not record or not secrets.compare_digest(record["password"], password)):
                    self._error(HTTPStatus.UNAUTHORIZED, "Invalid credentials")
                    return
                token = secrets.token_urlsafe(32)
                self.server.sessions[token] = {"username": username or "local", "role": record["role"] if record else "admin"}
                body = json_bytes({"ok": True, "user": self.server.sessions[token]})
                self.send_response(HTTPStatus.OK)
                self.send_header("Set-Cookie", f"cedrodb_session={token}; HttpOnly; SameSite=Lax; Path=/")
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return
            if parsed.path == "/api/logout":
                token = self._cookie("cedrodb_session")
                if token:
                    self.server.sessions.pop(token, None)
                self.send_response(HTTPStatus.NO_CONTENT)
                self.send_header("Set-Cookie", "cedrodb_session=; Max-Age=0; Path=/")
                self.end_headers()
                return
            if not self._required("analyst"):
                return
            parts = [unquote(part) for part in parsed.path.split("/") if part]
            if parsed.path == "/api/query":
                self._query(payload)
                return
            if len(parts) == 4 and parts[:2] == ["api", "collections"]:
                if not self._required("admin"):
                    return
                self.server.database.collection(parts[2]).put(parts[3], payload.get("value"))
                self._json(HTTPStatus.OK, {"ok": True, "collection": parts[2], "key": parts[3]})
                return
            self._error(HTTPStatus.NOT_FOUND, "Not found")
        except Exception as exc:
            self._error(HTTPStatus.BAD_REQUEST, str(exc))

    def _query(self, payload: dict) -> None:
        operation = payload.get("operation", "stats")
        if operation == "stats":
            result = self.server.database.stats()
        elif operation == "diagnostics":
            result = self.server.database.diagnostics()
        elif operation == "get":
            result = {"collection": payload["collection"], "key": payload["key"], "value": self.server.database.collection(payload["collection"]).get(payload["key"], None)}
        elif operation == "find":
            result = self.server.database.collection(payload["collection"]).find_page(limit=min(int(payload.get("limit", 50)), 200), after=payload.get("after"))
        elif operation == "search":
            result = self.server.database.collection(payload["collection"]).search(text=payload.get("text"), limit=min(int(payload.get("limit", 20)), 100))
        else:
            raise ValueError("operation must be stats, diagnostics, get, find or search")
        self._json(HTTPStatus.OK, result)

    def _api(self, path: str, query: dict[str, list[str]]) -> None:
        try:
            if path == "/api/health":
                self._json(HTTPStatus.OK, {"ok": True, "version": "0.2.0"})
            elif path == "/api/stats":
                self._json(HTTPStatus.OK, self.server.database.stats())
            elif path == "/api/diagnostics":
                self._json(HTTPStatus.OK, self.server.database.diagnostics())
            elif path == "/api/collections":
                self._json(HTTPStatus.OK, self.server.database.diagnostics()["collections"])
            elif path == "/api/search":
                collection, text = query.get("collection", [""])[0], query.get("q", [""])[0]
                if not collection or not text:
                    raise ValueError("collection and q are required")
                self._json(HTTPStatus.OK, self.server.database.collection(collection).search(text=text, limit=min(int(query.get("limit", ["10"])[0]), 100)))
            else:
                parts = [unquote(part) for part in path.split("/") if part]
                if len(parts) != 3 or parts[:2] != ["api", "collections"]:
                    self._error(HTTPStatus.NOT_FOUND, "Not found")
                    return
                self._json(HTTPStatus.OK, self.server.database.collection(parts[2]).find_page(limit=min(max(int(query.get("limit", ["50"])[0]), 1), 200), after=query.get("after", [None])[0]))
        except Exception as exc:
            self._error(HTTPStatus.BAD_REQUEST, str(exc))

    def _static(self, path: str) -> None:
        candidate = (ROOT / ("index.html" if path in ("", "/") else path.lstrip("/"))).resolve()
        if (ROOT not in candidate.parents and candidate != ROOT) or not candidate.is_file():
            self._error(HTTPStatus.NOT_FOUND, "Not found")
            return
        self._send(HTTPStatus.OK, candidate.read_bytes(), mimetypes.guess_type(candidate.name)[0] or "application/octet-stream")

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
        server.users, server.default_credentials = load_users()  # type: ignore[attr-defined]
        server.sessions = {}  # type: ignore[attr-defined]
        print(f"CedroDB Dashboard listening on http://{args.host}:{args.port}")
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            server.server_close()


if __name__ == "__main__":
    main()
