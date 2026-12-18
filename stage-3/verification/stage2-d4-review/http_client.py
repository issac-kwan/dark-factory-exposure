#!/usr/bin/env python3
"""Independent black-box Stage 1 checks. Standard library only; destructive to test service.

Run only against a reviewer-owned disposable service. JSONL preserves complete failures.
No planner ranking assumption: only specification invariants are asserted.
"""
import argparse
import concurrent.futures as cf
import copy
import hashlib
import json
import pathlib
import random
import subprocess
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid

RESET = {"teams": [{"team_id": "t1", "token": "team1"}, {"team_id": "t2", "token": "team2"}],
         "deployments": [{"deployment_id": "d1", "team_id": "t1", "criticality": 3, "windows": list(range(7))},
                         {"deployment_id": "d2", "team_id": "t2", "criticality": 5, "windows": [0]}],
         "feed_token": "feed", "scanner_token": "scanner", "ops_token": "ops"}

def version(v):
    return tuple(map(int, v.split(".")))

def contains(v, ranges):
    v = version(v)
    return any((r["introduced"] is None or version(r["introduced"]) <= v) and
               (r["fixed"] is None or v < version(r["fixed"])) for r in ranges)

class Suite:
    def __init__(self, args):
        self.args = args
        self.out = pathlib.Path(args.out)
        self.out.mkdir(parents=True, exist_ok=True)
        self.lock = threading.Lock()
        self.counter = 0
        self.key_namespace = uuid.uuid4().hex
        self.events = []
        self.results = []

    def call(self, method, path, body=None, token=None, key="auto", expected=200, code=None, raw=None):
        with self.lock:
            self.counter += 1
            seq = self.counter
        headers = {}
        if token is not None:
            headers["Authorization"] = "Bearer " + token
        if key == "auto":
            key = "review-" + self.key_namespace + "-" + str(seq)
        if key is not None:
            headers["Idempotency-Key"] = key
        data = raw if raw is not None else (json.dumps(body, separators=(",", ":")).encode() if body is not None else None)
        if data is not None:
            headers["Content-Type"] = "application/json"
        req = urllib.request.Request(self.args.url + path, data=data, headers=headers, method=method)
        start = time.perf_counter()
        try:
            response = urllib.request.urlopen(req, timeout=15)
        except urllib.error.HTTPError as err:
            response = err
        except Exception as err:
            event=dict(seq=seq,method=method,path=path,body=body,caller=token,key=key,status=None,response=None,
                       seconds=time.perf_counter()-start,transport_error=repr(err))
            with self.lock:
                self.events.append(event)
                with (self.out/"http.jsonl").open("a") as log:log.write(json.dumps(event,sort_keys=True)+"\n")
            raise
        with response:
            status, payload = response.status, response.read()
        elapsed = time.perf_counter() - start
        try:
            result = json.loads(payload) if payload else None
        except Exception:
            result = {"non_json": payload.decode(errors="replace")}
        event = dict(seq=seq, method=method, path=path, body=body, raw=raw.decode(errors="replace") if raw else None,
                     caller=token, key=key, status=status, response=result, seconds=elapsed)
        with self.lock:
            self.events.append(event)
            with (self.out / "http.jsonl").open("a") as log:
                log.write(json.dumps(event, sort_keys=True) + "\n")
        if expected is not None:
            assert status == expected, event
        if code is not None:
            assert result.get("error", {}).get("code") == code, event
        if status >= 400:
            assert isinstance(result, dict) and isinstance(result.get("error"), dict), event
            assert isinstance(result["error"].get("code"), str) and isinstance(result["error"].get("message"), str), event
        if self.args.strict_timing:
            limit = 10 if path in ("/_test/reset", "/_test/import") and method == "POST" else 1
            assert elapsed < limit, event
        return status, result

    def reset(self, body=None):
        self.call("POST", "/_test/reset", body or copy.deepcopy(RESET), expected=204)

    def post(self, path, body, token="feed", **kw):
        return self.call("POST", path, body, token, **kw)[1]

    def get(self, path, token="ops", **kw):
        return self.call("GET", path, token=token, **kw)[1]

    def release(self, v="1.0.0", day=0, package="p", **kw):
        return self.post("/releases", {"package": package, "version": v, "day": day}, expected=201, **kw)

    def advisory(self, aid="A", day=0, package="p", severity=90, ranges=None, likelihood=1000, **kw):
        return self.post("/advisories", dict(advisory_id=aid, package=package, ranges=ranges or [{"introduced": None, "fixed": "2.0.0"}], severity=severity, likelihood=likelihood, day=day), expected=201, **kw)

    def scan(self, packages, day=0, dep="d1", **kw):
        return self.post("/deployments/" + dep + "/scans", {"packages": packages, "day": day}, token="scanner", **kw)

    def exposures(self, suffix="", token="ops"):
        return self.get("/exposures" + suffix, token)
