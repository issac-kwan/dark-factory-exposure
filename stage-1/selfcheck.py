"""Exercise the public API over real HTTP, locally or in a fresh container."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
import http.client
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import time
from urllib.parse import urlsplit


def check(url):
    target = urlsplit(url)

    def connect():
        return closing(http.client.HTTPConnection(target.hostname, target.port, timeout=5))

    def request(connection, method, path, body=None, expected=200):
        connection.request(method, path, body=body,
                           headers={"Content-Type": "application/json"})
        response = connection.getresponse()
        raw = response.read()
        assert response.status == expected, (path, response.status, raw)
        if expected == 204:
            assert raw == b"", raw
            return None
        assert response.getheader("Content-Type").split(";")[0] == "application/json"
        return json.loads(raw)

    with connect() as client:
        assert request(client, "GET", "/counter") == {"value": 0}
        assert request(client, "GET", "/health") == {"status": "ok"}
        assert request(client, "GET", "/counter") == {"value": 0}
        for seed in (7, 0, 1_000_000, 19, 0):
            request(client, "POST", "/_test/reset", json.dumps({"value": seed}), 204)
            assert request(client, "GET", "/counter") == {"value": seed}
            assert request(client, "POST", "/counter/increment") == {"value": seed + 1}
            assert request(client, "POST", "/counter/increment", "{}") == {"value": seed + 2}
            assert request(client, "GET", "/health") == {"status": "ok"}
            assert request(client, "GET", "/counter") == {"value": seed + 2}
        request(client, "POST", "/_test/reset", '{"value":0}', 204)

    def increment(index):
        with connect() as client:
            return request(client, "POST", "/counter/increment",
                           "{}" if index % 2 else None)["value"]

    with ThreadPoolExecutor(max_workers=32) as pool:
        values = list(pool.map(increment, range(128)))
    assert sorted(values) == list(range(1, 129)), values
    with connect() as client:
        assert request(client, "GET", "/counter") == {"value": 128}
        request(client, "POST", "/_test/reset", '{"value":7}', 204)
        assert request(client, "GET", "/counter") == {"value": 7}
    print("PASS: initial zero, health/read purity, JSON headers, empty/{} increments,")
    print("      persistent connections, repeated synchronous resets (0..1000000),")
    print("      and 128 concurrent increments across 32 clients.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", help="URL of a freshly started service")
    args = parser.parse_args()
    if args.url:
        check(args.url)
        return

    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    app = Path(__file__).with_name("app.py")
    process = subprocess.Popen([sys.executable, str(app)],
                               env={**os.environ, "PORT": str(port)},
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        deadline = time.monotonic() + 5
        while True:
            if process.poll() is not None:
                raise RuntimeError(f"service exited with {process.returncode}")
            try:
                with socket.create_connection(("127.0.0.1", port), timeout=0.1):
                    break
            except OSError:
                if time.monotonic() >= deadline:
                    raise RuntimeError("service did not start within 5 seconds")
                time.sleep(0.05)
        check(f"http://127.0.0.1:{port}")
        print(f"PASS: service listens on configured PORT={port}.")
    finally:
        process.terminate()
        process.wait(timeout=5)


if __name__ == "__main__":
    main()
