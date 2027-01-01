"""Exercise the actual Matrix overlay on inert markup with no running server."""

import json
import os
import shutil
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
js = (ROOT / "suite_matrix.js").read_text("utf8")
css = (ROOT / "suite_matrix.css").read_text("utf8")
messages = json.loads((ROOT / "suite_locales.json").read_bytes())
options = {
    "version": "preview",
    "portable": False,
    "desktop": False,
    "messages": messages,
}
html = (
    '<!doctype html><meta charset=utf-8><gradio-app><div><div role="tablist">'
    + "".join(
        f'<button role="tab">{name}</button>'
        for name in (
            "Start",
            "Jarvis",
            "Image",
            "Video/Audio",
            "Understand",
            "Automation",
            "Programs",
            "System Assistant",
            "Archive",
            "Settings",
        )
    )
    + "</div></div></gradio-app>"
)


def main():
    with sync_playwright() as pw:
        browser = pw.chromium.launch(
            executable_path=os.getenv("CHROMIUM_PATH")
            or shutil.which("chromium")
            or shutil.which("google-chrome")
        )
        failures = []
        for width in (320, 390, 768, 1024, 1440):
            for lang, zoom in (("en", 100), ("de", 125), ("tr", 150), ("ar", 200)):
                errors = []
                page = browser.new_page(
                    viewport={"width": width, "height": 900}, reduced_motion="reduce"
                )
                page.set_default_timeout(2500)
                page.on("pageerror", lambda e, errors=errors: errors.append(str(e)))
                page.route(
                    "**/*",
                    lambda r: (
                        r.fulfill(content_type="text/html", body=html)
                        if r.request.url == "https://demo.invalid/"
                        else r.abort()
                    ),
                )
                page.goto("https://demo.invalid/")
                page.evaluate(
                    "(scale)=>localStorage.setItem('suite.desktop.v1.full',JSON.stringify({scale,rain:false}))",
                    zoom,
                )
                page.evaluate(
                    "([options,sheet])=>{" + js + "\n}",
                    [dict(options, language=lang), css],
                )
                assert page.locator("html").get_attribute("dir") == (
                    "rtl" if lang == "ar" else "ltr"
                )
                page.locator("#mx-description").evaluate(
                    "e=>e.textContent+=' '+'Example'.repeat(45)"
                )

                def fits(page=page):
                    return page.evaluate(
                        "document.documentElement.scrollWidth<=innerWidth && ![...document.querySelectorAll('#mx-description,#mx-main,#mx-top,#mx-dialog[open]')].some(e=>e.scrollWidth>e.clientWidth+2)"
                    )

                if not fits():
                    failures.append((width, lang, "start"))
                page.locator("#mx-exit").focus()
                page.keyboard.press("Enter")
                assert page.locator("#mx-dialog").is_visible()
                for control in ("#mx-confirm", "#mx-cancel"):
                    assert page.locator(control).is_visible()
                if not fits():
                    failures.append((width, lang, "dialog"))
                page.locator("#mx-cancel").focus()
                page.keyboard.press("Enter")
                assert not page.locator("#mx-dialog").is_visible()
                assert page.evaluate("document.activeElement.id") == "mx-exit"
                if page.locator("#mx-toggle").is_visible():
                    page.locator("#mx-toggle").focus()
                    page.keyboard.press("Enter")
                page.locator("#mx-nav [data-go=settings]").focus()
                page.keyboard.press("Enter")
                assert page.evaluate("document.activeElement.id") == "mx-heading"
                if not fits():
                    failures.append((width, lang, "settings"))
                if errors:
                    failures.append((width, lang, errors))
                page.close()
        browser.close()
        if failures:
            raise AssertionError(failures)
        print("20 Matrix combinations passed. Synthetic tabs, no live services.")


if __name__ == "__main__":
    main()
