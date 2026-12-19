"""Focused local browser development check; owns and stops only its test process."""
import json
import os
from pathlib import Path

from playwright.sync_api import sync_playwright
from test_http import HTTPTests
from test_service import RESET


def main():
    os.environ.setdefault("PLAYWRIGHT_BROWSERS_PATH", "/Users/kwanchingnam/Documents/ChatGPT/Dark Factory Hackathon/.cache/ms-playwright")
    output = Path("dev-evidence")
    output.mkdir(exist_ok=True)
    fixture = HTTPTests()
    fixture.setUp()
    try:
        fixture.call("POST", "/_test/reset", RESET)
        huge = 10 ** 24
        ecosystems = ("plain", "wren", "heron", "crane")
        for eco in ecosystems:
            assert fixture.call("POST", "/releases", {"ecosystem": eco, "package": "lib", "version": "1.0.0", "day": 0}, "feed", eco)[0] == 201
        for index in range(32):
            body = {"advisory_id": "A%02d" % index, "ecosystem": ecosystems[index % 4], "package": "lib",
                    "ranges": [{"introduced": None, "fixed": None}], "severity": 90, "likelihood": 0, "day": huge}
            assert fixture.call("POST", "/advisories", body, "feed", "a%d" % index)[0] == 201
        for did in ("d1", "d2"):
            assert fixture.call("POST", "/deployments/" + did + "/scans", {"day": huge, "packages": [
                {"ecosystem": eco, "package": "lib", "version": "1.0.0"} for eco in ecosystems]}, "scanner", did)[0] == 200
        assert fixture.call("POST", "/advisories/A00/exploited", {"day": huge + 8}, "feed", "exploit")[0] == 200
        base = "http://127.0.0.1:%d" % fixture.port
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(headless=True)
            page = browser.new_page(viewport={"width": 1440, "height": 1000}, device_scale_factor=1)
            requests, errors = [], []
            page.on("request", lambda request: requests.append(request.url))
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.goto(base + "/dashboard")
            assert not page.locator('[data-testid="summary-day"]').is_visible()
            page.locator('[data-testid="dashboard-token"]').fill("ops")
            page.locator('[data-testid="dashboard-open"]').click()
            page.locator('[data-testid="summary-day"]').wait_for(state="visible")
            assert page.locator('[data-testid="summary-day"]').inner_text() == str(huge + 8)
            assert page.locator('[data-testid="exposures"] > *').count() == 50
            expected = fixture.call("GET", "/exposures?limit=50")[1]["exposures"]
            rendered = page.locator('[data-testid="exposures"] > *').evaluate_all("nodes => nodes.map(n => ({id:n.dataset.testid, values:[...n.querySelectorAll('[data-testid]')].map(v=>v.textContent)}))")
            for row, source in zip(rendered, expected):
                assert row["id"] == "exposure-" + source["deployment_id"] + "/" + source["advisory_id"]
                assert row["values"] == [source["ecosystem"] + " " + source["package"], source["version"],
                    str(source["fix_by"]), "exploited" if source["exploited"] else "overdue" if source["overdue"] else "open"]
            page.screenshot(path=str(output / "dashboard-desktop.png"))
            page.locator('[data-testid="exposures-ecosystem"]').select_option("heron")
            page.wait_for_function("() => document.querySelector('#fleet').hidden === false && document.querySelectorAll('#exposures > *').length === 16")
            assert all(text == "heron lib" for text in page.locator('[data-testid$="-package"]').all_text_contents())
            assert fixture.call("POST", "/releases", {"package": "later", "version": "1.0.0", "day": huge + 9}, "feed", "later")[0] == 201
            page.locator('[data-testid="dashboard-refresh"]').click()
            page.wait_for_function("() => document.querySelector('[data-testid=summary-day]').textContent === '" + str(huge + 9) + "'")
            assert page.locator('[data-testid="dashboard-token"]').input_value() == "ops"
            assert page.locator('[data-testid="exposures-ecosystem"]').input_value() == "heron"
            page.set_viewport_size({"width": 390, "height": 844})
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            page.screenshot(path=str(output / "dashboard-mobile.png"))
            page.locator('[data-testid="dashboard-token"]').fill("feed")
            page.locator('[data-testid="dashboard-open"]').click()
            page.locator('[data-testid="dashboard-error"]').wait_for(state="visible")
            assert not page.locator('[data-testid="summary-day"]').is_visible()
            assert page.locator('[data-testid="exposures"] > *').count() == 0
            page.screenshot(path=str(output / "dashboard-auth-error.png"))
            fixture.call("POST", "/_test/reset", RESET)
            page.locator('[data-testid="dashboard-token"]').fill("ops")
            page.locator('[data-testid="dashboard-open"]').click()
            page.locator('#empty').wait_for(state="visible")
            assert page.locator('[data-testid="exposures"] > *').count() == 0
            assert page.locator('[data-testid="summary-open-exposures"]').inner_text() == "0"
            page.screenshot(path=str(output / "dashboard-empty.png"))
            assert not errors, errors
            assert all(url.startswith(base + "/") for url in requests), requests
            browser.close()
        result = {"status": "PASS", "checks": ["initial hidden", "ops access", "first50 API match", "exact large decimals",
            "ecosystem filter", "refresh retention", "mobile no overflow", "non-ops clears fleet", "empty fleet", "no external requests"],
            "browser_requests": len(requests), "page_errors": errors}
        (output / "browser-development.json").write_text(json.dumps(result, indent=2) + "\n")
        print(json.dumps(result))
    finally:
        fixture.tearDown()


if __name__ == "__main__":
    main()
