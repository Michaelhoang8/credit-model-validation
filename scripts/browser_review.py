"""Clicks through the model review in a real browser. Start the server first."""

import argparse
import json
from pathlib import Path

from playwright.sync_api import sync_playwright

parser = argparse.ArgumentParser()
parser.add_argument("--url", default="http://127.0.0.1:8791")
args = parser.parse_args()
checks = []


def check(name, condition):
    if not condition:
        raise AssertionError(name)
    checks.append({"name": name, "passed": True})


with sync_playwright() as playwright:
    browser = playwright.chromium.launch(
        channel="msedge" if __import__("sys").platform == "win32" else None
    )
    options = {"viewport": {"width": 1440, "height": 1000}, "device_scale_factor": 1}
    context = browser.new_context(**options)
    page = context.new_page()
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.goto(args.url, wait_until="networkidle")
    page.get_by_role("heading", name="Is 30% really 30%?", exact=True).wait_for()

    check("Calibration page loads", page.locator(".curve").count() == 1)
    check(
        "All observation bins conserve test rows",
        sum(
            int(text.replace(",", ""))
            for text in page.locator("svg text").all_text_contents()
            if text.replace(",", "").isdigit()
        )
        == 4430,
    )
    page.locator('[data-bin="5"]').click()
    check(
        "Bin selection updates detail",
        "Told 50% to 60%" in page.locator(".bin-detail").inner_text(),
    )
    page.locator("#raw").click()
    check(
        "Raw probabilities toggle",
        page.locator("#raw").get_attribute("aria-pressed") == "true",
    )
    check(
        "Raw metrics do not show calibrated bootstrap intervals",
        page.locator(".metric small")
        .first.inner_text()
        .startswith("Before any"),
    )
    page.locator("#model").select_option("logistic")
    check(
        "Baseline selection changes model context",
        "for comparison" in page.locator(".model-tag").inner_text(),
    )
    page.locator("#calibrated").click()
    page.locator('nav [data-view="experiment"]').click()
    check("Four partitions rendered", page.locator(".split-steps>div").count() == 4)
    check(
        "Comparison table contains both models and raw/calibrated",
        page.locator("tbody tr").count() == 4,
    )
    check(
        "Selection and test evidence distinguished",
        "The final exam" in page.locator("#app").inner_text(),
    )
    page.locator('nav [data-view="audit"]').click()
    check("Age audit rows rendered", page.locator("tbody tr").count() == 4)
    page.locator("#audit-group").select_option("source_sex_code")
    check("Audit dimension changes aggregates", page.locator("tbody tr").count() == 2)
    page.locator('nav [data-view="serving"]').click()
    check("Release history rendered", page.locator(".event").count() == 4)
    check(
        "Rollback evidence visible",
        "went back" in page.locator(".timeline").inner_text().lower(),
    )
    check("HTTP rejection evidence visible", page.locator("tbody tr").count() == 7)
    page.locator('nav [data-view="drift"]').click()
    shifted = page.locator(".big-metric").inner_text()
    page.locator("#baseline-drift").click()
    check(
        "Drift fixture toggle changes metric",
        shifted != page.locator(".big-metric").inner_text(),
    )
    check("All drift bin rows rendered", page.locator("tbody tr").count() == 10)
    page.locator("#source-button").click()
    check(
        "Source dialog exposes data vintage and licence",
        "CC BY 4.0" in page.locator("dialog").inner_text()
        and "2005" in page.locator("dialog").inner_text(),
    )
    page.keyboard.press("Escape")
    check("Keyboard closes source dialog", not page.locator("dialog").is_visible())
    with page.expect_download() as download:
        page.locator("#download").click()
    downloaded = json.loads(Path(download.value.path()).read_text())
    check(
        "Review download contains selected model",
        downloaded["decision"]["selected_model"] == "boosted",
    )
    context.close()
    mobile = browser.new_context(
        viewport={"width": 390, "height": 844},
        device_scale_factor=1,
        reduced_motion="reduce",
    )
    phone = mobile.new_page()
    phone.goto(args.url, wait_until="networkidle")
    for view in ["calibration", "experiment", "audit", "serving", "drift"]:
        phone.locator(f'nav [data-view="{view}"]').click()
        check(
            f"Mobile {view} has no page-level horizontal overflow",
            phone.evaluate("document.documentElement.scrollWidth <= window.innerWidth"),
        )
    phone.locator('nav [data-view="calibration"]').click()
    mobile.close()
    browser.close()
    check("No JavaScript runtime errors", not errors)

print(f"{len(checks)} checks passed")
