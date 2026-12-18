"""HTTP integration and SIGKILL recovery using only processes this test owns."""
import concurrent.futures
import http.client
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import time
import unittest

from test_service import RESET


class HTTPTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.log = tempfile.TemporaryFile()
        with socket.socket() as listener:
            listener.bind(("127.0.0.1", 0))
            self.port = listener.getsockname()[1]
        self.process = None
        self.start()

    def tearDown(self):
        if self.process is not None and self.process.poll() is None:
            self.process.kill()
            self.process.wait(timeout=5)
        self.log.close()
        self.directory.cleanup()

    def start(self):
        self.process = subprocess.Popen([sys.executable, "service.py"], cwd=Path(__file__).parent,
            env={**os.environ, "PORT": str(self.port), "DATA_DIR": self.directory.name},
            stdout=self.log, stderr=self.log)
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline:
            if self.process.poll() is not None:
                self.fail("owned HTTP service exited during startup")
            try:
                if self.call("GET", "/health")[0] == 200:
                    return
            except OSError:
                time.sleep(0.02)
        self.fail("HTTP service did not become healthy")

    def call(self, method, path, body=None, token="ops", key="key"):
        connection = http.client.HTTPConnection("127.0.0.1", self.port, timeout=2)
        try:
            headers = {"Authorization": "Bearer " + token, "Idempotency-Key": key,
                       "Content-Type": "application/json"}
            connection.request(method, path, body=None if body is None else json.dumps(body), headers=headers)
            response = connection.getresponse()
            raw = response.read()
            return response.status, json.loads(raw) if raw else None
        finally:
            connection.close()

    def test_http_concurrency_and_abrupt_restart(self):
        self.assertEqual(self.call("POST", "/_test/reset", RESET)[0], 204)
        release = {"package": "lib", "version": "1.0.0", "day": 0}
        with concurrent.futures.ThreadPoolExecutor(max_workers=50) as pool:
            results = list(pool.map(lambda _: self.call("POST", "/releases", release, "feed", "release"), range(50)))
        expected_release = {**release, "ecosystem": "plain", "requires": []}
        self.assertTrue(all(result == (201, {"release": expected_release}) for result in results))
        scan = {"day": 2, "packages": [{"package": "lib", "version": "1.0.0"}]}
        expected = self.call("POST", "/deployments/d1/scans", scan, "scanner", "scan")
        self.assertEqual(expected[0], 200)
        exported = self.call("GET", "/_test/export")
        self.process.kill()
        self.process.wait(timeout=5)
        self.start()
        self.assertEqual(self.call("GET", "/_test/export"), exported)
        self.assertEqual(self.call("POST", "/deployments/d1/scans", scan, "scanner", "scan"), expected)
        self.assertEqual(self.call("GET", "/deployments/d1")[1], expected[1])
        self.assertEqual(self.call("GET", "/deployments/d2", token="team1")[0], 404)


if __name__ == "__main__":
    unittest.main()
