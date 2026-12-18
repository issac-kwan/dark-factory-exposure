#!/usr/bin/env python3
"""Real Chromium DOM/API and screenshot checks; run against disposable Stage2."""
import argparse
import copy
import json
import pathlib
import re
import time
import urllib.parse
from api_checks import Suite,ECOS
from http_client import RESET

def main(args):
    from playwright.sync_api import sync_playwright,expect
    args.strict_timing=False
    api=Suite(args);out=pathlib.Path(args.out);results=[];requests=[];console=[]
    reset=copy.deepcopy(RESET)
    reset["deployments"]=[dict(deployment_id=f"d{i:02}",team_id="t1",criticality=3,windows=list(range(7))) for i in range(20)]
    api.reset(reset)
    for eco in ECOS:
        api.release2(eco,"1.0.0");api.release2(eco,"2.0.0")
        api.advisory2(eco,aid="A-"+eco,fixed="2.0.0",severity=90 if eco in ("plain","wren") else 40)
    for i in range(20):api.scan([dict(ecosystem=e,package="p",version="1.0.0") for e in ECOS],dep=f"d{i:02}")
    api.post("/advisories/A-wren/exploited",dict(day=0))
    api.release2("plain","3.0.0",package="clock",day=8)
    def snapshot(label,page):page.screenshot(path=str(out/(label+".png")),full_page=True)
    with sync_playwright() as pw:
        browser=pw.chromium.launch(headless=True)
        context=browser.new_context(viewport=dict(width=1440,height=1000),device_scale_factor=1)
        page=context.new_page();page.on("request",lambda r:requests.append(dict(url=r.url,method=r.method)))
        page.on("pageerror",lambda e:console.append(str(e)))
        def check(label,fn):
            start=time.perf_counter()
            try:fn();result=dict(case=label,status="PASS")
            except Exception as err:result=dict(case=label,status="FAIL",error=repr(err))
            result["seconds"]=time.perf_counter()-start;results.append(result)
            try:snapshot(label,page)
            except Exception as err:result["screenshot_error"]=repr(err)
            (out/"browser-results.json").write_text(json.dumps(results,indent=2));print(json.dumps(result),flush=True)
        def no_fleet():
            visible=page.locator('[data-testid^="summary-"], [data-testid^="exposure-"]').evaluate_all("els => els.filter(e => !!(e.offsetWidth || e.offsetHeight || e.getClientRects().length)).map(e=>e.dataset.testid)")
            assert visible==[],visible
        def initial():
            response=page.goto(args.url+"/dashboard",wait_until="domcontentloaded")
            assert response.status==200
            expect(page.get_by_test_id("dashboard-token")).to_be_visible()
            expect(page.get_by_test_id("dashboard-open")).to_be_visible();no_fleet()
        def open_valid():
            page.get_by_test_id("dashboard-token").fill("ops")
            page.get_by_test_id("dashboard-open").click()
            expect(page.get_by_test_id("summary-day")).to_be_visible()
            expect(page.get_by_test_id("summary-day")).to_have_text(str(api.get("/summary")["day"]))
            expect(page.get_by_test_id("dashboard-error")).to_be_hidden()
        def compare_summary():
            summary=api.get("/summary")
            for field in ["day","open_exposures","overdue","exploited_open","risk"]:
                testid="summary-"+field.replace("_","-")
                expect(page.get_by_test_id(testid)).to_have_text(str(summary[field]))
        def compare_rows(eco=""):
            suffix="?limit=50"+("&ecosystem="+eco if eco else "")
            expected=api.get("/exposures"+suffix)["exposures"]
            container=page.get_by_test_id("exposures")
            ids=["exposure-"+e["deployment_id"]+"/"+e["advisory_id"] for e in expected]
            expect(container.locator(":scope > *")).to_have_count(len(expected))
            page.wait_for_function("expected => { const c=document.querySelector('[data-testid=\"exposures\"]'); return c && JSON.stringify([...c.children].map(e=>e.dataset.testid))===JSON.stringify(expected); }",arg=ids)
            actual=container.locator(":scope > *").evaluate_all("els => els.map(e=>e.dataset.testid)")
            assert actual==ids,(actual,ids)
            for prefix,e in zip(ids,expected):
                for suffix,value in [("package",e["ecosystem"]+" "+e["package"]),("version",e["version"]),("due",str(e["fix_by"])),("state","exploited" if e["exploited"] else "overdue" if e["overdue"] else "open")]:
                    expect(page.get_by_test_id(prefix+"-"+suffix)).to_have_text(value)
        def fleet():open_valid();compare_summary();compare_rows()
        def filtering():
            select=page.get_by_test_id("exposures-ecosystem")
            values=select.locator("option").evaluate_all("els=>els.map(e=>e.value)")
            assert len(values)==5 and set(values)==set([""]+ECOS),values
            for eco in ["heron","crane","wren","plain",""]:
                select.select_option(eco);compare_rows(eco)
        def refresh():
            page.get_by_test_id("exposures-ecosystem").select_option("heron");compare_rows("heron")
            api.release2("plain","4.0.0",package="clock",day=9)
            page.get_by_test_id("dashboard-refresh").click()
            expect(page.get_by_test_id("summary-day")).to_have_text("9")
            assert page.get_by_test_id("dashboard-token").input_value()=="ops"
            assert page.get_by_test_id("exposures-ecosystem").input_value()=="heron"
            compare_summary();compare_rows("heron")
        def mobile():
            page.set_viewport_size(dict(width=390,height=844))
            assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth+1"),"horizontal page overflow"
            compare_rows(page.get_by_test_id("exposures-ecosystem").input_value())
        def large_decimal():
            page.set_viewport_size(dict(width=1440,height=1000))
            day=10**30+1234
            api.post("/deployments/d00/changes",dict(day=day,criticality=3),token="ops")
            page.get_by_test_id("dashboard-refresh").click()
            expect(page.get_by_test_id("summary-day")).to_have_text(str(day));compare_summary()
        def auth_failures():
            for token in ["feed","scanner","team1","unknown",""]:
                page.get_by_test_id("dashboard-token").fill(token);page.get_by_test_id("dashboard-open").click()
                expect(page.get_by_test_id("dashboard-error")).to_be_visible()
                assert page.get_by_test_id("dashboard-error").inner_text().strip();no_fleet()
                page.wait_for_timeout(100)
            open_valid()
        def empty():
            api.reset();open_valid();compare_summary();compare_rows()
            assert api.get("/summary")["open_exposures"]==0
        def network_failure():
            page.route("**/summary*",lambda route:route.abort("failed"))
            page.get_by_test_id("dashboard-refresh").click()
            page.wait_for_timeout(350)
            text=page.locator("body").inner_text()
            assert re.search(r"error|failed|unable|offline|connection|unavailable|try again|could not",text,re.I),text
            expect(page.get_by_test_id("dashboard-refresh")).to_be_enabled()
            page.unroute("**/summary*");page.get_by_test_id("dashboard-open").click()
            expect(page.get_by_test_id("summary-day")).to_be_visible()
        def accessibility():
            controls=page.locator("input,button,select")
            assert controls.count()>=4
            for el in controls.all():
                if not el.is_visible():continue
                name=el.get_attribute("aria-label") or el.inner_text().strip() or el.evaluate("e => e.labels && [...e.labels].map(x=>x.textContent.trim()).join(' ')")
                assert name,(el.evaluate("e=>e.outerHTML"))
            page.keyboard.press("Tab")
            assert page.evaluate("document.activeElement !== document.body")
        for label,fn in [("initial",initial),("desktop-fleet",fleet),("filters",filtering),("refresh",refresh),("mobile",mobile),("exact-large-decimal",large_decimal),("auth-failures",auth_failures),("empty",empty),("network-error",network_failure),("keyboard-labels",accessibility)]:check(label,fn)
        origin=urllib.parse.urlsplit(args.url)
        external=[r for r in requests if urllib.parse.urlsplit(r["url"]).scheme in ["http","https"] and (urllib.parse.urlsplit(r["url"]).scheme,urllib.parse.urlsplit(r["url"]).netloc)!=(origin.scheme,origin.netloc)]
        results.append(dict(case="same-origin-assets",status="FAIL" if external else "PASS",external=external))
        results.append(dict(case="browser-console",status="FAIL" if console else "PASS",errors=console))
        (out/"browser-requests.json").write_text(json.dumps(requests,indent=2));(out/"browser-results.json").write_text(json.dumps(results,indent=2))
        context.close();browser.close()
    return int(any(r["status"]=="FAIL" for r in results))

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--url",required=True);p.add_argument("--out",required=True);a=p.parse_args()
    raise SystemExit(main(a))
