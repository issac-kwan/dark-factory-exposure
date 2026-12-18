"""Reuse an actual HTTP export; measure host transfer/restart and exact retries.

This does not replace constrained-image independent timing evidence.
"""
import argparse
import base64
import hashlib
import json
from pathlib import Path
import tempfile
import time

from domain import canonical
from service import Store


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("export", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    raw = args.export.read_bytes()
    document = json.loads(raw)
    with tempfile.TemporaryDirectory() as directory:
        filename = str(Path(directory) / "state.sqlite3")
        store = Store(filename)
        started = time.perf_counter()
        result = store.request("POST", "/_test/import", "", None, raw)
        imported = time.perf_counter() - started
        assert result == (204, None), result
        assert store.request("GET", "/_test/export", "", None, b"")[1] == document
        snapshot = canonical(store.state.read("summary", None, "role:ops", {}))
        plans = canonical(store.state.plans)
        exposures = canonical(store.state.exposures)
        records = document["payload"]["records"]
        for record in records:
            token = store.state.callers[record["caller"]]
            assert store.request("POST", record["path"], "Bearer " + token, record["key"],
                                 base64.b64decode(record["raw"])) == (record["status"], record["response"])
        store.db.close()
        started = time.perf_counter()
        store = Store(filename)
        reopened = time.perf_counter() - started
        assert canonical(store.state.plans) == plans
        assert canonical(store.state.exposures) == exposures
        assert canonical(store.state.read("summary", None, "role:ops", {})) == snapshot
        assert store.request("GET", "/_test/export", "", None, b"")[1] == document
        store.db.close()
    report = {"export": str(args.export.resolve()), "bytes": len(raw),
              "sha256": hashlib.sha256(raw).hexdigest(), "records_retried": len(records),
              "import_seconds": imported, "restart_seconds": reopened,
              "summary": json.loads(snapshot), "exact_export_plans_exposures_retries": True,
              "scope": "host Store, durable SQLite; not constrained Docker HTTP"}
    args.out.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
