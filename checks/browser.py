"""Optional end-to-end smoke test for a local server or the static replay."""

import argparse
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--local", action="store_true")
parser.add_argument("--executable")
args = parser.parse_args()
url = (
    "http://127.0.0.1:8000/"
    if args.local
    else (Path(__file__).parents[1] / "docs/index.html").resolve().as_uri()
)

with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=args.executable, headless=True)
    for width in (360, 1280):
        page = browser.new_page(viewport={"width": width, "height": 880})
        errors = []
        page.on("pageerror", lambda error, errors=errors: errors.append(str(error)))
        page.goto(url)
        expect(page.locator("#count")).to_have_text("4 / 4")
        page.locator("#absence").click()
        expect(page.locator("#status")).to_have_text("Outdated")
        page.locator("#approve").click()
        expect(page.locator("#count")).to_have_text("3 / 4")
        expect(page.locator("#booked")).to_have_text("0 simulated bookings")
        expect(page.locator("#trace")).to_contain_text("stale")
        page.locator("#approve").click()
        expect(page.locator("#booked")).to_have_text("3 simulated bookings")
        if args.local:
            page.reload()
            expect(page.locator("#status")).to_have_text("Approved")
        for goal, points in (("priority", "12 / 17"), ("coverage", "9 / 17")):
            page.locator(f'[data-goal="{goal}"]').click()
            page.locator('[data-cap="35"]').click()
            expect(page.locator("#time")).to_contain_text("/ 35")
            page.locator("#absence").click()
            expect(page.locator("#status")).to_have_text("Outdated")
            page.locator("#approve").click()
            expect(page.locator("#points")).to_have_text(points)
            page.locator("#reject").click()
            expect(page.locator("#status")).to_have_text("Rejected")
            expect(page.locator("#booked")).to_have_text("0 simulated bookings")
        page.locator("#restart").click()
        expect(page.locator("#time")).to_have_text("42 / 48")
        assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
        assert not errors, errors
        print(f"Passed {width}px · {url}")
        page.close()
    browser.close()
