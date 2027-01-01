"""Build the active Gradio app without invoking its launcher or starting model services."""

import json
import os
import re
import runpy
import shutil
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

os.environ.update(GRADIO_ANALYTICS_ENABLED="False", HF_HUB_OFFLINE="1")
import gradio as gr


def browser_test(demo, ui):
    from playwright.sync_api import expect, sync_playwright

    chromium = (
        os.environ.get("CHROMIUM_PATH")
        or shutil.which("chromium")
        or shutil.which("google-chrome")
    )
    errors = []
    try:
        _, url, _ = demo.launch(
            server_name="127.0.0.1",
            share=False,
            inbrowser=False,
            quiet=True,
            prevent_thread_lock=True,
            css=ui["CSS"],
            theme=gr.themes.Base(),
        )
        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=chromium, headless=True)
            page = browser.new_page(viewport={"width": 1440, "height": 1000})
            page.route(
                "**/*",
                lambda r: r.continue_() if r.request.url.startswith(url) else r.abort(),
            )
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.goto(url, wait_until="domcontentloaded")
            page.wait_for_selector(
                '#suite-tabs[data-navigation-ready="true"]',
                state="attached",
                timeout=15000,
            )
            tabs = page.locator("#suite-tabs [role=tablist]").first.locator(
                "[role=tab]"
            )
            expect(tabs).to_have_text(list(ui["TABS"]))
            page.wait_for_selector("#mx-heading", timeout=15000)
            nav = page.locator("#mx-nav")
            for i, key in enumerate(
                [
                    "cpu",
                    "chat",
                    "image",
                    "film",
                    "eye",
                    "jobs",
                    "apps",
                    "pulse",
                    "history",
                    "settings",
                ]
            ):
                nav.locator(f'[data-go="{key}"]').click(timeout=4000)
                if key == "settings":
                    for section, index in [("ai", 0), ("interfaces", 6), ("suite", 9)]:
                        page.locator(f'[data-go="settings/{section}"]').click()
                        expect(tabs.nth(index)).to_have_attribute(
                            "aria-selected", "true"
                        )
                        expect(page.locator(".mx-prefs")).to_be_visible()
                    expect(
                        page.get_by_role("button", name="Save settings")
                    ).to_be_visible()
                    assert len(page.context.pages) == 1
                expect(tabs.nth(i)).to_have_attribute("aria-selected", "true")
            page.locator('[data-go="settings/update"]').click()
            expect(page.locator("#mx-install")).to_be_disabled()
            page.locator('[data-go="settings/presentation"]').click()
            page.locator('[data-pref="rain"]').uncheck()
            expect(page.locator("#matrix-rain")).to_be_hidden()
            page.locator('[data-pref="rain"]').check()
            expect(page.locator("#matrix-rain")).to_be_visible()
            page.locator("#mx-heading").focus()
            for key, i in [("c", 1), ("p", 6)]:
                page.keyboard.press("Alt+" + key)
                expect(tabs.nth(i)).to_have_attribute("aria-selected", "true")
            page.keyboard.press("Alt+s")
            expect(page.locator("#mx-heading")).to_have_text("AI Suite")
            nav.locator("[data-go=cpu]").click()
            expect(tabs.nth(0)).to_have_attribute("aria-selected", "true")
            expect(
                page.locator("[aria-live=polite]").filter(has_text="modules loaded")
            ).to_be_visible()
            page.evaluate("""() => {
                navigator.getGamepads = () => [{mapping:'standard', buttons:{5:{pressed:true}}}];
                window.dispatchEvent(new Event('gamepadconnected'));
            }""")
            expect(tabs.nth(1)).to_have_attribute("aria-selected", "true")
            page.set_viewport_size({"width": 390, "height": 844})
            prompt = page.locator("#suite-tabs textarea:visible:not([readonly])").first
            prompt.fill("سلام", timeout=3000)
            expect(prompt).to_have_css("direction", "rtl")
            page.keyboard.press("Alt+p")
            expect(tabs.nth(1)).to_have_attribute("aria-selected", "true")
            if errors:
                raise AssertionError(errors)
            browser.close()
    finally:
        demo.close(verbose=False)


