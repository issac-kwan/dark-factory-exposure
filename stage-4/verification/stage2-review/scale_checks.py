#!/usr/bin/env python3
"""Bounded independent Stage2 volume/timing fixture; no service imports."""
import argparse
import concurrent.futures as cf
import copy
import json
import pathlib
import threading
import time
from api_checks import Suite
from http_client import RESET
from version_oracle import compare

p=argparse.ArgumentParser();p.add_argument("--url",required=True);p.add_argument("--out",required=True);p.add_argument("--profile",choices=["distributed","concentrated"],required=True);a=p.parse_args();a.strict_timing=False
s=Suite(a);out=pathlib.Path(a.out)
reset=copy.deepcopy(RESET)
reset["teams"]=[dict(team_id=f"t{i:02}",token=f"team{i:02}") for i in range(20)]
reset["deployments"]=[dict(deployment_id=f"d{i:03}",team_id=f"t{i%20:02}",criticality=5,windows=list(range(7))) for i in range(300)]
s.reset(reset)
if a.profile=="distributed":
    packages=[(["wren","plain","heron","crane"][i%4],f"p{i:03}") for i in range(100)]
    for eco,name in packages:
        for v in range(30):s.release2(eco,f"{v}.0.0",package=name)
    current=[dict(ecosystem=eco,package=name,version="0.0.0") for eco,name in packages[:30]]
    maximum=29
else:
    for v in range(3000):s.release2("wren",f"{v}.0.0",package="p000")
    current=None;maximum=2999
for i in range(600):s.advisory2("wren",aid=f"A{i:03}",package="p000",fixed=f"{maximum}.0.0",severity=100)
for i in range(300):
    pkgs=current if current is not None else [dict(ecosystem="wren",package="p000",version=f"{i}.0.0")]
    s.scan(pkgs,dep=f"d{i:03}")
summary=s.get("/summary");assert summary["open_exposures"]==180000
barrier=threading.Barrier(50);start_index=len(s.events)
def read(_):
    barrier.wait(timeout=10);assert s.get("/summary")==summary
with cf.ThreadPoolExecutor(max_workers=50) as pool:list(pool.map(read,range(50)))
read_latencies=[e["seconds"] for e in s.events[start_index:]]
plan_latencies=[]
for day in range(180 if a.profile=="distributed" else 1):
    start=time.perf_counter();plan=s.post("/plans",dict(day=day,slots=1000),token="ops",expected=201)["plan"];plan_latencies.append(time.perf_counter()-start)
    seen=set();groups=set();closed=set()
    for u in plan["upgrades"]:
        eco,name,did,v=u["ecosystem"],u["package"],u["deployment_id"],u["version"]
        pair=did,eco,name;assert pair not in seen;seen.add(pair)
        installed=0 if current is not None else int(did[1:])
        assert compare(eco,v,f"{installed}.0.0")>0
        if current is not None:assert (eco,name) in packages[:30] and 0<int(v.split(".")[0])<30
        else:assert (eco,name)==("wren","p000") and 0<int(v.split(".")[0])<3000
        groups.add((did,eco,name,v) if eco=="plain" else (eco,name,v))
        if (eco,name)==("wren","p000"):closed.add(did)
    assert len(groups)<=1000
    if len(groups)<1000:assert len(closed)==300
final=s.get("/summary")
assert final["open_exposures"]==180000 and final["day"]==(179 if a.profile=="distributed" else 0)
start=time.perf_counter();doc=s.get("/_test/export",token=None);export_seconds=time.perf_counter()-start
(out/"large-export.json").write_text(json.dumps(doc,sort_keys=True))
start=time.perf_counter();s.call("POST","/_test/import",doc,expected=204);import_seconds=time.perf_counter()-start
assert s.get("/summary")==final
report=dict(profile=a.profile,requests=len(s.events),open_exposures=180000,summary_max_seconds=max(read_latencies),plan_max_seconds=max(plan_latencies),export_seconds=export_seconds,import_seconds=import_seconds,
            ordinary_over_budget=[dict(path=e["path"],seconds=e["seconds"]) for e in s.events if e["path"] not in ["/_test/import","/_test/reset"] and e["seconds"]>=1])
(out/"scale-report.json").write_text(json.dumps(report,indent=2));print(json.dumps(report),flush=True)
raise SystemExit(int(bool(report["ordinary_over_budget"]) or import_seconds>=10))
