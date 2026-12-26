"""Plays a few hands on a desktop and a phone. FILM=file.webp also saves a short film of it."""

import io
import os
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

PAGE = (Path(__file__).parent / "index.html").resolve().as_uri()


def main():
    film = os.environ.get("FILM")
    with sync_playwright() as p:
        browser = p.chromium.launch()
        for width, height in ((1280, 900), (390, 844)):
            page = browser.new_page(viewport={"width": width, "height": height}, accept_downloads=True, reduced_motion="reduce")
            errors, frames = [], []
            page.on("pageerror", lambda e, errors=errors: errors.append(str(e)))
            page.goto(PAGE)
            page.evaluate("document.fonts.ready")

            def shot(ms, page=page, frames=frames, on=film and width == 1280):
                if on:
                    frames.append((page.screenshot(), ms))

            def section(i, page=page):
                page.evaluate(f"scrollTo(0, document.querySelectorAll('section')[{i}].offsetTop + 20)")

            shot(1800)
            section(0)
            for _ in range(2):
                shot(1100)
                worst = page.evaluate("hand.map((p, i) => [p[5] + p[6], i]).sort((a, b) => b[0] - a[0]).map((x) => x[1])")
                for i in (worst[0], worst[2]):
                    page.locator(".card").nth(i).click()
                    shot(600)
                page.locator("#next").click()
                expect(page.locator("#say")).to_contain_text("You found")
                assert page.locator(".card.gone").count() == 2
                shot(2500)
                page.locator("#next").click()
            section(1)
            for value in (1, 3, 5, 7):
                page.locator("#slide").fill(str(value))
                shot(900)
            section(2)
            shot(900)
            page.locator("#test").click()
            assert page.locator("#mine").inner_text() == "348 found"
            shot(2300)
            page.locator(".step button").nth(1).click()
            assert page.locator("#mine").inner_text() == "?"
            with page.expect_download() as event:
                page.locator("#save").click()
            assert '"one month late",2' in Path(event.value.path()).read_text(encoding="utf-8-sig")
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), width
            assert not errors, errors
            if frames:
                from PIL import Image

                pictures = [Image.open(io.BytesIO(f)).convert("RGB").resize((960, 675), Image.LANCZOS) for f, _ in frames]
                pictures[0].save(film, save_all=True, append_images=pictures[1:], duration=[ms for _, ms in frames], loop=0, quality=76, method=6)
            page.close()
        browser.close()
    print("crystal ball page works on a desktop and a phone")


if __name__ == "__main__":
    main()
