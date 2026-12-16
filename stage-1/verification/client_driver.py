#!/usr/bin/env python3
"""Run independent HTTP client on the service's internal Docker network."""
import argparse
import json
import pathlib
import subprocess
import time

p=argparse.ArgumentParser()
p.add_argument("--out",required=True)
p.add_argument("--phase",choices=["default","scale","concentrated","distinct","mixed","adversarial","cache","inspect"],required=True)
args=p.parse_args()
root=pathlib.Path(args.out)
meta=json.loads((root/"provenance.json").read_text())
phase=root/(args.phase+"-"+str(time.time_ns()));phase.mkdir(exist_ok=False)
commands=[]
def run(argv,label):
    start=time.perf_counter()
    result=subprocess.run(argv,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
    (phase/(label+".log")).write_text(result.stdout)
    commands.append(dict(argv=argv,returncode=result.returncode,seconds=time.perf_counter()-start))
    (phase/"commands.json").write_text(json.dumps(commands,indent=2))
    print(label,result.returncode,result.stdout[-5000:] if label=="client" else result.stdout[-150:],flush=True)
    return result
container=meta["container"]
run(["docker","inspect",container],"container-inspect").check_returncode()
run(["docker","network","inspect",meta["network"]],"network-inspect").check_returncode()
run(["docker","exec",container,"python","-c","import urllib.request,socket; print(urllib.request.urlopen('http://127.0.0.1:18123/health').read()); s=socket.socket(); s.settimeout(1); r=s.connect_ex(('1.1.1.1',443)); print('outbound_connect_ex',r); assert r != 0"],"ready-outbound").check_returncode()
if args.phase!="inspect":
    client=["docker","run","--rm","--network",meta["network"],"--cpus","2","--memory","3g",
            "-v",str(pathlib.Path(__file__).parent.resolve())+":/verification:ro",
            "-v",str(phase.resolve())+":/out",meta["image_id"],"python","/verification/supplementary.py",
            "--url","http://"+meta["name"]+":18123","--out","/out"]
    if args.phase=="default":client += ["--strict-timing"]
    elif args.phase=="scale":client += ["--only","scale"]
    elif args.phase in ("concentrated","distinct"):
        client += ["--only","concentrated_scale"]
        if args.phase=="distinct":client += ["--distinct-currents"]
    elif args.phase=="mixed":client += ["--only","concentrated_scale,mixed_refusal_summary"]
    elif args.phase=="adversarial":client += ["--only","fragmented_scale,incomparable_scale"]
    elif args.phase=="cache":client += ["--only","cache_invalidation,range_oracle","--strict-timing"]
    result=run(client,"client")
    run(["docker","stats","--no-stream",container],"stats")
    run(["docker","logs",container],"service")
    raise SystemExit(result.returncode)
