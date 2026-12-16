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

    def basic(self):
        self.reset()
        assert self.get("/deployments/d1")["deployment"]["last_scan_day"] is None
        self.release("1.9.0")
        self.release("1.10.0")
        self.advisory(ranges=[{"introduced": "1.9.0", "fixed": "1.10.0"}])
        self.scan([{"package": "p", "version": "1.9.0"}])
        e = self.exposures()["exposures"][0]
        assert e == dict(deployment_id="d1", advisory_id="A", package="p", version="1.9.0", opened_day=0, fix_by=7, exploited=False, overdue=False), e
        before = self.get("/deployments/d1")
        p = self.post("/plans", {"day": 0, "slots": 5}, token="ops", expected=201)["plan"]
        assert p["upgrades"] == [{"deployment_id": "d1", "package": "p", "version": "1.10.0"}], p
        assert self.get("/deployments/d1") == before
        self.scan([{"package": "p", "version": "1.10.0"}], day=1)
        assert self.exposures() == {"exposures": [], "has_more": False}
        self.scan([{"package": "p", "version": "1.9.0"}], day=2)
        e = self.exposures()["exposures"][0]
        assert (e["opened_day"], e["fix_by"]) == (2, 9)
        self.scan([], day=3)
        assert not self.exposures()["exposures"]

    def severity_and_risk(self):
        self.reset()
        self.release()
        self.scan([{"package": "p", "version": "1.0.0"}])
        bands = [(0, 180), (39, 180), (40, 90), (69, 90), (70, 30), (89, 30), (90, 7), (100, 7)]
        for sev, delta in bands:
            self.advisory(str(sev), day=1, severity=sev, likelihood=0)
        es = self.exposures()["exposures"]
        assert {e["advisory_id"]: e["fix_by"] for e in es} == {str(s): 1+d for s,d in bands}
        self.post("/advisories/90/exploited", {"day": 8})
        assert not any(e["overdue"] for e in self.exposures()["exposures"])
        self.post("/deployments/d1/changes", {"day": 9, "criticality": 5, "windows": [2]}, token="ops")
        expected = sum(5*s*(10 if s == 90 else 1)*(5 if 9 > 1+d else 1) for s,d in bands)
        summary = self.get("/summary")
        assert summary == dict(day=9, open_exposures=8, overdue=2, exploited_open=1, risk=expected), summary
        self.release("1.1.0", day=9)
        self.scan([{"package": "p", "version": "1.1.0"}], day=9)
        assert {e["advisory_id"]: (e["opened_day"], e["fix_by"]) for e in self.exposures()["exposures"]} == {str(s): (1,1+d) for s,d in bands}

    def strict_validation(self):
        self.reset()
        bad_versions = ["01.0.0", "1.00.0", "1.0.00", "1.0", "1.0.0.0", "1.0.0-a", "+1.0.0", " 1.0.0", "1.0.0\n", "1000000000.0.0", "١.0.0", 1, None]
        for v in bad_versions:
            self.post("/releases", dict(package="p", version=v, day=0), expected=422, code="validation_failed")
        self.release("999999999.999999999.999999999")
        for field, vals in [("day", [-1, True, 1.0, "1", None]), ("package", ["P", "-p", "a"*65, "p\n", ""])]:
            for val in vals:
                b = dict(package="p", version="0.0.0", day=0); b[field] = val
                self.post("/releases", b, expected=422, code="validation_failed")
        for b in [None, [], {}, {"package":"p","version":"0.0.0","day":0,"extra":1}]:
            self.call("POST", "/releases", b, "feed", expected=422, code="validation_failed", raw=b"null" if b is None else None)
        self.call("POST", "/releases", token="feed", raw=b'{"day":', expected=422, code="validation_failed")
        for r in [[], [{"introduced":"2.0.0","fixed":"2.0.0"}], [{"introduced":"3.0.0","fixed":"2.0.0"}], [{"introduced":None,"fixed":None,"extra":0}], [{}], [{"introduced":None,"fixed":None}]*11]:
            self.post("/advisories", dict(advisory_id="A", package="p", ranges=r, severity=0, likelihood=0, day=0), expected=422, code="validation_failed")
        for windows in [[], [0,0], [7], [-1], [True], [1.0]]:
            self.post("/deployments/d1/changes", dict(day=0, windows=windows), token="ops", expected=422, code="validation_failed")
        self.post("/deployments/d1/changes", {"day":0}, token="ops", expected=422, code="validation_failed")
        self.scan([{"package":"p","version":"0.0.0"}]*2, expected=422, code="validation_failed")
        for limit in ["0", "501", "-1", "1.0", "abc"]:
            self.get("/exposures?limit="+limit, expected=422, code="validation_failed")
        for cursor in ["x", "x/y/z", "/y", "x/", "x/%24"]:
            self.get("/exposures?after="+cursor, expected=422, code="validation_failed")

    def reset_atomic(self):
        self.reset(); self.release()
        before = self.get("/_test/export", token=None)
        variants = []
        for key in RESET:
            b=copy.deepcopy(RESET); del b[key]; variants.append(b)
        for kind in ("teams", "deployments"):
            b=copy.deepcopy(RESET); b[kind].append(copy.deepcopy(b[kind][0])); variants.append(b)
        b=copy.deepcopy(RESET); b["teams"][0]["token"]="feed"; variants.append(b)
        b=copy.deepcopy(RESET); b["deployments"][0]["team_id"]="missing"; variants.append(b)
        b=copy.deepcopy(RESET); b["deployments"][0]["extra"]=True; variants.append(b)
        for b in variants:
            self.call("POST", "/_test/reset", b, expected=422, code="validation_failed")
            assert self.get("/_test/export", token=None) == before
        self.reset()
        assert self.get("/summary") == dict(day=0,open_exposures=0,overdue=0,exploited_open=0,risk=0)

    def acl_precedence(self):
        self.reset()
        for token, status, code in [(None,401,"unauthenticated"),("bad",401,"unauthenticated"),("scanner",403,"forbidden")]:
            self.call("POST", "/advisories/unknown/exploited", {}, token, key=None, expected=status, code=code)
        self.call("POST", "/advisories/unknown/exploited", {}, "feed", key=None, expected=404, code="not_found")
        self.get("/deployments/d2", token="team1", expected=404, code="not_found")
        self.get("/exposures?deployment_id=d2", token="team1", expected=404, code="not_found")
        self.get("/deployments/d1", token="team1")
        for path in ["/summary", "/advisories/A"]:
            self.get(path, token="team1", expected=403, code="forbidden")
        for role in ["feed","scanner","team1","team2"]:
            self.post("/plans", {"day":0,"slots":0}, token=role, expected=403, code="forbidden")
        self.release(key="same")
        self.post("/releases", {"package":"p","version":"1.0.0","day":0,"extra":1}, key="same", expected=422, code="validation_failed")
        self.post("/releases", {"package":"q","version":"1.0.0","day":0}, key="same", expected=409, code="idempotency_key_reuse")
        self.release("2.0.0", day=10)
        self.post("/releases", {"package":"p","version":"2.0.0","day":0}, expected=409, code="stale_time")
        self.scan([{"package":"p","version":"3.0.0"}], day=0, expected=409, code="stale_time")
        self.post("/releases", {"package":"p","version":"2.0.0","day":99}, expected=409, code="already_released")
        assert self.get("/summary")["day"] == 10

    def acl_matrix(self):
        endpoints=[("POST","/releases",dict(package="p",version="1.0.0",day=0),{"feed":201}),
                   ("POST","/advisories",dict(advisory_id="B",package="p",ranges=[dict(introduced=None,fixed=None)],severity=1,likelihood=1,day=0),{"feed":201}),
                   ("POST","/advisories/A/exploited",dict(day=0),{"feed":200}),
                   ("POST","/deployments/d1/scans",dict(day=0,packages=[]),{"scanner":200}),
                   ("POST","/deployments/d1/changes",dict(day=0,criticality=1),{"ops":200}),
                   ("POST","/plans",dict(day=0,slots=0),{"ops":201}),
                   ("GET","/deployments/d1",None,{"ops":200,"team1":200,"team2":404}),
                   ("GET","/deployments/d2",None,{"ops":200,"team2":200,"team1":404}),
                   ("GET","/exposures",None,{"ops":200,"team1":200,"team2":200}),
                   ("GET","/advisories/A",None,{"ops":200}),
                   ("GET","/summary",None,{"ops":200}),
                   ("POST","/tokens",dict(team_id="t1",token="fresh-team",day=0),{"ops":200})]
        for role in ["feed","scanner","ops","team1","team2",None,"unknown"]:
            self.reset();self.advisory()
            for method,path,body,permissions in endpoints:
                status=401 if role in (None,"unknown") else permissions.get(role,403)
                code={401:"unauthenticated",403:"forbidden",404:"not_found"}.get(status)
                self.call(method,path,body,role,expected=status,code=code)

    def retries_tokens(self):
        self.reset()
        b={"package":"p","version":"1.0.0","day":0}
        first=self.call("POST","/releases",b,"feed",key="ret",expected=201)
        self.release("2.0.0",day=3)
        assert self.call("POST","/releases",b,"feed",key="ret",expected=201)==first
        refused_body={"packages":[{"package":"q","version":"1.0.0"}],"day":3}
        refusal=self.call("POST","/deployments/d1/scans",refused_body,"scanner",key="refused",expected=409,code="unknown_release")
        self.release(day=3,package="q")
        assert self.call("POST","/deployments/d1/scans",refused_body,"scanner",key="refused",expected=409)==refusal
        self.post("/tokens",{"role":"feed","token":"feed-new","day":3},token="ops")
        self.get("/summary",token="feed",expected=401,code="unauthenticated")
        assert self.call("POST","/releases",b,"feed-new",key="ret",expected=201)==first
        self.post("/tokens",{"role":"scanner","token":"scanner-new","day":3},token="ops")
        assert self.call("POST","/deployments/d1/scans",refused_body,"scanner-new",key="refused",expected=409)==refusal
        self.call("POST","/deployments/d1/scans",refused_body,"scanner",key="refused",expected=401,code="unauthenticated")
        assert self.get("/deployments/d1")["deployment"]["packages"]==[]
        for stolen in ["feed","feed-new","scanner","ops","team1"]:
            self.post("/tokens",{"team_id":"t1","token":stolen,"day":3},token="ops",expected=409,code="token_taken")
        self.post("/tokens",{"team_id":"t1","token":"team-new","day":3},token="ops")
        self.get("/deployments/d1",token="team1",expected=401,code="unauthenticated")
        self.get("/deployments/d1",token="team-new")
        for body in [{"role":"ops","token":"x","day":3},{"role":"feed","team_id":"t1","token":"x","day":3},{"feed":True,"token":"x","day":3}]:
            self.post("/tokens",body,token="ops",expected=422,code="validation_failed")
        self.post("/tokens",{"team_id":"missing","token":"x","day":3},token="ops",expected=404,code="not_found")
        for key in [None,"","x"*201]:
            self.call("POST","/plans",{"day":3,"slots":0},"ops",key=key,expected=422,code="validation_failed")
        self.call("POST","/plans",{"day":3,"slots":0},"ops",key="x"*200,expected=201)

    def transfer(self):
        self.reset(); self.release(); self.release("2.0.0")
        self.advisory(); self.scan([{"package":"p","version":"1.0.0"}])
        self.post("/advisories/A/exploited",{"day":1},key="exploit")
        self.post("/deployments/d1/changes",{"day":2,"criticality":5},token="ops",key="change")
        plan_body={"day":3,"slots":1}
        plan=self.call("POST","/plans",plan_body,"ops",key="plan",expected=201)
        self.post("/tokens",{"role":"scanner","token":"scanner-new","day":3},token="ops",key="rotate")
        before={p:self.get(p) for p in ["/summary","/deployments/d1","/exposures","/advisories/A"]}
        exported=self.get("/_test/export",token=None)
        (self.out/"export.json").write_text(json.dumps(exported,sort_keys=True))
        for bad in [None,{},[],{"anything":1},dict(exported,unexpected=1) if isinstance(exported,dict) else {"bad":exported}]:
            self.call("POST","/_test/import",bad,expected=422,code="validation_failed",raw=b"null" if bad is None else None)
            assert self.get("/_test/export",token=None)==exported
        self.reset()
        self.call("POST","/_test/import",exported,expected=204)
        assert {p:self.get(p) for p in before}==before
        assert self.call("POST","/plans",plan_body,"ops",key="plan",expected=201)==plan
        self.scan([],day=3,expected=401,code="unauthenticated")
        self.call("POST","/deployments/d1/scans",{"day":3,"packages":[]},"scanner-new")
        self.post("/tokens",{"team_id":"t1","token":"scanner","day":3},token="ops",expected=409,code="token_taken")

    def huge_days(self):
        self.reset(); self.release(); self.scan([{"package":"p","version":"1.0.0"}])
        day=10**60+3
        self.advisory(day=day)
        e=self.exposures()["exposures"][0]
        assert e["opened_day"]==day and e["fix_by"]==day+7,e
        self.post("/deployments/d1/changes",{"day":day+8,"windows":[(day+8)%7]},token="ops")
        assert self.get("/summary")==dict(day=day+8,open_exposures=1,overdue=1,exploited_open=0,risk=1350)

    def pagination_ranges(self):
        self.reset()
        for v in ["0.0.0","1.0.0","2.0.0","3.0.0","4.0.0"]:self.release(v)
        ranges=[{"introduced":None,"fixed":"1.0.0"},{"introduced":"2.0.0","fixed":"3.0.0"},{"introduced":"4.0.0","fixed":None}]
        for aid in ["a","Z","A", "0", "a.1", "a-1"]:self.advisory(aid,ranges=ranges)
        for v, expected_count in [("0.0.0",6),("1.0.0",0),("2.0.0",6),("3.0.0",0),("4.0.0",6)]:
            self.scan([{"package":"p","version":v}])
            assert len(self.exposures()["exposures"])==expected_count
        self.scan([{"package":"p","version":"4.0.0"}],dep="d2")
        all_rows=self.exposures()["exposures"]
        assert [(e["deployment_id"],e["advisory_id"]) for e in all_rows]==sorted((e["deployment_id"],e["advisory_id"]) for e in all_rows)
        result=[]; cursor=None
        while True:
            suffix="?limit=3" + ("&after="+urllib.parse.quote(cursor,safe="") if cursor else "")
            page=self.exposures(suffix); result.extend(page["exposures"])
            if not page["has_more"]:break
            last=page["exposures"][-1];cursor=last["deployment_id"]+"/"+last["advisory_id"]
        assert result==all_rows
        assert len(self.exposures(token="team1")["exposures"])==6
        assert all(e["deployment_id"]=="d2" for e in self.exposures("?deployment_id=d2")["exposures"])
        cursor_page=self.exposures("?after=d1/B")
        assert cursor_page["exposures"]==[e for e in all_rows if (e["deployment_id"],e["advisory_id"])>("d1","B")]

    def refusal_replay(self):
        self.reset(); self.release()
        self.release("2.0.0",day=5)
        stale={"package":"q","version":"1.0.0","day":0}
        saved=self.call("POST","/releases",stale,"feed",key="stale-refusal",expected=409,code="stale_time")
        self.release("3.0.0",day=6)
        assert self.call("POST","/releases",stale,"feed",key="stale-refusal",expected=409)==saved

        self.post("/advisories",{"advisory_id":"A","package":"q","ranges":[{"introduced":None,"fixed":None}],"severity":0,"likelihood":1000,"day":6},key="cross-path",expected=201)
        self.call("POST","/releases",{"package":"q","version":"1.0.0","day":6},"feed",key="cross-path",expected=409,code="idempotency_key_reuse")
        # Caller namespaces are separate, and replay must not reapply an old scan.
        old={"packages":[{"package":"p","version":"1.0.0"}],"day":6}
        success=self.call("POST","/deployments/d1/scans",old,"scanner",key="same",expected=200)
        self.call("POST","/plans",{"day":6,"slots":0},"ops",key="same",expected=201)
        self.scan([],day=7)
        assert self.call("POST","/deployments/d1/scans",old,"scanner",key="same",expected=200)==success
        assert self.get("/deployments/d1")["deployment"]["packages"]==[]
        exported=self.get("/_test/export",token=None)
        self.reset();self.call("POST","/_test/import",exported,expected=204)
        assert self.call("POST","/releases",stale,"feed",key="stale-refusal",expected=409)==saved

    def path_refusal_replay(self):
        self.reset()
        body={"day":0}
        first=self.call("POST","/advisories/A/exploited",body,"feed",key="unknown-path",expected=404,code="not_found")
        self.advisory()
        assert self.call("POST","/advisories/A/exploited",body,"feed",key="unknown-path",expected=404)==first
        assert self.get("/advisories/A")["advisory"]["exploited_day"] is None

    def transfer_plan_corruption(self):
        self.reset();self.release();self.release("2.0.0");self.advisory()
        self.scan([{"package":"p","version":"1.0.0"}])
        self.scan([{"package":"p","version":"1.0.0"}],dep="d2")
        self.post("/plans",{"day":1,"slots":5},token="ops",expected=201,key="saved-plan")
        exported=self.get("/_test/export",token=None)
        # Format-aware corruption is supplementary to format-agnostic round-trip tests.
        # Re-signing the envelope forces semantic validation rather than checksum-only rejection.
        assert isinstance(exported,dict) and "payload" in exported and "records" in exported["payload"],"Update corruption adapter if service export format changes"
        mutations=[]
        for field,val in [("deployment_id","missing"),("deployment_id","d2"),("package","missing"),("version","9.0.0"),("version","1.0.0"),("version","01.0.0")]:
            mutations.append(("upgrade-"+field+"-"+val,lambda p,f=field,v=val:p["upgrades"][0].__setitem__(f,v)))
        mutations += [("duplicate-pair",lambda p:p["upgrades"].append(copy.deepcopy(p["upgrades"][0]))),
                      ("underfilled",lambda p:p.__setitem__("upgrades",[])),
                      ("wrong-day",lambda p:p.__setitem__("day",2)),
                      ("wrong-slots",lambda p:p.__setitem__("slots",4)),
                      ("extra-field",lambda p:p.__setitem__("unexpected",True))]
        for name,mutate in mutations:
            bad=copy.deepcopy(exported)
            records=[r for r in bad["payload"]["records"] if r["key"]=="saved-plan"]
            assert len(records)==1
            mutate(records[0]["response"]["plan"])
            encoded=json.dumps(bad["payload"],sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False).encode("ascii")
            bad["sha256"]=hashlib.sha256(encoded).hexdigest()
            self.call("POST","/_test/import",bad,expected=422,code="validation_failed")
            assert self.get("/_test/export",token=None)==exported,name

    def stored_plan_boundaries(self):
        for label,slots,introduces in [("zero-slots",0,False),("zero-weight",1,False),("negative-benefit",1,True)]:
            self.reset();self.release();self.release("2.0.0")
            self.advisory(severity=0)
            if introduces:
                self.advisory("B",severity=100,ranges=[{"introduced":"2.0.0","fixed":None}])
            self.scan([{"package":"p","version":"1.0.0"}])
            body={"day":0,"slots":slots}
            accepted=self.call("POST","/plans",body,"ops",key="boundary-plan",expected=201)
            upgrades=accepted[1]["plan"]["upgrades"]
            assert len(upgrades)==slots,(label,accepted)
            if slots:assert upgrades==[{"deployment_id":"d1","package":"p","version":"2.0.0"}]
            exported=self.get("/_test/export",token=None)
            self.reset();self.call("POST","/_test/import",exported,expected=204)
            assert self.call("POST","/plans",body,"ops",key="boundary-plan",expected=201)==accepted
            assert self.get("/deployments/d1")["deployment"]["packages"]==[{"package":"p","version":"1.0.0"}]
            bad=copy.deepcopy(exported)
            record=next(r for r in bad["payload"]["records"] if r["key"]=="boundary-plan")
            record["response"]["plan"]["upgrades"]=[] if slots else [{"deployment_id":"d1","package":"p","version":"2.0.0"}]
            encoded=json.dumps(bad["payload"],sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False).encode("ascii")
            bad["sha256"]=hashlib.sha256(encoded).hexdigest()
            self.call("POST","/_test/import",bad,expected=422,code="validation_failed")
            assert self.get("/_test/export",token=None)==exported,label

    def concurrent(self):
        self.reset()
        def run(i):
            return self.call("POST","/releases",{"package":"p","version":"1.0.0","day":0},"feed",key="race",expected=201)
        with cf.ThreadPoolExecutor(max_workers=50) as pool:
            results=list(pool.map(run,range(50)))
        assert all(x==results[0] for x in results)
        def plans(i):
            return self.call("POST","/plans",{"day":1,"slots":0},"ops",key="plan-race-"+str(i),expected=None)
        with cf.ThreadPoolExecutor(max_workers=50) as pool:
            results=list(pool.map(plans,range(50)))
        assert sum(s==201 for s,_ in results)==1,results
        assert all(s==201 or (s==409 and b["error"]["code"]=="already_planned") for s,b in results),results
        # Mixed bodies at one caller key must establish one immutable winner.
        def mixed(i):
            return self.call("POST","/releases",{"package":"q","version":str(i%2)+".0.0","day":1},"feed",key="mixed",expected=None)
        with cf.ThreadPoolExecutor(max_workers=50) as pool:
            results=list(pool.map(mixed,range(50)))
        winners={b["release"]["version"] for s,b in results if s==201}
        assert len(winners)==1 and sum(s==201 for s,_ in results)==25,results
        assert all(s==201 or (s==409 and b["error"]["code"]=="idempotency_key_reuse") for s,b in results),results

    def concurrent_scans(self):
        self.reset()
        for pkg in ["p","q"]:
            for i in range(25):self.release(f"{i}.0.0",package=pkg)
        barrier=threading.Barrier(50)
        def worker(i):
            barrier.wait(timeout=10)
            if i<25:
                return self.scan([dict(package=p,version=f"{i}.0.0") for p in ["p","q"]])
            for _ in range(5):
                packages=self.get("/deployments/d1")["deployment"]["packages"]
                assert packages==[] or (len(packages)==2 and [p["package"] for p in packages]==["p","q"] and packages[0]["version"]==packages[1]["version"]),packages
            return None
        with cf.ThreadPoolExecutor(max_workers=50) as pool:list(pool.map(worker,range(50)))
        dep=self.get("/deployments/d1")["deployment"]
        assert dep["last_scan_day"]==0 and len(dep["packages"])==2 and dep["packages"][0]["version"]==dep["packages"][1]["version"]

    def planning_oracle(self):
        rng=random.Random(57361)
        for iteration in range(12):
            self.reset()
            releases={"p":["1.0.0","1.9.0","1.10.0","2.0.0","3.0.0"],"q":["0.0.0","0.1.0","1.0.0"]}
            for pkg,vs in releases.items():
                for v in vs:self.release(v,package=pkg)
            advisories=[]
            for i in range(6):
                pkg=rng.choice(list(releases)); vs=releases[pkg]
                lo=rng.randrange(len(vs)-1); hi=rng.randrange(lo+1,len(vs))
                ranges=[{"introduced":vs[lo],"fixed":vs[hi]}]
                self.advisory(str(i),package=pkg,ranges=ranges,severity=rng.randrange(101))
                advisories.append(dict(advisory_id=str(i),package=pkg,ranges=ranges))
            for dep in ["d1","d2"]:
                self.scan([{"package":p,"version":rng.choice(vs[:-1])} for p,vs in releases.items()],dep=dep)
            day=iteration%7; slots=iteration%6
            deps={d:self.get("/deployments/"+d)["deployment"] for d in ["d1","d2"]}
            exp=self.exposures()["exposures"]
            upgrades=self.post("/plans",{"day":day,"slots":slots},token="ops",expected=201)["plan"]["upgrades"]
            seen=set()
            assert len(upgrades)<=slots
            for u in upgrades:
                dep=deps[u["deployment_id"]]; pair=(u["deployment_id"],u["package"])
                current={p["package"]:p["version"] for p in dep["packages"]}
                assert day%7 in dep["windows"] and pair not in seen and u["package"] in current,u
                assert u["version"] in releases[u["package"]] and version(u["version"])>version(current[u["package"]]),u
                seen.add(pair)
            if len(upgrades)<slots:
                for e in exp:
                    dep=deps[e["deployment_id"]]; pair=(e["deployment_id"],e["package"])
                    if pair in seen or day%7 not in dep["windows"]:continue
                    adv=next(a for a in advisories if a["advisory_id"]==e["advisory_id"])
                    assert not any(version(v)>version(e["version"]) and not contains(v,adv["ranges"]) for v in releases[e["package"]]),(upgrades,e)
            assert {d:self.get("/deployments/"+d)["deployment"] for d in deps}==deps

    def restart(self):
        assert self.args.container,"--container required for restart check"
        self.reset(); self.release(key="persist-release"); self.advisory(); self.scan([{"package":"p","version":"1.0.0"}])
        refused={"package":"p","version":"1.0.0","day":9}
        refusal=self.call("POST","/releases",refused,"feed",key="persist-refusal",expected=409)
        snapshot={p:self.get(p) for p in ["/summary","/deployments/d1","/exposures","/advisories/A"]}
        for cycle in range(3):
            subprocess.run([self.args.docker,"kill","--signal=KILL",self.args.container],check=True,capture_output=True)
            subprocess.run([self.args.docker,"start",self.args.container],check=True,capture_output=True)
            deadline=time.monotonic()+60
            while True:
                try:
                    self.get("/health",token=None);break
                except Exception:
                    if time.monotonic()>deadline:raise
                    time.sleep(.1)
            assert {p:self.get(p) for p in snapshot}==snapshot
            assert self.call("POST","/releases",refused,"feed",key="persist-refusal",expected=409)==refusal
            self.release(key="persist-release")

    def scale(self):
        reset=copy.deepcopy(RESET)
        reset["teams"]=[dict(team_id=f"t{i:02}",token=f"team{i:02}") for i in range(20)]
        reset["deployments"]=[dict(deployment_id=f"d{i:03}",team_id=f"t{i%20:02}",criticality=5,windows=list(range(7))) for i in range(300)]
        self.reset(reset)
        for p in range(100):
            for v in range(30):self.release(f"{v}.0.0",package=f"p{p:03}")
        # All 600 advisories affect packages installed on all deployments: 180,000 open exposures.
        for a in range(600):self.advisory(f"A{a:03}",package=f"p{a%30:03}",ranges=[{"introduced":None,"fixed":"29.0.0"}],severity=100)
        packages=[dict(package=f"p{p:03}",version="0.0.0") for p in range(30)]
        with cf.ThreadPoolExecutor(max_workers=50) as pool:
            list(pool.map(lambda i:self.scan(packages,dep=f"d{i:03}"),range(300)))
        assert self.get("/summary")["open_exposures"]==180000
        first=self.exposures("?limit=500")
        assert len(first["exposures"])==500 and first["has_more"] is True
        for day in range(180):
            plan=self.post("/plans",dict(day=day,slots=1000),token="ops",expected=201)["plan"]
            assert len(plan["upgrades"])==1000
        summary=self.get("/summary")
        assert summary==dict(day=179,open_exposures=180000,overdue=180000,exploited_open=0,risk=450000000),summary
        exported=self.get("/_test/export",token=None)
        self.call("POST","/_test/import",exported,expected=204)
        assert self.get("/summary")==summary

    def concentrated_scale(self):
        reset=copy.deepcopy(RESET)
        reset["teams"]=[dict(team_id=f"t{i:02}",token=f"team{i:02}") for i in range(20)]
        reset["deployments"]=[dict(deployment_id=f"d{i:03}",team_id=f"t{i%20:02}",criticality=5,windows=list(range(7))) for i in range(300)]
        self.reset(reset)
        for v in range(3000):self.release(f"{v}.0.0",package="concentrated")
        for a in range(600):self.advisory(f"A{a:03}",package="concentrated",ranges=[{"introduced":None,"fixed":"2999.0.0"}],severity=100)
        for i in range(300):
            current=i if self.args.distinct_currents else 0
            self.scan([dict(package="concentrated",version=f"{current}.0.0")],dep=f"d{i:03}")
        expected=dict(day=0,open_exposures=180000,overdue=0,exploited_open=0,risk=90000000)
        assert self.get("/summary")==expected
        barrier=threading.Barrier(50)
        start_seq=self.counter
        def summary(_):
            barrier.wait(timeout=10)
            return self.get("/summary")
        with cf.ThreadPoolExecutor(max_workers=50) as pool:
            observations=list(pool.map(summary,range(50)))
        assert all(s==expected for s in observations)
        read_events=[e for e in self.events if e["seq"]>start_seq]
        start=time.perf_counter()
        plan=self.post("/plans",dict(day=0,slots=1000),token="ops",expected=201)["plan"]
        plan_seconds=time.perf_counter()-start
        assert len(plan["upgrades"])==300
        assert len({(u["deployment_id"],u["package"]) for u in plan["upgrades"]})==300
        assert all(u["package"]=="concentrated" and u["version"]=="2999.0.0" for u in plan["upgrades"])
        report=dict(summary_requests=50,summary_max_seconds=max(e["seconds"] for e in read_events),plan_seconds=plan_seconds,open_exposures=180000,releases_one_package=3000,advisories_one_package=600,distinct_current_versions=self.args.distinct_currents)
        (self.out/"concentrated-timing.json").write_text(json.dumps(report,indent=2))
        assert report["summary_max_seconds"]<1,report
        assert plan_seconds<1,report

    def mixed_refusal_summary(self):
        # Requires concentrated_scale to have seeded the existing disposable service.
        expected=self.get("/summary")
        assert expected["open_exposures"]==180000 and expected["day"]==0,expected
        barrier=threading.Barrier(50)
        start_seq=self.counter
        def worker(i):
            for round_number in range(6):
                barrier.wait(timeout=10)
                if i<25:
                    self.post("/releases",dict(package="concentrated",version="0.0.0",day=0),expected=409,code="already_released")
                else:assert self.get("/summary")==expected
        with cf.ThreadPoolExecutor(max_workers=50) as pool:list(pool.map(worker,range(50)))
        events=[e for e in self.events if e["seq"]>start_seq]
        report=dict(requests=len(events),summary_requests=sum(e["path"]=="/summary" for e in events),max_seconds=max(e["seconds"] for e in events),over_one_second=sum(e["seconds"]>=1 for e in events))
        (self.out/"mixed-timing.json").write_text(json.dumps(report,indent=2))
        assert report["max_seconds"]<1,report

    def fragmented_scale(self):
        self.adversarial_scale("fragmented")

    def incomparable_scale(self):
        self.adversarial_scale("incomparable")

    def adversarial_scale(self,shape):
        reset=copy.deepcopy(RESET)
        reset["deployments"]=[dict(deployment_id=f"d{i:03}",team_id="t1",criticality=5,windows=list(range(7))) for i in range(300)]
        self.reset(reset)
        for v in range(3000):self.release(f"{v}.0.0")
        sets=[]
        if shape=="fragmented":
            for aid in range(600):
                offset=aid%30
                sets.append([dict(introduced=f"{block*300+offset}.0.0",fixed=f"{block*300+offset+150}.0.0") for block in range(10)])
            currents=[i*10 for i in range(300)]
        else:
            # Decimal digit memberships give every release a unique four-member
            # set. Split each digit's runs into <=10 ranges/advisory, preserving
            # constant cardinality. Thus no different target set is a subset.
            for place in [1,10,100,1000]:
                for digit in range(10):
                    runs=[dict(introduced=f"{start}.0.0",fixed=f"{min(3000,start+place)}.0.0") for start in range(digit*place,3000,place*10)]
                    sets.extend(runs[i:i+10] for i in range(0,len(runs),10))
            assert len(sets)==343,len(sets)
            sets += [[dict(introduced=None,fixed=None)] for _ in range(600-len(sets))]
            currents=list(range(300))
        for i,ranges in enumerate(sets):self.advisory(f"A{i:03}",severity=100,ranges=ranges)
        expected_exposures=0;eligible=set();active_by_dep={}
        for i,current in enumerate(currents):
            did=f"d{i:03}";text=f"{current}.0.0"
            active=[r for r in sets if contains(text,r)]
            expected_exposures+=len(active);active_by_dep[did]=active
            if active:eligible.add(did)
            self.scan([dict(package="p",version=text)],dep=did)
        assert self.get("/summary")["open_exposures"]==expected_exposures
        start=time.perf_counter()
        upgrades=self.post("/plans",dict(day=0,slots=1000),token="ops",expected=201)["plan"]["upgrades"]
        elapsed=time.perf_counter()-start
        assert len(upgrades)==len(eligible) and {u["deployment_id"] for u in upgrades}==eligible
        for u in upgrades:
            current=currents[int(u["deployment_id"][1:])]
            assert u["package"]=="p" and version(u["version"])[1:]==(0,0) and current<version(u["version"])[0]<3000
            assert any(not contains(u["version"],r) for r in active_by_dep[u["deployment_id"]])
        report=dict(shape=shape,releases=3000,advisories=600,deployments=300,open_exposures=expected_exposures,upgrades=len(upgrades),plan_seconds=elapsed)
        (self.out/(shape+"-timing.json")).write_text(json.dumps(report,indent=2))
        assert elapsed<1,report

    def cache_invalidation(self):
        self.reset();self.release(key="cache-release");self.release("2.0.0")
        assert self.get("/summary")["risk"]==0
        self.advisory();assert self.get("/summary")["open_exposures"]==0
        self.scan([dict(package="p",version="1.0.0")])
        assert self.get("/summary")["risk"]==270
        self.post("/plans",dict(day=0,slots=1),token="ops",expected=201)
        self.post("/deployments/d1/changes",dict(day=0,criticality=5),token="ops")
        assert self.get("/summary")["risk"]==450
        self.post("/advisories/A/exploited",dict(day=0))
        assert self.get("/summary")["risk"]==4500
        self.advisory("B",severity=40)
        assert self.get("/summary")["risk"]==4700
        self.release("3.0.0",day=8)
        assert self.get("/summary")==dict(day=8,open_exposures=2,overdue=1,exploited_open=1,risk=22700)
        self.post("/releases",dict(package="p",version="3.0.0",day=999),expected=409,code="already_released")
        self.call("POST","/releases",dict(package="p",version="1.0.0",day=0),"feed",key="cache-release",expected=201)
        assert self.get("/summary")["day"]==8 and self.get("/summary")["risk"]==22700
        self.scan([],day=8);assert self.get("/summary")["risk"]==0
        self.scan([dict(package="p",version="1.0.0")],day=8)
        assert self.get("/summary")==dict(day=8,open_exposures=2,overdue=0,exploited_open=1,risk=4700)
        exported=self.get("/_test/export",token=None)
        self.reset();self.call("POST","/_test/import",exported,expected=204)
        assert self.get("/summary")["risk"]==4700

    def range_oracle(self):
        rng=random.Random(88192)
        for fixture in range(30):
            self.reset()
            vs=["0.0.0","1.0.0","1.9.0","1.10.0","2.0.0","9.0.0","10.0.0","999999999.0.0"]
            for pkg in ["p","q"]:
                for v in vs:self.release(v,package=pkg)
            advs=[]
            for number in range(12):
                spans=[]
                for _ in range(rng.randint(1,5)):
                    lo,hi=sorted(rng.sample(range(len(vs)+2),2))
                    spans.append(dict(introduced=None if lo==0 else vs[lo-1],fixed=None if hi==len(vs)+1 else vs[hi-1]))
                a=dict(advisory_id=f"a{number}",package=rng.choice(["p","q"]),ranges=spans,severity=rng.choice([0,39,40,69,70,89,90,100]),likelihood=rng.randrange(1001),day=0)
                self.post("/advisories",a,expected=201);advs.append(a)
            for dep in ["d1","d2"]:self.scan([dict(package=p,version=rng.choice(vs[:-1])) for p in ["p","q"]],dep=dep)
            for day in [0,8,91]:
                deps={d:self.get("/deployments/"+d)["deployment"] for d in ["d1","d2"]}
                slots=rng.choice([0,1,3,1000])
                before=self.exposures()["exposures"]
                upgrades=self.post("/plans",dict(day=day,slots=slots),token="ops",expected=201)["plan"]["upgrades"]
                chosen=set()
                for u in upgrades:
                    pair=u["deployment_id"],u["package"]
                    dep=deps[u["deployment_id"]];current={p["package"]:p["version"] for p in dep["packages"]}
                    assert pair not in chosen and day%7 in dep["windows"] and u["version"] in vs and version(u["version"])>version(current[u["package"]]),u
                    chosen.add(pair)
                assert len(upgrades)<=slots
                if len(upgrades)<slots:
                    for e in before:
                        if (e["deployment_id"],e["package"]) in chosen or day%7 not in deps[e["deployment_id"]]["windows"]:continue
                        a=next(a for a in advs if a["advisory_id"]==e["advisory_id"])
                        assert not any(version(v)>version(e["version"]) and not contains(v,a["ranges"]) for v in vs),(fixture,day,e,upgrades)
                assert {d:self.get("/deployments/"+d)["deployment"] for d in deps}==deps

    def run(self):
        cases=["basic","severity_and_risk","strict_validation","reset_atomic","acl_precedence","acl_matrix","retries_tokens","transfer","huge_days","pagination_ranges","refusal_replay","path_refusal_replay","transfer_plan_corruption","stored_plan_boundaries","concurrent","concurrent_scans","planning_oracle"]
        if self.args.container:cases.append("restart")
        if self.args.scale:cases.append("scale")
        if self.args.concentrated:cases.append("concentrated_scale")
        if self.args.only:cases=self.args.only.split(",")
        for name in cases:
            start=time.perf_counter()
            try:
                getattr(self,name)();result=dict(case=name,status="PASS")
            except Exception as err:
                result=dict(case=name,status="FAIL",error=repr(err))
            result["seconds"]=time.perf_counter()-start
            self.results.append(result)
            print(json.dumps(result),flush=True)
            (self.out/"results.json").write_text(json.dumps(self.results,indent=2))
        timings=[e["seconds"] for e in self.events]
        report=dict(results=self.results,requests=len(timings),max_seconds=max(timings,default=0),over_one_second=sum(t>1 for t in timings),source_sha256=hashlib.sha256(pathlib.Path(__file__).read_bytes()).hexdigest())
        (self.out/"report.json").write_text(json.dumps(report,indent=2))
        return 1 if any(r["status"]=="FAIL" for r in self.results) else 0

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--url",default="http://127.0.0.1:18081")
    p.add_argument("--out",required=True)
    p.add_argument("--strict-timing",action="store_true")
    p.add_argument("--scale",action="store_true")
    p.add_argument("--concentrated",action="store_true")
    p.add_argument("--distinct-currents",action="store_true",help="concentrated scenario uses 300 different deployed versions")
    p.add_argument("--container")
    p.add_argument("--docker",default="docker")
    p.add_argument("--only")
    raise SystemExit(Suite(p.parse_args()).run())
