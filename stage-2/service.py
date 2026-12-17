"""Concurrent HTTP adapter with a crash-durable SQLite transaction journal."""

import json
import os
import sqlite3
import threading
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, unquote, urlsplit

from domain import (Failure, State, canonical, export_document, import_document,
                    invalid, parse_json, replay, validate_reset)


class Store:
    def __init__(self, filename):
        self.lock = threading.RLock()
        self.db = sqlite3.connect(filename, check_same_thread=False, isolation_level=None)
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("PRAGMA synchronous=FULL")
        self.db.execute("PRAGMA fullfsync=ON")
        self.db.execute("CREATE TABLE IF NOT EXISTS metadata (id INTEGER PRIMARY KEY CHECK(id=1), initial TEXT NOT NULL)")
        self.db.execute("CREATE TABLE IF NOT EXISTS journal (seq INTEGER PRIMARY KEY, record TEXT NOT NULL)")
        self.load()

    def load(self):
        row = self.db.execute("SELECT initial FROM metadata WHERE id=1").fetchone()
        seed = json.loads(row[0]) if row else {"initial": None, "legacy": None}
        self.records = [json.loads(row[0]) for row in self.db.execute("SELECT record FROM journal ORDER BY seq")]
        self.state = replay(seed["initial"], self.records, seed["legacy"])

    def replace(self, state, records):
        self.db.execute("BEGIN IMMEDIATE")
        try:
            self.db.execute("DELETE FROM metadata")
            seed = {"initial": state.initial, "legacy": state.legacy_document}
            self.db.execute("INSERT INTO metadata VALUES (1, ?)", (canonical(seed),))
            self.db.execute("DELETE FROM journal")
            self.db.executemany("INSERT INTO journal(record) VALUES (?)", ((canonical(r),) for r in records))
            self.db.execute("COMMIT")
        except BaseException:
            self.db.execute("ROLLBACK")
            raise
        self.state, self.records = state, list(records)

    def request(self, method, target, authorization, key, raw):
        with self.lock:
            try:
                parsed = urlsplit(target)
                path = unquote(parsed.path)
                if method == "GET" and path == "/health":
                    return 200, {"status": "ok"}
                if path.startswith("/_test/"):
                    if method == "POST" and path == "/_test/reset":
                        body = parse_json(raw)
                        validate_reset(body)
                        self.replace(State(body), [])
                        return 204, None
                    if method == "GET" and path == "/_test/export":
                        return 200, export_document(self.state.initial, self.records, self.state.legacy_document)
                    if method == "POST" and path == "/_test/import":
                        body = parse_json(raw)
                        candidate = import_document(body)
                        self.replace(candidate, candidate.import_records)
                        return 204, None
                    raise Failure(404, "not_found")
                caller = self.state.authenticate(authorization)
                if method == "GET":
                    route, identifier = self.state.route(method, path, caller)
                    return 200, self.state.read(route, identifier, caller, parse_qs(parsed.query, keep_blank_values=True))
                if method != "POST":
                    raise Failure(404, "not_found")
                status, response, record = self.state.write(caller, path, key, raw)
                if record is not None:
                    try:
                        self.db.execute("BEGIN IMMEDIATE")
                        self.db.execute("INSERT INTO journal(record) VALUES (?)", (canonical(record),))
                        self.db.execute("COMMIT")
                    except BaseException:
                        if self.db.in_transaction:
                            self.db.execute("ROLLBACK")
                        self.load()
                        raise
                    self.records.append(record)
                return status, response
            except Failure as failure:
                return failure.status, failure.body
            except (ValueError, UnicodeError, RecursionError):
                return 422, {"error": {"code": "validation_failed", "message": "invalid request"}}


class Server(ThreadingHTTPServer):
    request_queue_size = 128
    daemon_threads = True


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def do_request(self):
        assets = {"/dashboard": ("index.html", "text/html; charset=utf-8"),
                  "/dashboard/": ("index.html", "text/html; charset=utf-8"),
                  "/dashboard/app.js": ("app.js", "text/javascript; charset=utf-8"),
                  "/dashboard/style.css": ("style.css", "text/css; charset=utf-8")}
        asset = assets.get(urlsplit(self.path).path) if self.command == "GET" else None
        if asset is not None:
            data = (Path(__file__).parent / "dashboard" / asset[0]).read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", asset[1])
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Security-Policy", "default-src 'self'; script-src 'self'; style-src 'self'; connect-src 'self'; frame-ancestors 'none'")
            self.end_headers()
            self.wfile.write(data)
            return
        raw = b""
        # Read the body without interpreting it. Domain validation occurs only
        # after authentication, permission and path-id checks.
        content_length = self.headers.get("Content-Length", "0")
        try:
            length = int(content_length)
            if length < 0:
                raise ValueError()
            raw = self.rfile.read(length)
        except ValueError:
            raw = b"invalid transport body"
            self.close_connection = True
        if self.headers.get("Transfer-Encoding"):
            raw = b"unsupported transfer encoding"
            self.close_connection = True
        try:
            status, body = self.server.store.request(
                self.command, self.path, self.headers.get("Authorization", ""),
                self.headers.get("Idempotency-Key"), raw)
            data = b"" if body is None else canonical(body).encode("ascii")
        except Exception:
            # A storage failure is never acknowledged as an accepted operation.
            import traceback
            traceback.print_exc()
            status, data = 500, b'{"error":{"code":"internal_error","message":"internal error"}}'
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    do_GET = do_POST = do_PUT = do_DELETE = do_PATCH = do_request

    def log_message(self, format_string, *args):
        if os.environ.get("HTTP_LOG") == "1":
            super().log_message(format_string, *args)


def main():
    directory = os.environ.get("DATA_DIR", "data")
    os.makedirs(directory, exist_ok=True)
    store = Store(os.path.join(directory, "exposure.sqlite3"))
    server = Server(("0.0.0.0", int(os.environ.get("PORT", "8080"))), Handler)
    server.store = store
    server.serve_forever()


if __name__ == "__main__":
    main()
