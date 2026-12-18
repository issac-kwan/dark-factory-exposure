"""Focused D4 browser check: assert rendered innerText, not DOM textContent."""
import argparse
import json
import pathlib
import re
import urllib.parse
from api_checks import Suite


def main(a):
    from playwright.sync_api import sync_playwright, expect
    a.strict_timing = True
    api = Suite(a)
    out = pathlib.Path(a.out)
    api.reset()
    api.release2("wren", "1.0.0")
    api.release2("wren", "2.0.0")
    for aid, severity in [("A-open", 40), ("B-overdue", 90), ("C-exploited", 90)]:
        api.advisory2("wren", aid=aid, fixed="2.0.0", severity=severity)
    api.scan([dict(ecosystem="wren", package="p", version="1.0.0")])
    api.post("/advisories/C-exploited/exploited", dict(day=0))
    api.release2("plain", "1.0.0", package="clock", day=8)
    results, requests, errors = [], [], []
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        page = browser.new_page(viewport=dict(width=1440, height=1100))
        page.on("request", lambda r: requests.append(r.url))
        page.on("pageerror", lambda e: errors.append(str(e)))
        def no_fleet():
            for item in page.locator('[data-testid^="summary-"], [data-testid^="exposure-"]').all():
                assert not item.is_visible(), item.get_attribute("data-testid")
        def opened():
            page.get_by_test_id("dashboard-token").fill("ops")
            page.get_by_test_id("dashboard-open").click()
            expect(page.get_by_test_id("summary-day")).to_be_visible()
            expect(page.get_by_test_id("dashboard-error")).to_be_hidden()
        def visible_values(label):
            summary = api.get("/summary")
            for field, value in summary.items():
                actual = page.get_by_test_id("summary-" + field.replace("_", "-")).inner_text().strip()
                assert actual == str(value) and re.fullmatch(r"[0-9]+", actual), (field, actual, value)
            rows = api.get("/exposures?limit=50&ecosystem=wren")["exposures"]
            assert page.get_by_test_id("exposures").locator(":scope > *").count() == len(rows)
            measured = []
            for row in rows:
                prefix = "exposure-" + row["deployment_id"] + "/" + row["advisory_id"]
                expected = "exploited" if row["exploited"] else "overdue" if row["overdue"] else "open"
                for suffix, value in [("package", row["ecosystem"] + " " + row["package"]), ("version", row["version"]), ("due", str(row["fix_by"])), ("state", expected)]:
                    item = page.get_by_test_id(prefix + "-" + suffix)
                    expect(item).to_be_visible()
                    actual = item.inner_text().strip()
                    assert actual == value, (prefix, suffix, actual, value)
                state = page.get_by_test_id(prefix + "-state")
                measured.append(dict(id=prefix, inner_text=state.inner_text().strip(), text_content=state.text_content(), text_transform=state.evaluate("e => getComputedStyle(e).textTransform"), overdue=row["overdue"], exploited=row["exploited"]))
            if rows:
                assert {r["inner_text"] for r in measured} == {"open", "overdue", "exploited"}
                assert any(r["inner_text"] == "exploited" and r["overdue"] for r in measured)
            results.append(dict(case=label, status="PASS", summary=summary, rendered_states=measured))
        try:
            assert page.goto(a.url + "/dashboard").status == 200
            no_fleet()
            opened()
            # Synchronize after fetch using DOM structure only, then assert visible rendered values.
            expect(page.get_by_test_id("exposures").locator(":scope > *")).to_have_count(3)
            visible_values("desktop-rendered-states")
            page.screenshot(path=str(out / "rendered-states-desktop.png"), full_page=True)
            page.set_viewport_size(dict(width=390, height=844))
            visible_values("mobile-rendered-states")
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth+1")
            page.screenshot(path=str(out / "rendered-states-mobile.png"), full_page=True)
            page.set_viewport_size(dict(width=1440, height=1100))
            page.get_by_test_id("exposures-ecosystem").select_option("wren")
            api.release2("plain", "2.0.0", package="clock", day=9)
            page.get_by_test_id("dashboard-refresh").click()
            # innerText wait avoids returning on old day while testing exact rendered decimal.
            page.wait_for_function("() => document.querySelector('[data-testid=\"summary-day\"]').innerText.trim()==='9'")
            assert page.get_by_test_id("dashboard-token").input_value() == "ops"
            assert page.get_by_test_id("exposures-ecosystem").input_value() == "wren"
            visible_values("refresh-retains-filter-token")
            for token in ["feed", "unknown", ""]:
                page.get_by_test_id("dashboard-token").fill(token)
                page.get_by_test_id("dashboard-open").click()
                expect(page.get_by_test_id("dashboard-error")).to_be_visible()
                no_fleet()
            page.screenshot(path=str(out / "rendered-auth-error.png"), full_page=True)
            results.append(dict(case="auth-clears-fleet", status="PASS"))
            api.reset()
            opened()
            expect(page.get_by_test_id("exposures").locator(":scope > *")).to_have_count(0)
            visible_values("empty-exact-decimals")
            page.screenshot(path=str(out / "rendered-empty.png"), full_page=True)
            origin = urllib.parse.urlsplit(a.url)
            external = [u for u in requests if urllib.parse.urlsplit(u).netloc != origin.netloc]
            assert not external and not errors, (external, errors)
            results.append(dict(case="same-origin-no-page-errors", status="PASS"))
        except Exception as e:
            results.append(dict(case="rendered-check", status="FAIL", error=repr(e)))
            page.screenshot(path=str(out / "failure.png"), full_page=True)
        finally:
            (out / "rendered-results.json").write_text(json.dumps(results, indent=2))
            (out / "browser-requests.json").write_text(json.dumps(requests, indent=2))
            browser.close()
    print(json.dumps(results))
    return int(any(r["status"] == "FAIL" for r in results))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--url", required=True)
    p.add_argument("--out", required=True)
    raise SystemExit(main(p.parse_args()))
