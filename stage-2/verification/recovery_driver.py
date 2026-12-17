#!/usr/bin/env python3
"""Own-container SIGKILL/restart and fresh-container import verification."""
import argparse
import json
import pathlib
import subprocess
import time

p=argparse.ArgumentParser();p.add_argument("--out",required=True);p.add_argument("--large",action="store_true");a=p.parse_args()
root=pathlib.Path(a.out);meta=json.loads((root/"provenance.json").read_text())
out=root/("large-recovery" if a.large else "recovery");out.mkdir(exist_ok=True)
commands=[]
def run(argv,label):
    start=time.perf_counter();r=subprocess.run(argv,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
    commands.append(dict(argv=argv,returncode=r.returncode,seconds=time.perf_counter()-start))
    (out/(label+".log")).write_text(r.stdout);(out/"commands.json").write_text(json.dumps(commands,indent=2))
    print(label,r.returncode,r.stdout[-2000:],flush=True);r.check_returncode();return r.stdout
def probe(action,name,label):
    return run(["docker","run","--rm","--network",meta["network"],"--cpus","2","--memory","3g",
                "-v",str(pathlib.Path(__file__).parent.resolve())+":/verification:ro","-v",str(out.resolve())+":/out",
                meta["image_id"],"python","/verification/recovery_probe.py","--url","http://"+name+":18123","--out","/out","--action",action],label)
probe("large-seed" if a.large else "seed",meta["name"],"seed")
timings=[]
for cycle in range(1 if a.large else 3):
    run(["docker","kill","--signal=KILL",meta["container"]],f"kill-{cycle}")
    start=time.perf_counter()
    run(["docker","start",meta["container"]],f"start-{cycle}")
    run(["docker","exec",meta["container"],"python","-c","import urllib.request,time; deadline=time.monotonic()+60\nwhile True:\n try:\n  assert urllib.request.urlopen('http://127.0.0.1:18123/health',timeout=1).status==200; break\n except Exception:\n  if time.monotonic()>deadline: raise\n  time.sleep(.05)"],f"ready-{cycle}")
    timings.append(time.perf_counter()-start)
    probe("large-check" if a.large else "check",meta["name"],f"check-{cycle}")
if a.large:
    report=dict(status="PASS",abrupt_cycles=1,recovery_to_health_seconds=timings)
    (out/"report.json").write_text(json.dumps(report,indent=2));print(json.dumps(report));raise SystemExit(0)
fresh_name=meta["name"]+"-import"
fresh=run(["docker","run","-d","--name",fresh_name,"--network",meta["network"],"--cpus","2","--memory","3g","-e","PORT=18123",meta["image_id"]],"fresh-run").strip()
probe("import-check",fresh_name,"fresh-import")
run(["docker","stop",fresh],"fresh-stop")
run(["docker","logs",meta["container"]],"service")
report=dict(status="PASS",abrupt_cycles=3,recovery_to_health_seconds=timings,fresh_container=fresh)
(out/"report.json").write_text(json.dumps(report,indent=2));print(json.dumps(report))
