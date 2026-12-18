"""Capture error states before recovery; supplements the existing passing browser run."""
import argparse
import json
import pathlib
from playwright.sync_api import sync_playwright, expect

p = argparse.ArgumentParser()
p.add_argument("--url", required=True)
p.add_argument("--out", required=True)
a = p.parse_args()
out = pathlib.Path(a.out)
with sync_playwright() as pw:
    browser = pw.chromium.launch(headless=True)
    page = browser.new_page(viewport={"width": 1440, "height": 1000})
    page.goto(a.url + "/dashboard")
    page.get_by_test_id("dashboard-token").fill("ops")
    page.get_by_test_id("dashboard-open").click()
    expect(page.get_by_test_id("summary-day")).to_be_visible()
    page.get_by_test_id("dashboard-token").fill("feed")
    page.get_by_test_id("dashboard-open").click()
    expect(page.get_by_test_id("dashboard-error")).to_be_visible()
    expect(page.get_by_test_id("summary-day")).to_be_hidden()
    expect(page.get_by_test_id("exposures")).to_be_hidden()
    page.screenshot(path=str(out / "auth-error-visible.png"), full_page=True)
    page.get_by_test_id("dashboard-token").fill("ops")
    page.get_by_test_id("dashboard-open").click()
    expect(page.get_by_test_id("summary-day")).to_be_visible()
    page.route("**/summary*", lambda route: route.abort("failed"))
    page.get_by_test_id("dashboard-refresh").click()
    expect(page.get_by_test_id("dashboard-error")).to_be_visible()
    expect(page.get_by_test_id("summary-day")).to_be_hidden()
    page.screenshot(path=str(out / "network-error-visible.png"), full_page=True)
    (out / "capture-result.json").write_text(json.dumps({"status": "PASS", "purpose": "error screenshots before recovery; original full browser assertions already passed"}, indent=2))
    browser.close()
