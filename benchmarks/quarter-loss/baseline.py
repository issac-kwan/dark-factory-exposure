import sys
sys.path.insert(0,sys.argv[1])
import domain, service

def starting(self,day,slots):
    ranked=[]
    for did,active in self.exposures.items():
        dep=self.deployments[did]
        if day%7 not in dep['windows']:continue
        for aid in active:
            advisory=self.advisories[aid];package=advisory['package']
            current=domain.version(dep['packages'][package])
            target=next((v for v in self.release_order.get(package,[]) if v>current and not domain.contains(advisory,v)),None)
            if target is not None:ranked.append((-self.weight(did,aid,day),did,aid,package,target))
    chosen=[];seen=set()
    for _,did,aid,package,target in sorted(ranked):
        if len(chosen)>=slots:break
        if (did,package) in seen:continue
        seen.add((did,package));chosen.append(dict(deployment_id=did,package=package,version='.'.join(map(str,target))))
    return chosen

domain.State.plan=starting
service.main()
