#!/usr/bin/env python3
"""Stop only the exact reviewer-created service container; retain disk and logs."""
import argparse
import json
import pathlib
import subprocess

p=argparse.ArgumentParser();p.add_argument("--out",required=True);a=p.parse_args()
out=pathlib.Path(a.out);meta=json.loads((out/"provenance.json").read_text())
commands=[]
for label,argv in [("final-stats",["docker","stats","--no-stream",meta["container"]]),
                   ("final-service",["docker","logs",meta["container"]]),
                   ("final-stop",["docker","stop",meta["container"]]),
                   ("final-inspect",["docker","inspect",meta["container"]])]:
    result=subprocess.run(argv,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
    (out/(label+".log")).write_text(result.stdout)
    commands.append(dict(argv=argv,returncode=result.returncode))
    (out/"stop-commands.json").write_text(json.dumps(commands,indent=2))
    print(label,result.returncode,result.stdout[-500:],flush=True);result.check_returncode()
