import sys,os,json,time,subprocess,tempfile,socket,urllib.request
from pathlib import Path
root=Path(os.environ['EXPOSURE_WORKSPACE']).resolve()
(root/'.cache/quarter-benchmark').mkdir(parents=True,exist_ok=True)
sys.path.insert(0,str(root/'starfield-buildathon-2026/challenges/exposure/test'))
import world_1,held
source=root/'band-work/result/stage-1'
rows=[]
for seed in [1701,2903,4517]:
    quarter=world_1.make_quarter(seed)
    row={'seed':seed,'days':90,'runs':{}}
    for policy in ['starting','current']:
        with tempfile.TemporaryDirectory() as data:
            with socket.socket() as sock:sock.bind(('127.0.0.1',0));port=sock.getsockname()[1]
            command=[sys.executable,str(source/'service.py')] if policy=='current' else [sys.executable,str(Path(__file__).with_name('baseline.py')),str(source)]
            with open(root/f'.cache/quarter-benchmark/{seed}-{policy}.log','w') as log:
                proc=subprocess.Popen(command,env={**os.environ,'PORT':str(port),'DATA_DIR':data},stdout=log,stderr=log)
                client=None
                try:
                    for _ in range(100):
                        try:
                            urllib.request.urlopen(f'http://127.0.0.1:{port}/health',timeout=.5);break
                        except OSError:time.sleep(.05)
                    client=world_1.Http(f'http://127.0.0.1:{port}')
                    world=world_1.World(quarter,client,1);world.play();world_1.audit(world)
                    result={'loss':world.result.loss,'days':world.result.days,'calls':client.calls,'slowest_seconds':client.slowest,'audit':'PASS'}
                except Exception as exc:result={'audit':'FAIL','error':str(exc)}
                finally:
                    if client:client.close()
                    proc.terminate();proc.wait(timeout=5)
            row['runs'][policy]=result
            print(seed,policy,result,flush=True)
    if all(x.get('audit')=='PASS' for x in row['runs'].values()):
        a=row['runs']['starting']['loss'];b=row['runs']['current']['loss']
        row['loss_reduction_percent']=100*(a-b)/a
        row['sample_score']=held.quarter_score(b,a)
    rows.append(row)
    (root/'.cache/quarter-benchmark/results.json').write_text(json.dumps(rows,indent=2))
