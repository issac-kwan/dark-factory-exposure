#!/usr/bin/env python3
"""Stage2 acknowledged-state checkpoint for host-controlled SIGKILL and import."""
import argparse
import json
import pathlib
from api_checks import Suite

p=argparse.ArgumentParser();p.add_argument("--url",required=True);p.add_argument("--out",required=True);p.add_argument("--action",choices=["seed","check","import-check"],required=True);a=p.parse_args();a.strict_timing=True
s=Suite(a);checkpoint=pathlib.Path(a.out)/"stage2-checkpoint.json"
if a.action=="seed":
    s.reset();saved=[]
    def post(path,body,token,key,status,code=None):
        response=s.call("POST",path,body,token,key=key,expected=status,code=code)
        saved.append(dict(path=path,body=body,token=token,key=key,status=status,response=response[1]))
        return response
    for v in ["1.0.0-rc","2.0.0+original"]:post("/releases",dict(ecosystem="wren",package="p",version=v,day=0),"feed","release-"+v,201)
    s.advisory2("wren",fixed="2.0.0")
    s.scan([dict(ecosystem="wren",package="p",version="1.0.0-rc")])
    post("/yanks",dict(ecosystem="wren",package="p",version="3.0.0",day=0),"feed","refused-yank",409,"unknown_release")
    s.release2("wren","3.0.0")
    post("/yanks",dict(ecosystem="wren",package="p",version="2.0.0+other",day=0),"feed","accepted-yank",200)
    post("/freezes",dict(deployment_id="d1",day=1,**{"from":2,"until":3}),"team1","accepted-freeze",201)
    post("/plans",dict(day=1,slots=1),"ops","saved-plan",201)
    for body in [dict(role="feed",token="feed-new",day=1),dict(role="scanner",token="scanner-new",day=1),dict(team_id="t1",token="team-new",day=1)]:s.post("/tokens",body,token="ops")
    for r in saved:r["token"]={"feed":"feed-new","scanner":"scanner-new","team1":"team-new"}.get(r["token"],r["token"])
    reads={path:s.get(path) for path in ["/summary","/deployments/d1","/exposures","/advisories/A"]}
    checkpoint.write_text(json.dumps(dict(reads=reads,saved=saved,export=s.get("/_test/export",token=None)),sort_keys=True))
else:
    expected=json.loads(checkpoint.read_text())
    if a.action=="import-check":s.call("POST","/_test/import",expected["export"],expected=204)
    assert {path:s.get(path) for path in expected["reads"]}==expected["reads"]
    assert s.get("/_test/export",token=None)==expected["export"]
    for r in expected["saved"]:
        assert s.call("POST",r["path"],r["body"],r["token"],key=r["key"],expected=r["status"])==(r["status"],r["response"]),r
    s.get("/deployments/d1",token="team-new")
    for old in ["feed","scanner","team1"]:s.get("/deployments/d1",token=old,expected=401,code="unauthenticated")
    assert s.get("/_test/export",token=None)==expected["export"]
print(json.dumps(dict(action=a.action,status="PASS",requests=len(s.events),max_seconds=max(e["seconds"] for e in s.events))))
