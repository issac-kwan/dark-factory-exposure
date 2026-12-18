#!/usr/bin/env python3
"""Generate genuine legacy migration fixture only by HTTP to frozen Stage1 image."""
import argparse
import hashlib
import json
import pathlib
from http_client import Suite

p=argparse.ArgumentParser();p.add_argument("--url",required=True);p.add_argument("--out",required=True);a=p.parse_args();a.strict_timing=True
s=Suite(a);s.reset()
s.release(key="legacy-release");s.release("2.0.0",key="legacy-target")
s.scan([dict(package="q",version="1.0.0")],key="legacy-refusal",expected=409,code="unknown_release")
s.release(package="q",key="legacy-later-release")
s.scan([dict(package="p",version="1.0.0")],day=1,key="legacy-scan")
s.advisory(day=2,key="legacy-advisory")
s.call("POST","/plans",dict(day=3,slots=1),"ops",key="legacy-plan",expected=201)
for body,key in [(dict(role="feed",token="feed-new",day=3),"legacy-feed-rotation"),
                 (dict(role="scanner",token="scanner-new",day=3),"legacy-scanner-rotation"),
                 (dict(team_id="t1",token="team-new",day=3),"legacy-team-rotation")]:
    s.call("POST","/tokens",body,"ops",key=key)
s.call("POST","/releases",dict(package="stale",version="1.0.0",day=2),"feed-new",key="legacy-stale",expected=409,code="stale_time")
s.call("POST","/advisories/Z/exploited",dict(day=3),"feed-new",key="legacy-path-refusal",expected=404,code="not_found")
s.call("POST","/advisories",dict(advisory_id="Z",package="p",ranges=[dict(introduced=None,fixed=None)],severity=0,likelihood=0,day=3),"feed-new",key="legacy-later-advisory",expected=201)
doc=s.get("/_test/export",token=None)
out=pathlib.Path(a.out);fixture=out/"genuine-stage1-refusals.json";fixture.write_text(json.dumps(doc,sort_keys=True))
snapshot={path:s.get(path) for path in ["/summary","/deployments/d1","/exposures","/advisories/A","/advisories/Z"]}
(out/"legacy-state.json").write_text(json.dumps(snapshot,indent=2))
assert any(r["status"]==409 for r in doc["payload"]["records"]) and any(r["status"]==404 for r in doc["payload"]["records"])
print(json.dumps(dict(status="PASS",fixture=str(fixture),sha256=hashlib.sha256(fixture.read_bytes()).hexdigest(),records=len(doc["payload"]["records"]))))
