#!/usr/bin/env python3
"""HTTP-only checkpoint/restore probe; host driver performs abrupt container kills."""
import argparse
import base64
import hashlib
import json
import pathlib
from supplementary import Suite

p=argparse.ArgumentParser()
p.add_argument("--url",required=True)
p.add_argument("--out",required=True)
p.add_argument("--action",choices=["seed","check","import-check","large-seed","large-check"],required=True)
a=p.parse_args()
a.strict_timing=not a.action.startswith("large-")
s=Suite(a)
checkpoint=pathlib.Path(a.out)/"checkpoint.json"
if a.action=="large-seed":
    paths=["/summary","/deployments/d000","/deployments/d299","/exposures?limit=500"]
    reads={path:s.get(path) for path in paths}
    exported=s.get("/_test/export",token=None)
    plans=[r for r in exported["payload"]["records"] if r["path"]=="/plans" and r["status"]==201]
    assert len(plans)==180
    digest=hashlib.sha256(json.dumps(exported,sort_keys=True,separators=(",",":")).encode()).hexdigest()
    checkpoint.write_text(json.dumps(dict(reads=reads,digest=digest,plans=[plans[0],plans[-1]]),sort_keys=True))
elif a.action=="large-check":
    expected=json.loads(checkpoint.read_text())
    assert {path:s.get(path) for path in expected["reads"]}==expected["reads"]
    exported=s.get("/_test/export",token=None)
    digest=hashlib.sha256(json.dumps(exported,sort_keys=True,separators=(",",":")).encode()).hexdigest()
    assert digest==expected["digest"]
    for record in expected["plans"]:
        body=json.loads(base64.b64decode(record["raw"]))
        status,response=s.call("POST","/plans",body,"ops",key=record["key"],expected=201)
        assert status==record["status"] and response==record["response"]
elif a.action=="seed":
    s.reset();s.release(key="durable-release");s.release("2.0.0")
    s.advisory(day=1);s.scan([{"package":"p","version":"1.0.0"}],day=1)
    s.post("/advisories/A/exploited",{"day":2},key="durable-exploit")
    s.post("/deployments/d1/changes",{"day":2,"criticality":5,"windows":[3]},token="ops",key="durable-change")
    refused={"day":3,"packages":[{"package":"q","version":"1.0.0"}]}
    refusal=s.call("POST","/deployments/d1/scans",refused,"scanner",key="durable-refusal",expected=409,code="unknown_release")
    s.release(day=3,package="q")
    plan=s.call("POST","/plans",{"day":3,"slots":5},"ops",key="durable-plan",expected=201)
    s.post("/tokens",{"role":"feed","token":"feed-new","day":3},token="ops",key="durable-feed")
    s.post("/tokens",{"role":"scanner","token":"scanner-new","day":3},token="ops",key="durable-scanner")
    s.post("/tokens",{"team_id":"t1","token":"team-new","day":3},token="ops",key="durable-team")
    reads={path:s.get(path) for path in ["/summary","/deployments/d1","/exposures","/advisories/A"]}
    checkpoint.write_text(json.dumps(dict(reads=reads,export=s.get("/_test/export",token=None),refusal=refusal,plan=plan,refused_body=refused),sort_keys=True))
else:
    expected=json.loads(checkpoint.read_text())
    if a.action=="import-check":
        s.call("POST","/_test/import",expected["export"],expected=204)
    assert {path:s.get(path) for path in expected["reads"]}==expected["reads"]
    assert s.get("/_test/export",token=None)==expected["export"]
    assert list(s.call("POST","/deployments/d1/scans",expected["refused_body"],"scanner-new",key="durable-refusal",expected=409))==expected["refusal"]
    assert list(s.call("POST","/plans",{"day":3,"slots":5},"ops",key="durable-plan",expected=201))==expected["plan"]
    s.call("POST","/releases",{"package":"p","version":"1.0.0","day":0},"feed-new",key="durable-release",expected=201)
    s.get("/deployments/d1",token="team-new")
    for old in ["feed","scanner","team1"]:s.get("/deployments/d1",token=old,expected=401,code="unauthenticated")
    assert s.get("/_test/export",token=None)==expected["export"]
print(json.dumps(dict(action=a.action,status="PASS",requests=len(s.events),max_seconds=max(e["seconds"] for e in s.events))))
