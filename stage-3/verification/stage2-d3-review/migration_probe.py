#!/usr/bin/env python3
"""Independently replay genuine old completed responses through Stage2 restart."""
import argparse
import base64
import hashlib
import json
import pathlib
from api_checks import Suite

p=argparse.ArgumentParser();p.add_argument("--url",required=True);p.add_argument("--out",required=True);p.add_argument("--legacy",required=True);p.add_argument("--action",choices=["seed","check"],required=True);a=p.parse_args();a.strict_timing=True
s=Suite(a);path=pathlib.Path(a.legacy);doc=json.loads(path.read_text());records=doc["payload"]["records"]
tokens={"role:"+role:doc["payload"]["initial"][role+"_token"] for role in ["feed","scanner","ops"]}
tokens.update({"team:"+t["team_id"]:t["token"] for t in doc["payload"]["initial"]["teams"]})
for record in records:
    if record["path"]=="/tokens" and record["status"]==200:
        body=json.loads(base64.b64decode(record["raw"]));caller="role:"+body["role"] if "role" in body else "team:"+body["team_id"];tokens[caller]=body["token"]
def replay_all():
    for r in records:
        assert s.call("POST",r["path"],token=tokens[r["caller"]],key=r["key"],raw=base64.b64decode(r["raw"]),expected=r["status"])==(r["status"],r["response"]),r
checkpoint=pathlib.Path(a.out)/"migration-checkpoint.json"
if a.action=="seed":
    s.reset();s.call("POST","/_test/import",doc,expected=204);replay_all()
    day=s.get("/summary")["day"]+1
    body=dict(ecosystem="wren",package="continuation",version="1.0.0-rc.2+original",day=day)
    accepted=s.call("POST","/releases",body,tokens["role:feed"],key="after-legacy-takeover",expected=201)
    exported=s.get("/_test/export",token=None)
    s.reset();s.call("POST","/_test/import",exported,expected=204);replay_all()
    reads={path:s.get(path) for path in ["/summary","/deployments/d1","/exposures"]}
    checkpoint.write_text(json.dumps(dict(reads=reads,export=exported,body=body,response=accepted[1]),sort_keys=True))
else:
    expected=json.loads(checkpoint.read_text())
    assert {path:s.get(path) for path in expected["reads"]}==expected["reads"]
    assert s.get("/_test/export",token=None)==expected["export"]
    replay_all()
    assert s.call("POST","/releases",expected["body"],tokens["role:feed"],key="after-legacy-takeover",expected=201)==(201,expected["response"])
    assert s.get("/_test/export",token=None)==expected["export"]
print(json.dumps(dict(action=a.action,status="PASS",legacy_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),legacy_records=len(records),statuses=sorted(set(r["status"] for r in records)),requests=len(s.events))))
