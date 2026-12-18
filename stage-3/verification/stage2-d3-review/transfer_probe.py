"""D3 affected HTTP checks; independent of production modules. Not a full-suite rerun."""
import argparse
import base64
import copy
import hashlib
import json
import pathlib
import time
from api_checks import Suite, ECOS


def resign(doc):
    doc["sha256"] = hashlib.sha256(json.dumps(doc["payload"], sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False).encode("ascii")).hexdigest()
    return doc


def plans(doc):
    return [r for r in doc["payload"]["records"] if r["path"] == "/plans" and r["status"] == 201]


def mutate_plan(doc, change):
    bad = copy.deepcopy(doc)
    change(plans(bad)[-1]["response"]["plan"])
    return resign(bad)


def large_state(s, doc, full):
    expected = dict(day=179, open_exposures=180000, overdue=180000, exploited_open=0, risk=450000000)
    assert s.get("/summary") == expected
    latest = {}
    for record in doc["payload"]["records"]:
        if record["status"] == 200 and record["path"].endswith("/scans"):
            dep = record["response"]["deployment"]
            latest[dep["deployment_id"]] = dep
    assert len(latest) == 300 and len(plans(doc)) == 180
    selected = sorted(latest) if full else ["d000", "d149", "d299"]
    for did in selected:
        assert s.get("/deployments/" + did)["deployment"] == latest[did]
    for suffix, start, count, more in [("?limit=50", 0, 50, True), ("?limit=500&after=d299/A549", 550, 50, False)]:
        got = s.get("/exposures" + suffix)
        did = "d000" if start == 0 else "d299"
        expected_rows = [dict(deployment_id=did, advisory_id=f"A{i:03}", ecosystem="wren", package="p000", version="0.0.0", opened_day=0, fix_by=7, exploited=False, overdue=True) for i in range(start, start + count)]
        assert got == dict(exposures=expected_rows, has_more=more), got
    for record in doc["payload"]["records"] if full else plans(doc):
        token = doc["payload"]["initial"][record["caller"].split(":")[1] + "_token"]
        actual = s.call("POST", record["path"], token=token, key=record["key"], raw=base64.b64decode(record["raw"]), expected=record["status"])
        assert actual == (record["status"], record["response"]), record["key"]
    assert s.get("/_test/export", token=None) == doc


def corruptions(s):
    results = []
    for mode in ["normal", "yanked", "frozen", "window", "zero-slots"]:
        s.reset()
        for eco in ECOS:
            for v in ["0.0.0", "1.0.0", "2.0.0"]:
                s.release2(eco, v)
            s.advisory2(eco, aid="A-" + eco, fixed="2.0.0", severity=0)
        for did in ["d1", "d2"]:
            s.scan([dict(ecosystem=e, package="p", version="0.0.0") for e in ECOS], dep=did)
            if mode == "frozen":
                s.post("/freezes", dict(deployment_id=did, day=0, **{"from": 0, "until": 0}), token="ops", expected=201)
            if mode == "window":
                s.post("/deployments/" + did + "/changes", dict(day=0, windows=[1]), token="ops")
        if mode == "yanked":
            for eco in ECOS:
                s.post("/yanks", dict(ecosystem=eco, package="p", version="2.0.0", day=0))
        response = s.post("/plans", dict(day=0, slots=0 if mode == "zero-slots" else 1000), token="ops", expected=201)
        doc = s.get("/_test/export", token=None)
        # Every positive source document must remain valid before semantic mutations.
        s.call("POST", "/_test/import", doc, expected=204)
        assert s.get("/_test/export", token=None) == doc
        legal_shape = dict(deployment_id="d1", ecosystem="wren", package="p", version="2.0.0")
        cases = []
        if mode == "normal":
            assert len(response["plan"]["upgrades"]) == 8
            cases.append(("underfilled-one-pair-omitted", lambda p: p["upgrades"].pop()))
            cases.append(("underfilled-all-omitted", lambda p: p.update(upgrades=[])))
            cases.append(("duplicate-pair", lambda p: p["upgrades"].append(copy.deepcopy(p["upgrades"][0]))))
            for label, value in [("equal-current", "0.0.0"), ("newer-still-exposed", "1.0.0"), ("unknown-release", "9.0.0")]:
                cases.append((label, lambda p, v=value: p["upgrades"][0].update(version=v)))
            cases.append(("wrong-package", lambda p: p["upgrades"][0].update(package="missing")))
            cases.append(("unknown-deployment", lambda p: p["upgrades"][0].update(deployment_id="missing")))
            def wrong_spelling(p):
                u = next(u for u in p["upgrades"] if u["ecosystem"] == "wren")
                u["version"] += "+unreleased-spelling"
            cases.append(("equivalent-unreleased-spelling", wrong_spelling))
        else:
            assert response["plan"]["upgrades"] == []
            cases.append((mode + "-illegal-upgrade", lambda p: p.update(upgrades=[copy.deepcopy(legal_shape)])))
        for label, change in cases:
            bad = mutate_plan(doc, change)
            assert bad != doc and bad["sha256"] != doc["sha256"]
            s.call("POST", "/_test/import", bad, expected=422, code="validation_failed")
            assert s.get("/_test/export", token=None) == doc, label
            results.append(dict(case=label, status="PASS"))
    return results


def main(a):
    a.strict_timing = True
    s = Suite(a)
    result = dict(action=a.action)
    if a.action in ["import", "fresh", "check"]:
        source = pathlib.Path(a.document)
        doc = json.loads(source.read_text())
        result["fixture_sha256"] = hashlib.sha256(source.read_bytes()).hexdigest()
        if a.action in ["import", "fresh"]:
            start = time.perf_counter()
            s.call("POST", "/_test/import", doc, expected=204)
            result["import_operation_seconds"] = time.perf_counter() - start
        large_state(s, doc, a.action == "import")
    else:
        result["cases"] = corruptions(s)
    result.update(status="PASS", requests=len(s.events), max_request_seconds=max(e["seconds"] for e in s.events))
    (pathlib.Path(a.out) / (a.action + "-result.json")).write_text(json.dumps(result, indent=2))
    print(json.dumps(result))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--url", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--document")
    p.add_argument("--action", choices=["import", "fresh", "check", "corruption"], required=True)
    main(p.parse_args())