def main():
    building = True

    def prevent_io(event, args):
        if building and event in {"socket.connect", "subprocess.Popen", "os.system"}:
            raise PermissionError("External call during UI build: " + event)

    sys.addaudithook(prevent_io)
    ui = runpy.run_path(str(Path(__file__).with_name("AI-Suite-WebUI.py")))[
        "build_ui"
    ].__globals__
    ui["gpu_reading"] = lambda: None
    ui["_port_open"] = lambda *a, **kw: False
    ui["modes"].status = lambda: "Offline smoke test"
    demo = ui["build_ui"]()
    # Exercise the full panel in isolation even on a machine with no weights.
    # Use metadata only. No files are created and no inference is requested.
    example = dict(family="MOSS", steps=8, cfg=1, sampler="euler", scheduler="beta")
    catalog = ui["STUDIO_CATALOG"]
    with (
        patch.dict(catalog.models, {"moss-turbo": example}, clear=True),
        patch.dict(ui["_IMAGE_PROFILES"], {"moss-turbo": example}, clear=True),
    ):
        studio = ui["image_studio"].Studio(SimpleNamespace(**ui))
        with gr.Blocks():
            studio.prompt_panel(gr.Checkbox(value=False))
        if studio.base.value != "moss-turbo":
            raise AssertionError("Image panel selected an unavailable model")
    building = False
    failed = [row["file"] for row in ui["MODULE_STATUS"] if not row["ok"]]
    browser = "--browser" in sys.argv
    if browser:
        browser_test(demo, ui)
    print(
        json.dumps(
            dict(
                ok=not failed,
                tabs=ui["TABS"],
                modules=len(ui["MODULE_STATUS"]),
                image_models=len(ui["STUDIO_CATALOG"].names(False)),
                browser=browser,
                failed=failed,
            )
        )
    )
    return bool(failed)


if __name__ == "__main__":
    sys.exit(main())


def check_portable(demo):
    """Verify an actual LLM reply and archive lookup, including the rendered UI."""
    from playwright.sync_api import expect, sync_playwright

    executable = (
        os.getenv("CHROMIUM_PATH")
        or shutil.which("chromium")
        or shutil.which("google-chrome")
    )
    errors = []
    try:
        _, url, _ = demo.launch(
            server_name="127.0.0.1",
            share=False,
            inbrowser=False,
            quiet=True,
            prevent_thread_lock=True,
        )
        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=executable, headless=True)
            page = browser.new_page()
            page.route(
                "**/*",
                lambda route: (
                    route.continue_()
                    if route.request.url.startswith(url)
                    else route.abort()
                ),
            )
            page.on("pageerror", lambda err: errors.append(str(err)))
            page.goto(url, wait_until="domcontentloaded")
            page.locator("#mx-nav [data-go=chat]").click()
            page.get_by_label("Message", exact=True).fill(
                "What is the capital of France?"
            )
            page.get_by_role("button", name="Send", exact=True).click()
            expect(page.get_by_text("Paris", exact=False).first).to_be_visible(
                timeout=90000
            )
            page.locator("#mx-nav [data-go=history]").click()
            page.get_by_label("Archive search", exact=True).fill(
                "Weather station project name"
            )
            page.get_by_role("button", name="Search", exact=True).click()
            expect(page.get_by_label("Excerpts", exact=True)).to_have_value(
                re.compile("CopperMoon"), timeout=90000
            )
            if errors:
                raise AssertionError(errors)
            browser.close()
            print("Chromium OK: Jarvis / Paris, Archive / CopperMoon")
    finally:
        demo.close(verbose=False)
