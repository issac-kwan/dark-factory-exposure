#!/usr/bin/env python3
"""Local serialized exact-image Stage2 verification. Only owns recorded containers."""
import argparse
import io
import json
import pathlib
import subprocess
import tarfile
import tempfile
import time

p=argparse.ArgumentParser();p.add_argument("--phase",choices=["build","api","precedence","migration","browser","browser-errors","recovery","distributed","concentrated","stop"],required=True);p.add_argument("--out",required=True);p.add_argument("--revision",default="d3277cd032b7e60135499e2b8c2662e3081740cc");a=p.parse_args()
code=pathlib.Path(__file__).resolve().parent;repo=code.parents[2]
root=pathlib.Path(a.out);root.mkdir(parents=True,exist_ok=True);out=root/a.phase
assert not out.exists(),"Use new phase/output directory; prior outputs must be preserved"
out.mkdir();commands=[]
def run(argv,label,required=True):
    start=time.perf_counter();r=subprocess.run(argv,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
    (out/(label+".log")).write_text(r.stdout);commands.append(dict(argv=argv,returncode=r.returncode,seconds=time.perf_counter()-start))
    (out/"commands.json").write_text(json.dumps(commands,indent=2));print(label,r.returncode,r.stdout[-3500:] if label.startswith("client") else r.stdout[-300:],flush=True)
    if required:r.check_returncode()
    return r
def ready(container,label):
    return run(["docker","exec",container,"python","-c","import urllib.request,time; until=time.monotonic()+60\nwhile True:\n try:\n  assert urllib.request.urlopen('http://127.0.0.1:18123/health',timeout=1).status==200; break\n except Exception:\n  if time.monotonic()>until: raise\n  time.sleep(.05)"],label)
if a.phase=="build":
    actual=run(["git","-C",str(repo),"rev-parse","HEAD"],"head").stdout.strip();assert actual==a.revision
    tree=run(["git","-C",str(repo),"rev-parse","HEAD:stage-1"],"stage1-tree").stdout.strip();assert tree=="932512dce85c50be7020f46356601fa6049935f9"
    build=pathlib.Path(tempfile.mkdtemp(prefix="stage2-exact-review-"))
    data=subprocess.check_output(["git","-C",str(repo),"archive",a.revision,"stage-2"])
    tarfile.open(fileobj=io.BytesIO(data)).extractall(build,filter="data")
    tag="exposure-stage2-review:"+a.revision[:8];name="exposure-stage2-review-"+str(time.time_ns())
    run(["docker","version"],"docker-version")
    run(["docker","build","--progress=plain","-t",tag,str(build/"stage-2")],"image-build")
    image=json.loads(run(["docker","image","inspect",tag],"image-inspect").stdout)[0]["Id"]
    network=run(["docker","network","create","--internal","--label","exposure.review="+a.revision,name],"network-create").stdout.strip()
    start=time.perf_counter()
    container=run(["docker","run","-d","--name",name,"--label","exposure.review="+a.revision,"--cpus","2","--memory","3g","--network",network,"-e","PORT=18123","-p","127.0.0.1:18082:18123",image],"service-start").stdout.strip()
    meta=dict(revision=a.revision,image=image,tag=tag,container=container,name=name,network=network,build_context=str(build/"stage-2"),frozen_stage1_tree=tree)
    (root/"provenance.json").write_text(json.dumps(meta,indent=2))
    ready(container,"ready");meta["startup_seconds"]=time.perf_counter()-start
    run(["docker","inspect",container],"container-inspect");run(["docker","network","inspect",network],"network-inspect")
    run(["docker","exec",container,"python","-c","import socket; s=socket.socket(); s.settimeout(1); r=s.connect_ex(('1.1.1.1',443)); print(r); assert r != 0"],"outbound-blocked")
    (root/"provenance.json").write_text(json.dumps(meta,indent=2));print(json.dumps(meta));raise SystemExit(0)
meta=json.loads((root/"provenance.json").read_text());assert meta["revision"]==a.revision
def client(script,extra,label="client",image=None,name=None):
    return run(["docker","run","--rm","--network",meta["network"],"--cpus","2","--memory","3g","-v",str(code)+":/verification:ro","-v",str(out)+":/out",image or meta["image"],"python","/verification/"+script,"--url","http://"+(name or meta["name"])+":18123","--out","/out"]+extra,label,required=False)
exitcode=0
if a.phase=="api":
    exitcode=client("api_checks.py",["--strict-timing","--legacy","/verification/genuine-stage1-refusals.json"]).returncode
elif a.phase=="precedence":
    exitcode=client("api_checks.py",["--strict-timing","--only","permissions_precedence_retry"]).returncode
elif a.phase=="migration":
    extra=["--legacy","/verification/genuine-stage1-refusals.json"]
    first=client("migration_probe.py",extra+["--action","seed"],"client-seed");exitcode=first.returncode
    if not exitcode:
        run(["docker","kill","--signal=KILL",meta["container"]],"kill")
        start=time.perf_counter();run(["docker","start",meta["container"]],"restart");ready(meta["container"],"ready")
        (out/"recovery-seconds.json").write_text(json.dumps(dict(seconds=time.perf_counter()-start)))
        exitcode=client("migration_probe.py",extra+["--action","check"],"client-check").returncode
elif a.phase=="browser":
    browser_tag="exposure-review-browser:playwright-1.63.0"
    run(["docker","build","--progress=plain","-f",str(code/"Browser.Dockerfile"),"-t",browser_tag,str(code)],"browser-image-build")
    run(["docker","image","inspect",browser_tag],"browser-image-inspect")
    exitcode=client("browser_checks.py",[],image=browser_tag).returncode
elif a.phase=="browser-errors":
    exitcode=client("browser_error_capture.py",[],image="exposure-review-browser:playwright-1.63.0").returncode
elif a.phase=="recovery":
    exitcode=client("recovery_probe.py",["--action","seed"],"client-seed").returncode
    if not exitcode:
        times=[]
        for cycle in range(3):
            run(["docker","kill","--signal=KILL",meta["container"]],f"kill-{cycle}")
            start=time.perf_counter();run(["docker","start",meta["container"]],f"restart-{cycle}");ready(meta["container"],f"ready-{cycle}");times.append(time.perf_counter()-start)
            if client("recovery_probe.py",["--action","check"],f"client-check-{cycle}").returncode:exitcode=1
        fresh_name=meta["name"]+"-import"
        fresh=run(["docker","run","-d","--name",fresh_name,"--network",meta["network"],"--cpus","2","--memory","3g","-e","PORT=18123",meta["image"]],"fresh-start").stdout.strip()
        ready(fresh,"fresh-ready")
        exitcode=max(exitcode,client("recovery_probe.py",["--action","import-check"],"client-fresh-import",name=fresh_name).returncode)
        run(["docker","stop",fresh],"fresh-stop");(out/"recovery-seconds.json").write_text(json.dumps(times))
elif a.phase in ("distributed","concentrated"):
    exitcode=client("scale_checks.py",["--profile",a.phase]).returncode
elif a.phase=="stop":
    run(["docker","logs",meta["container"]],"service-final")
    run(["docker","stop",meta["container"]],"stop");run(["docker","inspect",meta["container"]],"final-inspect")
if a.phase!="stop":
    run(["docker","stats","--no-stream",meta["container"]],"stats",required=False)
    run(["docker","logs",meta["container"]],"service-log",required=False)
(out/"phase-result.json").write_text(json.dumps(dict(phase=a.phase,returncode=exitcode),indent=2));raise SystemExit(exitcode)
