"""Reconstruct the specified old fleet from accepted captured HTTP events only."""
import base64
import copy
import json
from version_oracle import contains

def expected(document,day_override=None):
    initial=document["payload"]["initial"]
    deps={d["deployment_id"]:{**copy.deepcopy(d),"packages":{},"last_scan_day":None} for d in initial["deployments"]}
    advisories={};active={};day=0
    def update(did,now):
        dep=deps[did]
        for aid,a in advisories.items():
            key=did,aid;text=dep["packages"].get(a["package"])
            affected=text is not None and contains("plain",text,a["ranges"])
            if affected and key not in active:
                severity=a["severity"];delta=7 if severity>=90 else 30 if severity>=70 else 90 if severity>=40 else 180
                active[key]=now,now+delta
            if not affected:active.pop(key,None)
    for r in document["payload"]["records"]:
        if r["status"] not in [200,201]:continue
        b=json.loads(base64.b64decode(r["raw"]));day=max(day,b["day"]);path=r["path"]
        if path=="/advisories":
            advisories[b["advisory_id"]]={**copy.deepcopy(b),"exploited_day":None}
            for did in deps:update(did,b["day"])
        elif path.endswith("/scans"):
            did=path.split("/")[2];deps[did]["packages"]={p["package"]:p["version"] for p in b["packages"]};deps[did]["last_scan_day"]=b["day"];update(did,b["day"])
        elif path.endswith("/changes"):
            did=path.split("/")[2]
            for key in ["criticality","windows"]:
                if key in b:deps[did][key]=b[key]
        elif path.endswith("/exploited"):advisories[path.split("/")[2]]["exploited_day"]=b["day"]
    if day_override is not None:day=day_override
    exposures=[];risk=overdue=exploited=0
    for (did,aid),(opened,fix_by) in sorted(active.items()):
        a=advisories[aid];late=day>fix_by;exploit=a["exploited_day"] is not None
        exposures.append(dict(deployment_id=did,advisory_id=aid,ecosystem="plain",package=a["package"],version=deps[did]["packages"][a["package"]],opened_day=opened,fix_by=fix_by,exploited=exploit,overdue=late))
        overdue+=late;exploited+=exploit;risk+=deps[did]["criticality"]*a["severity"]*(10 if exploit else 1)*(5 if late else 1)
    rendered={did:{**d,"packages":[dict(ecosystem="plain",package=p,version=v) for p,v in sorted(d["packages"].items())]} for did,d in deps.items()}
    return dict(summary=dict(day=day,open_exposures=len(active),overdue=overdue,exploited_open=exploited,risk=risk),deployments=rendered,exposures=exposures)

if __name__=="__main__":
    import argparse,pathlib
    p=argparse.ArgumentParser();p.add_argument("--legacy",required=True);p.add_argument("--checkpoint",required=True);a=p.parse_args()
    doc=json.loads(pathlib.Path(a.legacy).read_text());checkpoint=json.loads(pathlib.Path(a.checkpoint).read_text())
    e=expected(doc,checkpoint["body"]["day"]);reads=checkpoint["reads"]
    assert reads["/summary"]==e["summary"],(reads["/summary"],e["summary"])
    assert reads["/deployments/d1"]=={"deployment":e["deployments"]["d1"]}
    assert reads["/exposures"]==dict(exposures=e["exposures"][:100],has_more=len(e["exposures"])>100)
    print(json.dumps(dict(status="PASS",method="independent captured-event state fold vs actual HTTP checkpoint",expected=e)))
