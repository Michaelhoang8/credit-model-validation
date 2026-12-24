"""Exercise the actual local review UI; optional screenshots and browser recording."""

import argparse
import json
import shutil
import subprocess
from datetime import datetime, timezone
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser()
parser.add_argument("--url", default="http://127.0.0.1:8791")
parser.add_argument("--capture", action="store_true")
args = parser.parse_args()
destination = ROOT / "docs/evidence"
destination.mkdir(parents=True, exist_ok=True)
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
    if args.capture:
        options.update(
            record_video_dir=str(ROOT / "runtime/video"),
            record_video_size={"width": 1440, "height": 1000},
        )
    context = browser.new_context(**options)
    page = context.new_page()
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.goto(args.url, wait_until="networkidle")
    page.get_by_role("heading", name="Probability calibration", exact=True).wait_for()

    def capture(name, full=True):
        page.wait_for_timeout(1200 if args.capture else 100)
        if args.capture:
            page.screenshot(path=str(destination / name), full_page=full)

    check("Calibration page loads", page.locator(".curve").count() == 1)
    check(
        "Selected model shows distinct behavioral group count",
        "4,377" in page.locator("#app").inner_text(),
    )
    check(
        "All observation bins conserve test rows",
        sum(
            int(text.replace(",", ""))
            for text in page.locator("svg text").all_text_contents()
            if text.replace(",", "").isdigit()
        )
        == 4430,
    )
    capture("calibration.png")
    if args.capture:
        page.mouse.wheel(0, 340)
        page.wait_for_timeout(1000)
        page.mouse.wheel(0, -340)
        page.wait_for_timeout(500)
    page.locator('[data-bin="5"]').click()
    check(
        "Bin selection updates detail",
        "Bin 6" in page.locator(".bin-detail").inner_text(),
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
        .startswith("Raw probabilities"),
    )
    capture("raw-probabilities.png")
    page.locator("#model").select_option("logistic")
    check(
        "Baseline selection changes model context",
        "COMPARISON BASELINE" in page.locator(".model-tag").inner_text(),
    )
    page.locator("#calibrated").click()
    capture("logistic-baseline.png")
    page.locator('nav [data-view="experiment"]').click()
    check("Four partitions rendered", page.locator(".split-steps>div").count() == 4)
    check(
        "Comparison table contains both models and raw/calibrated",
        page.locator("tbody tr").count() == 4,
    )
    check(
        "Selection and test evidence distinguished",
        "evaluation, not selection" in page.locator("#app").inner_text(),
    )
    capture("experiment.png")
    page.locator('nav [data-view="audit"]').click()
    check("Age audit rows rendered", page.locator("tbody tr").count() == 4)
    page.locator("#audit-group").select_option("source_sex_code")
    check("Audit dimension changes aggregates", page.locator("tbody tr").count() == 2)
    capture("aggregate-audit.png")
    page.locator('nav [data-view="serving"]').click()
    check("Release history rendered", page.locator(".event").count() == 4)
    check(
        "Rollback evidence visible",
        "rollback" in page.locator(".timeline").inner_text().lower(),
    )
    check("HTTP rejection evidence visible", page.locator("tbody tr").count() == 7)
    capture("release-validation.png")
    page.locator('nav [data-view="drift"]').click()
    shifted = page.locator(".big-metric").inner_text()
    capture("controlled-drift.png")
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
    capture("source-provenance.png", full=False)
    page.keyboard.press("Escape")
    check("Keyboard closes source dialog", not page.locator("dialog").is_visible())
    with page.expect_download() as download:
        page.locator("#download").click()
    downloaded = json.loads(Path(download.value.path()).read_text())
    check(
        "Review download contains selected model",
        downloaded["decision"]["selected_model"] == "boosted",
    )
    video = page.video
    context.close()
    if args.capture:
        source_video = Path(video.path())
        executable = shutil.which("ffmpeg")
        if not executable:
            raise RuntimeError("ffmpeg required to produce the shareable recording")
        subprocess.run(
            [
                executable,
                "-y",
                "-i",
                str(source_video),
                "-an",
                "-c:v",
                "libx264",
                "-pix_fmt",
                "yuv420p",
                "-crf",
                "23",
                "-movflags",
                "+faststart",
                str(destination / "review-walkthrough.mp4"),
            ],
            check=True,
            capture_output=True,
        )
        source_video.unlink()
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
    if args.capture:
        phone.screenshot(
            path=str(destination / "mobile-calibration.png"), full_page=True
        )
    mobile.close()
    browser.close()
    check("No JavaScript runtime errors", not errors)

report = {
    "recorded_at_utc": datetime.now(timezone.utc).isoformat(),
    "passed": len(checks),
    "checks": checks,
    "javascript_errors": errors,
    "capture": args.capture,
    "recording_description": "Actual automated browser interaction with the local review UI; no staged screenshots or fabricated model results.",
}
(ROOT / "reports/browser-validation.json").write_text(
    json.dumps(report, indent=2) + "\n", encoding="utf-8", newline="\n"
)
print(json.dumps({"passed": len(checks), "capture": args.capture}))
