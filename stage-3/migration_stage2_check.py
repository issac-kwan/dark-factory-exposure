"""Capture a real frozen Stage 2 HTTP export and verify completed-response takeover."""
import base64
from collections import Counter
import hashlib
import http.client
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import time

from domain import canonical
from service import Store
from test_service import RESET


def main():
    root = Path(__file__).resolve().parent.parent
    old_service = root / "stage-2" / "service.py"
    output = root / "stage-3" / "dev-evidence"
    output.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory() as directory, tempfile.TemporaryFile() as log:
        with socket.socket() as listener:
            listener.bind(("127.0.0.1", 0))
            port = listener.getsockname()[1]
        process = subprocess.Popen([sys.executable, "-B", str(old_service)], cwd=root / "stage-3",
            env={**os.environ, "PORT": str(port), "DATA_DIR": str(Path(directory) / "old-data")},
            stdout=log, stderr=log)

        def request(method, path, body=None, token="ops", key="key"):
            connection = http.client.HTTPConnection("127.0.0.1", port, timeout=3)
            try:
                connection.request(method, path, None if body is None else canonical(body),
                    {"Authorization": "Bearer " + token, "Idempotency-Key": key, "Content-Type": "application/json"})
                response = connection.getresponse()
                raw = response.read()
                return response.status, json.loads(raw) if raw else None, raw
            finally:
                connection.close()

        try:
            for _ in range(100):
                try:
                    if request("GET", "/health")[0] == 200:
                        break
                except OSError:
                    time.sleep(.02)
            else:
                raise AssertionError("owned frozen Stage2 service did not start")
            assert request("POST", "/_test/reset", RESET)[0] == 204
            assert request("POST", "/releases", {"package": "lib", "version": "1.0.0", "day": 0}, "feed", "old-release")[0] == 201
            refused = {"day": 0, "packages": [{"package": "lib", "version": "1.0.1"}]}
            first = request("POST", "/deployments/d1/scans", refused, "scanner", "old-refusal")[:2]
            assert first[0] == 409
            assert request("POST", "/releases", {"package": "lib", "version": "1.0.1", "day": 1}, "feed", "second-release")[0] == 201
            assert request("POST", "/tokens", {"role": "scanner", "token": "scanner-new", "day": 1}, "ops", "scanner-rotation")[0] == 200
            assert request("POST", "/deployments/d1/scans", refused, "scanner-new", "old-refusal")[:2] == first
            assert request("POST", "/deployments/d1/scans", {**refused, "day": 1}, "scanner-new", "new-scan")[0] == 200
            assert request("POST", "/advisories", {"advisory_id": "A1", "package": "lib", "ranges": [
                {"introduced": None, "fixed": "2.0.0"}], "severity": 90, "likelihood": 20, "day": 1}, "feed", "advisory")[0] == 201
            assert request("POST", "/advisories/A1/exploited", {"day": 1}, "feed", "exploit")[0] == 200
            assert request("POST", "/plans", {"day": 1, "slots": 2}, "ops", "old-plan")[0] == 201
            assert request("POST", "/tokens", {"team_id": "t1", "token": "team-new", "day": 1}, "ops", "team-rotation")[0] == 200
            assert request("POST", "/tokens", {"role": "feed", "token": "feed-new", "day": 1}, "ops", "feed-rotation")[0] == 200
            assert request("POST", "/releases", {"package": "lib", "version": "1.0.0", "day": 0}, "feed-new", "old-release")[0] == 201
            missing = request("POST", "/advisories/missing/exploited", {"day": 1}, "feed-new", "missing-advisory")[:2]
            assert missing[0] == 404
            # A team refusal exercises caller scope even though teams cannot write releases.
            assert request("POST", "/releases", {"package": "lib", "version": "2.0.0", "day": 1}, "team-new", "team-refusal")[0] == 403
            status, document, raw_export = request("GET", "/_test/export")
            assert status == 200
            (output / "stage2-export.json").write_bytes(raw_export)
        finally:
            if process.poll() is None:
                process.kill()
            process.wait(timeout=5)
        store = Store(str(Path(directory) / "stage2.sqlite3"))
        try:
            assert store.request("POST", "/_test/import", "", None, raw_export)[0] == 204
            assert store.request("GET", "/summary?as_of=0", "Bearer ops", None, b"")[0] == 422
            assert store.request("GET", "/summary?as_of=1", "Bearer ops", None, b"")[0] == 200
            records = document["payload"]["records"]
            for record in records:
                token = store.state.callers[record["caller"]]
                observed = store.request("POST", record["path"], "Bearer " + token,
                    record["key"], base64.b64decode(record["raw"]))
                assert observed == (record["status"], record["response"]), (record["path"], observed)
            assert store.request("GET", "/deployments/d1", "Bearer team1", None, b"")[0] == 401
            assert store.request("GET", "/deployments/d1", "Bearer team-new", None, b"")[0] == 200
            continued = canonical({"ecosystem": "wren", "package": "next", "version": "1.0.0-rc.1+original", "day": 1}).encode()
            accepted = store.request("POST", "/releases", "Bearer feed-new", "after-import", continued)
            assert accepted[0] == 201
            exported = store.request("GET", "/_test/export", "", None, b"")[1]
            assert store.request("POST", "/_test/import", "", None, canonical(exported).encode())[0] == 204
            store.db.close()
            store = Store(str(Path(directory) / "stage2.sqlite3"))
            assert store.request("POST", "/releases", "Bearer feed-new", "after-import", continued) == accepted
            assert store.request("POST", "/deployments/d1/scans", "Bearer scanner-new", "old-refusal", canonical(refused).encode()) == first
        finally:
            store.db.close()
        result = {"status": "PASS", "source": "real HTTP export from frozen stage-2/service.py using python -B",
            "stage2_tree": subprocess.check_output(["git", "rev-parse", "HEAD:stage-2"], cwd=root, text=True).strip(),
            "export_sha256": hashlib.sha256(raw_export).hexdigest(), "export_bytes": len(raw_export),
            "completed_records": len(records), "status_counts": dict(Counter(row["status"] for row in records)),
            "caller_classes": sorted({row["caller"].split(":")[0] for row in records}),
            "checked": "every original completed response; old tokens; continuation; Stage2 re-export/import/restart",
            "tokens": "synthetic local test tokens only"}
        (output / "migration-stage2-development.json").write_text(json.dumps(result, indent=2) + "\n")
        print(json.dumps(result))


if __name__ == "__main__":
    main()
