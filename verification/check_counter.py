"""Independent stage-1 black-box checks. Run against a fresh service URL."""

import concurrent.futures
import http.client
import json
import random
import sys
import time
from urllib.parse import urlsplit


def verify(url):
    target = urlsplit(url)
    observations = []

    def client():
        return http.client.HTTPConnection(target.hostname, target.port, timeout=5)

    def request(connection, method, path, body=None, expected=None, status=200):
        connection.request(method, path, body, {"Content-Type": "application/json"})
        start = time.monotonic()
        response = connection.getresponse()
        raw = response.read()
        assert response.status == status, (method, path, response.status, raw)
        assert time.monotonic() - start < (10 if status == 204 else 5)
        if status == 204:
            assert raw == b"", raw
        else:
            assert response.getheader("Content-Type", "").split(";")[0].lower() == "application/json"
            assert json.loads(raw) == expected, (path, raw, expected)
        return raw

    # Container start acknowledges process launch, not HTTP readiness. Honor the
    # specification's 60-second startup window even inside network-none Docker.
    deadline = time.monotonic() + 60
    while True:
        probe = client()
        try:
            request(probe, "GET", "/health", expected={"status": "ok"})
            break
        except OSError:
            if time.monotonic() >= deadline:
                raise
            time.sleep(0.1)
        finally:
            probe.close()

    a, b = client(), client()
    try:
        request(a, "GET", "/counter", expected={"value": 0})
        request(b, "GET", "/health", expected={"status": "ok"})
        request(b, "GET", "/counter", expected={"value": 0})
        observations.append("fresh process: zero; public health is pure")
        rng = random.Random(621)
        seeds = [7, 1_000_000, 0, 999_999, 1, 7] + [rng.randrange(1_000_001) for _ in range(24)]
        for seed in seeds:
            request(a, "POST", "/_test/reset", json.dumps({"value": seed}), status=204)
            request(b, "GET", "/counter", expected={"value": seed})
            request(b, "POST", "/counter/increment", expected={"value": seed + 1})
            request(a, "POST", "/counter/increment", "{}", expected={"value": seed + 2})
            # Repeated identical requests are distinct increments across clients.
            request(b, "POST", "/counter/increment", "{}", expected={"value": seed + 3})
            request(a, "GET", "/health", expected={"status": "ok"})
            request(a, "GET", "/counter", expected={"value": seed + 3})
            request(b, "GET", "/counter", expected={"value": seed + 3})
        observations.append("30 seeded resets: synchronous, empty 204, boundaries; independent clients share state; empty/{} repeated increments; GET purity")
        request(a, "POST", "/_test/reset", '{"value":111}', status=204)

        def increment(i):
            connection = client()
            try:
                connection.request("POST", "/counter/increment", b"{}" if i % 2 else b"")
                response = connection.getresponse()
                raw = response.read()
                assert response.status == 200
                assert response.getheader("Content-Type", "").split(";")[0] == "application/json"
                result = json.loads(raw)
                assert set(result) == {"value"} and type(result["value"]) is int
                return result["value"]
            finally:
                connection.close()

        with concurrent.futures.ThreadPoolExecutor(max_workers=12) as pool:
            values = list(pool.map(increment, range(96)))
        assert sorted(values) == list(range(112, 208)), values
        request(b, "GET", "/counter", expected={"value": 207})
        request(a, "POST", "/_test/reset", '{"value":0}', status=204)
        request(b, "GET", "/counter", expected={"value": 0})
        observations.append("96 concurrent increments / 12 workers: unique contiguous values, final 207; subsequent reset removes all earlier state")
    finally:
        a.close()
        b.close()
    print(json.dumps({"result": "PASS", "url": url, "observations": observations}, indent=2))


if __name__ == "__main__":
    verify(sys.argv[1])
