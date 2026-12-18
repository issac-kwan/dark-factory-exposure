#!/usr/bin/env python3
"""Independent Stage2 HTTP checks; no service imports or optional-policy assumptions."""
import argparse
import base64
import concurrent.futures as cf
import copy
import hashlib
import json
import pathlib
import random
import threading
import time
from http_client import Suite as Client,RESET
from version_oracle import compare,contains,parse,ORDERED,EQUAL,INVALID

ECOS=["plain","wren","heron","crane"]
class Suite(Client):
    def release2(self,eco,version,package="p",day=0,**kwargs):
        return self.post("/releases",dict(ecosystem=eco,package=package,version=version,day=day),expected=201,**kwargs)
    def advisory2(self,eco,aid="A",package="p",fixed=None,introduced=None,day=0,severity=90,ranges=None):
        body=dict(ecosystem=eco,advisory_id=aid,package=package,ranges=ranges if ranges is not None else [dict(introduced=introduced,fixed=fixed)],severity=severity,likelihood=0,day=day)
        return self.post("/advisories",body,expected=201)
    def all_exposures(self,eco=None):
        rows=[];cursor=None
        while True:
            query="?limit=500"+("&ecosystem="+eco if eco else "")+("&after="+cursor if cursor else "")
            page=self.get("/exposures"+query);rows.extend(page["exposures"])
            if not page["has_more"]:return rows
            last=page["exposures"][-1];cursor=last["deployment_id"]+"/"+last["advisory_id"]
    def version_orders(self):
        for eco,chain in ORDERED.items():
            for left,right in zip(chain,chain[1:]):
                self.reset();self.release2(eco,left);self.release2(eco,right)
                adv=self.advisory2(eco,fixed=right,introduced=left)["advisory"]
                assert adv["ranges"]==[dict(introduced=left,fixed=right)] and adv["ecosystem"]==eco
                self.scan([dict(ecosystem=eco,package="p",version=left)])
                e=self.all_exposures();assert len(e)==1 and e[0]["version"]==left and e[0]["ecosystem"]==eco
                before=self.get("/deployments/d1")
                u=self.post("/plans",dict(day=0,slots=1),token="ops",expected=201)["plan"]["upgrades"]
                assert u==[dict(deployment_id="d1",ecosystem=eco,package="p",version=right)],(eco,left,right,u)
                assert self.get("/deployments/d1")==before
                self.scan([dict(ecosystem=eco,package="p",version=right)])
                assert self.all_exposures()==[]
    def identity_and_text(self):
        for eco,pairs in EQUAL.items():
            for original,alternate in pairs:
                self.reset();release=self.release2(eco,original)["release"]
                assert release==dict(ecosystem=eco,package="p",version=original,day=0)
                self.post("/releases",dict(ecosystem=eco,package="p",version=alternate,day=0),expected=409,code="already_released")
                dep=self.scan([dict(ecosystem=eco,package="p",version=alternate)])["deployment"]
                assert dep["packages"]==[dict(ecosystem=eco,package="p",version=alternate)]
                self.advisory2(eco,ranges=[dict(introduced=None,fixed=None)])
                assert self.all_exposures()[0]["version"]==alternate
                yank=self.post("/yanks",dict(ecosystem=eco,package="p",version=alternate,day=0))
                assert yank=={"yank":dict(ecosystem=eco,package="p",version=original,day=0)}
                self.scan([dict(ecosystem=eco,package="p",version=alternate)])
                self.post("/yanks",dict(ecosystem=eco,package="p",version=original,day=0),expected=409,code="already_yanked")
    def validation(self):
        self.reset()
        for eco,versions in INVALID.items():
            for version in versions:
                self.post("/releases",dict(ecosystem=eco,package="p",version=version,day=0),expected=422,code="validation_failed")
        for eco in [None,"",True,1,"WREN","unknown"]:
            self.post("/releases",dict(ecosystem=eco,package="p",version="1.0.0",day=0),expected=422,code="validation_failed")
        valid64="1.0.0+"+"a"*58
        assert len(valid64)==64
        self.release2("wren",valid64)
        self.post("/releases",dict(ecosystem="wren",package="p",version=valid64+"a",day=0),expected=422,code="validation_failed")
        # Numeric build identifiers may have leading zeros and >9 digits; pre-release may not.
        self.release2("wren","1.0.1+0000000000000000000")
        self.release2("crane","000000001-000000000")
        for path,body,role in [("/yanks",dict(package="p",version="1.0.0",day=0,extra=True),"feed"),
                               ("/freezes",dict(deployment_id="d1",day=0,**{"from":0,"until":0,"extra":True}),"ops")]:
            self.post(path,body,token=role,expected=422,code="validation_failed")
        for value in ["", "Wren","unknown"]:self.get("/exposures?ecosystem="+value,expected=422,code="validation_failed")
        for body in [dict(deployment_id="d1",day=1,**{"from":0,"until":2}),dict(deployment_id="d1",day=0,**{"from":2,"until":1}),dict(deployment_id="d1",day=0,**{"from":False,"until":1})]:
            self.post("/freezes",body,token="ops",expected=422,code="validation_failed")
    def ecosystems(self):
        self.reset()
        for eco in ECOS:
            self.release2(eco,"1.0.0");self.advisory2(eco,aid=eco)
        dep=self.scan([dict(ecosystem=e,package="p",version="1.0.0") for e in reversed(ECOS)])["deployment"]
        assert [p["ecosystem"] for p in dep["packages"]]==sorted(ECOS)
        assert len(self.all_exposures())==4
        for eco in ECOS:
            rows=self.all_exposures(eco);assert len(rows)==1 and rows[0]["ecosystem"]==eco
        self.scan([dict(package="p",version="1.0.0")])
        assert self.get("/deployments/d1")["deployment"]["packages"]==[dict(ecosystem="plain",package="p",version="1.0.0")]
        self.scan([dict(package="p",version="1.0.0"),dict(ecosystem="plain",package="p",version="1.0.0")],expected=422,code="validation_failed")
    def sharing_freezes_yanks(self):
        for eco in ECOS:
            self.reset();self.release2(eco,"1.0.0");self.release2(eco,"2.0.0");self.advisory2(eco,fixed="2.0.0",severity=0)
            for did in ["d1","d2"]:self.scan([dict(ecosystem=eco,package="p",version="1.0.0")],dep=did)
            plan=self.post("/plans",dict(day=0,slots=2),token="ops",expected=201)["plan"]
            assert len(plan["upgrades"])==2,(eco,plan)
            # Free joins at a full budget are recorded as quality; do not require the optional policy.
            day=7;plan=self.post("/plans",dict(day=day,slots=1),token="ops",expected=201)["plan"]
            assert 1<=len(plan["upgrades"])<=(1 if eco=="plain" else 2)
            self.post("/freezes",dict(deployment_id="d1",day=7,**{"from":7,"until":14}),token="team1",expected=201)
            frozen=self.post("/plans",dict(day=14,slots=1000),token="ops",expected=201)["plan"]["upgrades"]
            assert [u["deployment_id"] for u in frozen]==["d2"],(eco,frozen)
            reopened=self.post("/plans",dict(day=21,slots=2),token="ops",expected=201)["plan"]["upgrades"]
            assert len(reopened)==2
            self.post("/yanks",dict(ecosystem=eco,package="p",version="2.0.0",day=21))
            assert self.post("/plans",dict(day=28,slots=1000),token="ops",expected=201)["plan"]["upgrades"]==[]
            self.scan([dict(ecosystem=eco,package="p",version="2.0.0")],day=28)
    def permissions_precedence_retry(self):
        self.reset();self.release2("heron","1");self.release2("heron","2")
        freeze=dict(deployment_id="d2",day=0,**{"from":0,"until":3})
        self.post("/freezes",freeze,token="team1",expected=404,code="not_found")
        self.post("/freezes",freeze,token="feed",expected=403,code="forbidden")
        self.call("POST","/yanks",{},"unknown",key=None,expected=401,code="unauthenticated")
        self.call("POST","/yanks",{},"ops",key=None,expected=403,code="forbidden")
        for path,body,token,status in [("/freezes",dict(deployment_id="d1",day=0,**{"from":0,"until":1}),"team1",201),
                                       ("/yanks",dict(ecosystem="heron",package="p",version="2.0",day=0),"feed",200)]:
            first=self.call("POST",path,body,token,key="repeat-"+token,expected=status)
            assert self.call("POST",path,body,token,key="repeat-"+token,expected=status)==first
            changed=dict(body,day=1)
            if path=="/freezes":changed["from"]=1
            self.call("POST",path,changed,token,key="repeat-"+token,expected=409,code="idempotency_key_reuse")
        self.release2("heron","3",day=5)
        self.post("/yanks",dict(ecosystem="heron",package="p",version="404",day=4),expected=409,code="stale_time")
        missing=dict(ecosystem="heron",package="p",version="404",day=5)
        refusal=self.call("POST","/yanks",missing,"feed",key="refused-yank",expected=409,code="unknown_release")
        self.release2("heron","404",day=5)
        assert self.call("POST","/yanks",missing,"feed",key="refused-yank",expected=409)==refusal
        self.post("/tokens",dict(role="feed",token="feed-new",day=5),token="ops")
        assert self.call("POST","/yanks",missing,"feed-new",key="refused-yank",expected=409)==refusal
        self.post("/tokens",dict(team_id="t1",token="team-new",day=5),token="ops")
        old_freeze=dict(deployment_id="d1",day=0,**{"from":0,"until":1})
        self.call("POST","/freezes",old_freeze,"team-new",key="repeat-team1",expected=201)
    def freeze_boundaries(self):
        self.reset();self.release2("wren","1.0.0");self.release2("wren","2.0.0");self.advisory2("wren",fixed="2.0.0")
        self.scan([dict(ecosystem="wren",package="p",version="1.0.0")])
        for start,end in [(2,4),(4,6)]:
            body=dict(deployment_id="d1",day=0,**{"from":start,"until":end})
            assert self.post("/freezes",body,token="team1",expected=201)=={"freeze":body}
        for day,count in [(1,1),(2,0),(4,0),(6,0),(7,1)]:
            upgrades=self.post("/plans",dict(day=day,slots=1000),token="ops",expected=201)["plan"]["upgrades"]
            assert len(upgrades)==count,(day,upgrades)
        self.post("/freezes",dict(deployment_id="d1",day=7,**{"from":8,"until":8}),token="ops",expected=201)
        for day,count in [(8,0),(9,1)]:assert len(self.post("/plans",dict(day=day,slots=1000),token="ops",expected=201)["plan"]["upgrades"])==count
    def transfer_corruption(self):
        self.reset();self.release2("heron","1");self.release2("heron","2")
        self.post("/freezes",dict(deployment_id="d1",day=0,**{"from":0,"until":2}),token="team1",expected=201,key="transfer-freeze")
        self.post("/yanks",dict(ecosystem="heron",package="p",version="2.0",day=0),key="transfer-yank")
        doc=self.get("/_test/export",token=None)
        for bad in [None,{},[],dict(doc,unexpected=True)]:
            self.call("POST","/_test/import",bad,raw=b"null" if bad is None else None,expected=422,code="validation_failed")
            assert self.get("/_test/export",token=None)==doc
        # Adapt only to the service's documented/exported journal envelope;
        # both digest corruption and re-signed response inconsistency are tested.
        if isinstance(doc,dict) and "payload" in doc and "sha256" in doc and "records" in doc["payload"]:
            for key in ["transfer-freeze","transfer-yank"]:
                bad=copy.deepcopy(doc)
                record=next(r for r in bad["payload"]["records"] if r["key"]==key)
                record["response"]["unexpected"]=True
                bad["sha256"]=hashlib.sha256(json.dumps(bad["payload"],sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False).encode("ascii")).hexdigest()
                self.call("POST","/_test/import",bad,expected=422,code="validation_failed")
                assert self.get("/_test/export",token=None)==doc
        else:raise AssertionError("Semantic corruption adapter must be reviewed for this export format")
        self.reset();self.call("POST","/_test/import",doc,expected=204)
        self.post("/yanks",dict(ecosystem="heron",package="p",version="2",day=0),expected=409,code="already_yanked")
    def cumulative(self):
        self.reset();self.release();self.release("2.0.0");self.advisory2("plain",fixed="2.0.0")
        self.scan([dict(package="p",version="1.0.0")],day=1)
        e=self.all_exposures()[0];assert (e["ecosystem"],e["opened_day"],e["fix_by"])==("plain",1,8)
        self.release("1.5.0",day=2);self.scan([dict(package="p",version="1.5.0")],day=2)
        assert (self.all_exposures()[0]["opened_day"],self.all_exposures()[0]["fix_by"])==(1,8)
        self.post("/advisories/A/exploited",dict(day=8));assert self.get("/summary")["risk"]==2700
        self.post("/deployments/d1/changes",dict(day=9,criticality=5),token="ops")
        assert self.get("/summary")==dict(day=9,open_exposures=1,overdue=1,exploited_open=1,risk=22500)
        self.scan([],day=9);self.scan([dict(package="p",version="1.0.0")],day=10)
        assert self.all_exposures()[0]["fix_by"]==17
        self.post("/releases",dict(package="p",version="2.0.0",day=999),expected=409,code="already_released")
        assert self.get("/summary")["day"]==10
        exported=self.get("/_test/export",token=None)
        self.call("POST","/_test/import",{},expected=422,code="validation_failed")
        assert self.get("/_test/export",token=None)==exported
    def migration(self):
        path=pathlib.Path(self.args.legacy)
        doc=json.loads(path.read_text())
        assert doc["payload"]["format"]=="exposure-stage-1-journal-v1"
        self.reset();self.call("POST","/_test/import",doc,expected=204)
        tokens={"role:feed":doc["payload"]["initial"]["feed_token"],"role:scanner":doc["payload"]["initial"]["scanner_token"],"role:ops":doc["payload"]["initial"]["ops_token"]}
        for team in doc["payload"]["initial"]["teams"]:tokens["team:"+team["team_id"]]=team["token"]
        for r in doc["payload"]["records"]:
            if r["path"]=="/tokens" and r["status"]==200:
                b=json.loads(base64.b64decode(r["raw"]));caller="role:"+b["role"] if "role" in b else "team:"+b["team_id"];tokens[caller]=b["token"]
        replayed=[]
        before=self.get("/summary")
        for r in doc["payload"]["records"]:
            raw=base64.b64decode(r["raw"])
            response=self.call("POST",r["path"],token=tokens[r["caller"]],key=r["key"],raw=raw,expected=r["status"])
            assert response==(r["status"],r["response"]),(r,response)
            replayed.append(dict(path=r["path"],key=r["key"],status=r["status"]))
        assert self.get("/summary")==before
        rows=self.all_exposures();assert all(e["ecosystem"]=="plain" for e in rows)
        exported=self.get("/_test/export",token=None);self.reset();self.call("POST","/_test/import",exported,expected=204)
        for r in doc["payload"]["records"]:
            assert self.call("POST",r["path"],token=tokens[r["caller"]],key=r["key"],raw=base64.b64decode(r["raw"]),expected=r["status"])==(r["status"],r["response"])
        (self.out/"migration-replays.json").write_text(json.dumps(dict(fixture_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),completed=replayed,summary=before),indent=2))
    def concurrency(self):
        self.reset();self.release2("heron","1");self.release2("heron","2")
        b=dict(ecosystem="heron",package="p",version="2.0",day=0)
        barrier=threading.Barrier(50)
        def yank(i):
            barrier.wait(timeout=10)
            return self.call("POST","/yanks",b,"feed",key="one-yank",expected=200)
        with cf.ThreadPoolExecutor(max_workers=50) as pool:results=list(pool.map(yank,range(50)))
        assert all(x==results[0] for x in results)
        barrier=threading.Barrier(50)
        def freeze(i):
            barrier.wait(timeout=10)
            return self.call("POST","/freezes",dict(deployment_id="d1",day=0,**{"from":0,"until":0}),"team1",key="one-freeze",expected=201)
        with cf.ThreadPoolExecutor(max_workers=50) as pool:results=list(pool.map(freeze,range(50)))
        assert all(x==results[0] for x in results)
    def planner_oracle(self):
        rng=random.Random(49917)
        for fixture in range(24):
            reset=copy.deepcopy(RESET)
            reset["deployments"]=[dict(deployment_id=f"d{i}",team_id="t1",criticality=rng.randrange(1,6),windows=list(range(7))) for i in range(4)]
            self.reset(reset);releases={};advisories=[];currents={};yanked=[]
            for eco in ECOS:
                chain=ORDERED[eco]
                # Adjacent semantic versions exercise each independent order without equivalent duplicates.
                versions=chain[:3]+chain[-2:]
                releases[eco,"p"]=versions
                for v in versions:self.release2(eco,v)
                for index in range(2):
                    cut=rng.randrange(1,len(versions))
                    ranges=[dict(introduced=None,fixed=versions[cut])]
                    if cut+1<len(versions):ranges.append(dict(introduced=versions[cut+1],fixed=None))
                    aid=eco+str(index);self.advisory2(eco,aid=aid,ranges=ranges,severity=rng.choice([0,40,90,100]))
                    advisories.append(dict(advisory_id=aid,ecosystem=eco,package="p",ranges=ranges))
                if rng.random()<.5:
                    v=rng.choice(versions[1:]);self.post("/yanks",dict(ecosystem=eco,package="p",version=v,day=0));yanked.append((eco,"p",v))
            frozen=set()
            for i in range(4):
                did=f"d{i}"
                packages=[dict(ecosystem=eco,package="p",version=rng.choice(releases[eco,"p"][:-1])) for eco in ECOS]
                currents[did]={(p["ecosystem"],p["package"]):p["version"] for p in packages}
                self.scan(packages,dep=did)
                if rng.random()<.25:
                    self.post("/freezes",dict(deployment_id=did,day=0,**{"from":0,"until":0}),token="team1",expected=201);frozen.add(did)
            exposures=self.all_exposures();slots=fixture%5
            before={did:self.get("/deployments/"+did) for did in currents}
            upgrades=self.post("/plans",dict(day=0,slots=slots),token="ops",expected=201)["plan"]["upgrades"]
            pairs=set();groups=[]
            for u in upgrades:
                eco,pkg,did=u["ecosystem"],u["package"],u["deployment_id"]
                pair=(did,eco,pkg)
                assert pair not in pairs and did not in frozen and (eco,pkg) in currents[did],u
                assert u["version"] in releases[eco,pkg] and compare(eco,u["version"],currents[did][eco,pkg])>0,u
                assert not any(e==eco and p==pkg and compare(eco,v,u["version"])==0 for e,p,v in yanked),u
                pairs.add(pair)
                if eco=="plain":groups.append((did,eco,pkg,u["version"]))
                elif not any(g[0]==eco and g[1]==pkg and compare(eco,g[2],u["version"])==0 for g in groups if len(g)==3):groups.append((eco,pkg,u["version"]))
            assert len(groups)<=slots,(fixture,slots,upgrades,groups)
            if len(groups)<slots:
                for e in exposures:
                    pair=e["deployment_id"],e["ecosystem"],e["package"]
                    if pair in pairs or e["deployment_id"] in frozen:continue
                    eco,pkg=e["ecosystem"],e["package"]
                    a=next(a for a in advisories if a["advisory_id"]==e["advisory_id"])
                    candidates=[v for v in releases[eco,pkg] if compare(eco,v,e["version"])>0 and not contains(eco,v,a["ranges"]) and not any(ye==eco and yp==pkg and compare(eco,v,yv)==0 for ye,yp,yv in yanked)]
                    assert not candidates,(fixture,slots,groups,e,candidates,upgrades)
            assert {did:self.get("/deployments/"+did) for did in currents}==before
    def run(self):
        cases=["version_orders","identity_and_text","validation","ecosystems","sharing_freezes_yanks","permissions_precedence_retry","freeze_boundaries","transfer_corruption","cumulative","migration","concurrency","planner_oracle"]
        if self.args.only:cases=self.args.only.split(",")
        for name in cases:
            start=time.perf_counter()
            try:getattr(self,name)();result=dict(case=name,status="PASS")
            except Exception as err:result=dict(case=name,status="FAIL",error=repr(err))
            result["seconds"]=time.perf_counter()-start;self.results.append(result);print(json.dumps(result),flush=True)
            (self.out/"results.json").write_text(json.dumps(self.results,indent=2))
        report=dict(results=self.results,requests=len(self.events),ordinary_over_budget=sum(e["seconds"]>=1 for e in self.events if e["path"] not in ["/_test/reset","/_test/import"]),source_sha256=hashlib.sha256(pathlib.Path(__file__).read_bytes()).hexdigest())
        (self.out/"report.json").write_text(json.dumps(report,indent=2))
        return int(any(r["status"]=="FAIL" for r in self.results))

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--url",required=True);p.add_argument("--out",required=True);p.add_argument("--legacy",default=str(pathlib.Path(__file__).with_name("genuine-stage1-export.json")));p.add_argument("--strict-timing",action="store_true");p.add_argument("--only")
    raise SystemExit(Suite(p.parse_args()).run())
