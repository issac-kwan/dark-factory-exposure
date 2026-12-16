"""A shared, memory-only counter using Python's standard library."""

import json
import os
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit


class CounterServer(ThreadingHTTPServer):
    request_queue_size = 256
    daemon_threads = True

    def __init__(self, address):
        super().__init__(address, Handler)
        self.value = 0
        self.lock = threading.Lock()


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def send_json(self, status, payload=None):
        body = b"" if payload is None else json.dumps(payload).encode("utf-8")
        self.send_response(status)
        if payload is not None:
            self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        if body:
            self.wfile.write(body)

    def do_GET(self):
        path = urlsplit(self.path).path
        if path == "/health":
            return self.send_json(200, {"status": "ok"})
        if path == "/counter":
            with self.server.lock:
                value = self.server.value
            return self.send_json(200, {"value": value})
        self.send_json(404, {"error": "not_found"})

    def do_POST(self):
        # Consume the body even for increments so persistent connections can be reused.
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if length < 0:
                raise ValueError("negative body length")
            raw = self.rfile.read(length)
            data = json.loads(raw) if raw else {}
        except (ValueError, UnicodeDecodeError):
            return self.send_json(400, {"error": "invalid_json"})

        path = urlsplit(self.path).path
        if path == "/counter/increment":
            with self.server.lock:
                self.server.value += 1
                value = self.server.value
            return self.send_json(200, {"value": value})
        if path == "/_test/reset":
            if (not isinstance(data, dict) or type(data.get("value")) is not int
                    or not 0 <= data["value"] <= 1_000_000):
                return self.send_json(400, {"error": "invalid_fixture"})
            with self.server.lock:
                self.server.value = data["value"]
            return self.send_json(204)
        self.send_json(404, {"error": "not_found"})


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8080"))
    print(f"counter listening on 0.0.0.0:{port}", flush=True)
    with CounterServer(("0.0.0.0", port)) as server:
        server.serve_forever()
