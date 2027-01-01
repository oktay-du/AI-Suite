"""Static accessibility checks for the AI Suite source.

This does not replace browser, keyboard, gamepad or NVDA runtime testing.
"""

import json
from pathlib import Path

BASE = Path(__file__).resolve().parent


def main():
    _suite_path = BASE.parent / "AI-Suite-WebUI.py"
    suite = _suite_path.read_text(encoding="utf-8")
    checks = {
        "document_language_english": "document.documentElement.lang = 'en'" in suite
        or 'lang="en"' in suite,
        "visible_focus": ":focus-visible" in suite,
        "target_44px": "44px" in suite,
        "reduced_motion": "prefers-reduced-motion" in suite,
        "forced_colors": "forced-colors" in suite,
        "aria_live": "aria-live" in suite,
        "keyboard_shortcuts": "Alt+C" in suite or "altKey" in suite,
        "gamepad_navigation": "getGamepads" in suite,
        "rtl_support": ".dir = 'auto'" in suite or "'rtl'" in suite,
        "system_fonts": "system-ui" in suite,
        "no_google_fonts": "fonts.googleapis.com" not in suite,
    }
    print(json.dumps({"ok": all(checks.values()), "checks": checks}, indent=2))
    if not all(checks.values()):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
