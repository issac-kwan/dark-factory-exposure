#!/usr/bin/env python3
"""Build/start exact archived source and retain local container provenance/logs."""
import argparse
import json
import pathlib
import subprocess
import time
import urllib.error
import urllib.request

p=argparse.ArgumentParser()
p.add_argument("--context",required=True)
p.add_argument("--out",required=True)
p.add_argument("--revision",required=True)
p.add_argument("--port",type=int,default=18081)
p.add_argument("--tag",default="exposure-review:9407da8")
args=p.parse_args()
out=pathlib.Path(args.out);out.mkdir(parents=True,exist_ok=True)
name="exposure-review-"+args.revision[:7]+"-"+str(time.time_ns())
commands=[]
def run(argv, label):
    start=time.perf_counter()
    result=subprocess.run(argv,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
    elapsed=time.perf_counter()-start
    (out/(label+".log")).write_text(result.stdout)
    commands.append(dict(argv=argv,returncode=result.returncode,seconds=elapsed,log=label+".log"))
    (out/"commands.json").write_text(json.dumps(commands,indent=2))
    print(label,result.returncode,round(elapsed,4),result.stdout[-1500:],flush=True)
    result.check_returncode()
    return result.stdout
run(["docker","version"],"docker-version")
run(["docker","build","--progress=plain","-t",args.tag,args.context],"build")
image=json.loads(run(["docker","image","inspect",args.tag],"image-inspect"))[0]
network=run(["docker","network","create","--internal","--label","exposure.review="+args.revision,name],"network-create").strip()
start=time.perf_counter()
container=run(["docker","run","-d","--name",name,"--label","exposure.review="+args.revision,
               "--cpus","2","--memory","3g","--network",network,
               "-e","PORT=18123","-p",f"127.0.0.1:{args.port}:18123",args.tag],"run").strip()
meta=dict(revision=args.revision,tag=args.tag,image_id=image["Id"],container=container,name=name,
          network=network,url=f"http://127.0.0.1:{args.port}",build_context=args.context)
(out/"provenance.json").write_text(json.dumps(meta,indent=2))
run(["docker","exec",container,"python","-c","import urllib.request,time; deadline=time.monotonic()+60\nwhile True:\n try:\n  assert urllib.request.urlopen('http://127.0.0.1:18123/health',timeout=1).status==200; break\n except Exception:\n  if time.monotonic()>deadline: raise\n  time.sleep(.05)"],"ready")
meta["start_to_healthy_seconds"]=time.perf_counter()-start
run(["docker","inspect",container],"container-inspect")
run(["docker","network","inspect",network],"network-inspect")
run(["docker","exec",container,"python","-c","import socket; s=socket.socket(); s.settimeout(1); r=s.connect_ex(('1.1.1.1',443)); print('outbound_connect_ex',r); assert r != 0"],"outbound-check")
(out/"provenance.json").write_text(json.dumps(meta,indent=2))
print(json.dumps(meta),flush=True)
