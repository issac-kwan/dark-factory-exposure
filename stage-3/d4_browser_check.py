"""Focused real-browser regression for CSS-rendered state literals (D4)."""
import json
import os
from pathlib import Path

from playwright.sync_api import expect, sync_playwright
from test_http import HTTPTests
from test_service import RESET


def main():
    os.environ.setdefault("PLAYWRIGHT_BROWSERS_PATH", "/Users/kwanchingnam/Documents/ChatGPT/Dark Factory Hackathon/.cache/ms-playwright")
    output = Path("dev-evidence")
    fixture = HTTPTests()
    fixture.setUp()
    try:
        assert fixture.call("POST", "/_test/reset", RESET)[0] == 204
        assert fixture.call("POST", "/releases", {"package": "lib", "version": "1.0.0", "day": 0}, "feed", "release")[0] == 201
        huge = 10 ** 24
        for aid, severity in (("A-open", 0), ("B-overdue", 90), ("C-exploited", 90)):
            assert fixture.call("POST", "/advisories", {"advisory_id": aid, "package": "lib",
                "ranges": [{"introduced": None, "fixed": None}], "severity": severity,
                "likelihood": 0, "day": huge}, "feed", aid)[0] == 201
        assert fixture.call("POST", "/deployments/d1/scans", {"day": huge, "packages": [
            {"package": "lib", "version": "1.0.0"}]}, "scanner", "scan")[0] == 200
        assert fixture.call("POST", "/advisories/C-exploited/exploited", {"day": huge + 8}, "feed", "exploit")[0] == 200
        expected = fixture.call("GET", "/exposures?limit=50")[1]["exposures"]
        assert expected[-1]["exploited"] and expected[-1]["overdue"]
        base = "http://127.0.0.1:%d" % fixture.port
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(headless=True)
            page = browser.new_page(viewport={"width": 1440, "height": 1100})
            requests, errors = [], []
            page.on("request", lambda request: requests.append(request.url))
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.goto(base + "/dashboard")
            assert not page.get_by_test_id("summary-day").is_visible()
            page.get_by_test_id("dashboard-token").fill("ops")
            page.get_by_test_id("dashboard-open").click()
            page.get_by_test_id("summary-day").wait_for(state="visible")
            observations = []
            for source in expected:
                name = "exposure-d1/" + source["advisory_id"]
                badge = page.get_by_test_id(name + "-state")
                state = "exploited" if source["exploited"] else "overdue" if source["overdue"] else "open"
                observed = {"id": source["advisory_id"], "expected": state,
                    "inner_text": badge.inner_text().strip(),
                    "text_content": badge.text_content(),
                    "text_transform": badge.evaluate("node => getComputedStyle(node).textTransform")}
                observations.append(observed)
                assert observed["inner_text"] == state, observed
                assert observed["text_transform"] == "none", observed
                assert page.get_by_test_id(name + "-package").inner_text().strip() == "plain lib"
                assert page.get_by_test_id(name + "-version").inner_text().strip() == "1.0.0"
                assert page.get_by_test_id(name + "-due").inner_text().strip() == str(source["fix_by"])
            summary = fixture.call("GET", "/summary")[1]
            for field, value in summary.items():
                assert page.get_by_test_id("summary-" + field.replace("_", "-")).inner_text().strip() == str(value)
            page.screenshot(path=str(output / "d4-rendered-states.png"), full_page=True)
            page.get_by_test_id("exposures-ecosystem").select_option("plain")
            expect(page.get_by_test_id("dashboard-refresh")).to_be_enabled()
            assert fixture.call("POST", "/releases", {"package": "later", "version": "1.0.0", "day": huge + 9}, "feed", "later")[0] == 201
            page.get_by_test_id("dashboard-refresh").click()
            expect(page.get_by_test_id("summary-day")).to_have_text(str(huge + 9))
            assert page.get_by_test_id("dashboard-token").input_value() == "ops"
            assert page.get_by_test_id("exposures-ecosystem").input_value() == "plain"
            assert page.locator('[data-testid$="-state"]').all_inner_texts() == ["open", "overdue", "exploited"]
            page.get_by_test_id("dashboard-token").fill("feed")
            page.get_by_test_id("dashboard-open").click()
            page.get_by_test_id("dashboard-error").wait_for(state="visible")
            assert not page.get_by_test_id("summary-day").is_visible()
            assert page.get_by_test_id("exposures").locator(":scope > *").count() == 0
            assert fixture.call("POST", "/_test/reset", RESET)[0] == 204
            page.get_by_test_id("dashboard-token").fill("ops")
            page.get_by_test_id("dashboard-open").click()
            page.locator("#empty").wait_for(state="visible")
            assert page.get_by_test_id("summary-open-exposures").inner_text().strip() == "0"
            assert not errors, errors
            assert all(url.startswith(base + "/") for url in requests), requests
            browser.close()
        report = {"status": "PASS", "rendered_states": observations,
            "checks": ["initial hidden", "API-to-visible state/package/version/due/summary",
                       "exploited overrides overdue", "exact25-digit integers", "refresh retains token/filter",
                       "nonops hides fleet", "empty fleet", "same-origin only"],
            "browser_requests": len(requests), "page_errors": errors}
        (output / "d4-browser-development.json").write_text(json.dumps(report, indent=2) + "\n")
        print(json.dumps(report, indent=2))
    finally:
        fixture.tearDown()


if __name__ == "__main__":
    main()
