#!/usr/bin/env python3
"""AI Suite menu structure (user, 2026-12-22).

Everything belongs where it is used, not as its own menu point:
- Tags and Prefill live inside Image creation (accordions, before the
  Slider Character Editor), next to Slider/Objects/Presets which already
  moved there.
- Character Training lives inside Programs: it never executes training,
  it opens Locally Uncensored (standard, LU mode) or Unsloth Studio
  (alternative), so it is a program launcher, not a workspace.

Result: 9 fixed tabs - Start, Jarvis, Image, Media Studio, Automation,
Programs, System Assistant, Archive, Settings.

Patches C:\\AI\\AI-Suite-WebUI.py and the rebuild generator next to this
script (suite-ui-rebuild-2026-12-22.py) so a later rebuild keeps the
structure. Dry-run is the default, execution needs --run --confirm,
a backup is written first, nothing is deleted, no Enter pauses, seed 42.
"""

from __future__ import annotations

import argparse
import ast
import json
import py_compile
import shutil
import sys
import tempfile
import time
from pathlib import Path

SEED_DEFAULT = 42
DEFAULT_WEBUI = Path(r"C:\AI\AI-Suite-WebUI.py")

NEW_TABS = (
    "Start",
    "Jarvis",
    "Image",
    "Media Studio",
    "Automation",
    "Programs",
    "System Assistant",
    "Archive",
    "Settings",
)

# (tab label, accordion title, target tab, insert before this accordion)
MOVES = (
    ("Tags", "Tags", "Image", "Slider Character Editor"),
    ("Prefill", "Prefill", "Image", "Slider Character Editor"),
    ("Character Training", "Character Training", "Programs", None),
)

OLD_TABS_FORMS = (
    """TABS = (
    "Start", "Jarvis", "Tags", "Character Training",
    "Prefill", "Image", "Media Studio", "Automation",
    "Programs", "System Assistant", "Archive", "Settings",
)""",
    """TABS = (
    "Start", "Jarvis", "Tags", "Slider Character", "Character Training",
    "Prefill", "Objects", "Image", "Media Studio", "Automation",
    "Presets", "Programs", "System Assistant", "Archive", "Settings",
)""",
)
NEW_TABS_FORM = """TABS = (
    "Start", "Jarvis", "Image", "Media Studio", "Automation",
    "Programs", "System Assistant", "Archive", "Settings",
)"""

TEXT_UPDATES = (
    ("fixed 12-tab", "fixed 9-tab"),
    ("exactly these 12 tabs", "exactly these 9 tabs"),
    ("all 12 tabs", "all 9 tabs"),
    ("12 tabs in the bar", "9 tabs in the bar"),
    ("(12 tabs,", "(9 tabs,"),
    ('checks["tabs_12"] = len(TABS) == 12', 'checks["tabs_9"] = len(TABS) == 9'),
    ("fixed 12 tabs", "fixed 9 tabs"),
)


def _extract_tab_block(source: str, label: str):
    """Return (source_without_block, inner_lines) for a top-level tab."""
    lines = source.splitlines(keepends=True)
    start = None
    for i, line in enumerate(lines):
        if line.rstrip() == f'            with gr.Tab("{label}"):':
            start = i
            break
    if start is None:
        return source, None
    end = len(lines)
    for j in range(start + 1, len(lines)):
        if lines[j].strip() and not lines[j].startswith("                "):
            end = j
            break
    inner = lines[start + 1 : end]
    while inner and not inner[-1].strip():
        inner.pop()
    return "".join(lines[:start] + lines[end:]), inner


def _insert_into_tab(
    source: str, target: str, section: str, before_accordion: str | None
) -> str | None:
    """Insert an accordion section into a tab: before the named accordion
    if present, else at the end of the tab block."""
    lines = source.splitlines(keepends=True)
    start = None
    for i, line in enumerate(lines):
        if line.rstrip() == f'            with gr.Tab("{target}"):':
            start = i
            break
    if start is None:
        return None
    end = len(lines)
    for j in range(start + 1, len(lines)):
        if lines[j].strip() and not lines[j].startswith("                "):
            end = j
            break
    insert_at = end
    if before_accordion:
        needle = f'                with gr.Accordion("{before_accordion}"'
        for j in range(start + 1, end):
            if lines[j].startswith(needle):
                insert_at = j
                break
    return "".join(lines[:insert_at]) + section + "".join(lines[insert_at:])


def patch_source(source: str) -> tuple[str, list[str]]:
    applied: list[str] = []
    for label, title, target, before in MOVES:
        if (
            f'gr.Accordion("{title}"' in source
            and f'with gr.Tab("{label}")' not in source
        ):
            continue  # already moved (idempotent)
        source, inner = _extract_tab_block(source, label)
        if inner is None:
            continue
        body = "".join(("    " + line) if line.strip() else line for line in inner)
        section = (
            f'                with gr.Accordion("{title}", open=False):\n' + body + "\n"
        )
        new = _insert_into_tab(source, target, section, before)
        if new is None:
            applied.append(
                f"WARNING: target tab {target} not found, "
                f"{label} block dropped from patch"
            )
            continue
        source = new
        applied.append(f"moved {label} into {target}")
    for old in OLD_TABS_FORMS:
        if old in source:
            source = source.replace(old, NEW_TABS_FORM)
            applied.append("TABS tuple -> 9 tabs")
    for old, new in TEXT_UPDATES:
        if old in source:
            source = source.replace(old, new)
            applied.append(f"text: {old} -> {new}")
    return source, applied


def backup_path(target: Path) -> Path:
    candidate = target.with_name(target.name + ".bak-2026-12-22")
    if not candidate.exists():
        return candidate
    stamp = time.strftime("%Y%m%d-%H%M%S")
    return target.with_name(f"{target.name}.bak-{stamp}")


def process(path: Path, execute: bool) -> dict:
    row = {
        "file": str(path),
        "exists": path.exists(),
        "applied": [],
        "written": False,
        "backup": None,
        "syntax_ok": None,
    }
    if not path.exists():
        row["note"] = "missing, skipped (not guessed)"
        return row
    source = path.read_text(encoding="utf-8")
    patched, applied = patch_source(source)
    row["applied"] = applied
    row["changed"] = patched != source
    if row["changed"]:
        try:
            ast.parse(patched)
            row["syntax_ok"] = True
        except SyntaxError as exc:
            row["syntax_ok"] = False
            row["error"] = f"patched source does not parse: {exc}"
            return row
        # structural verification: no moved tab may remain top-level
        for label, _title, _target, _before in MOVES:
            if f'with gr.Tab("{label}")' in patched:
                row["syntax_ok"] = False
                row["error"] = f"{label} still a top-level tab after patch"
                return row
    if execute and row["changed"]:
        backup = backup_path(path)
        shutil.copy2(path, backup)
        row["backup"] = str(backup)
        path.write_text(patched, encoding="utf-8")
        py_compile.compile(str(path), doraise=True)
        row["written"] = True
        row["verified_reread"] = path.read_text(encoding="utf-8") == patched
    return row


SAMPLE = """TABS = (
    "Start", "Jarvis", "Tags", "Character Training",
    "Prefill", "Image", "Media Studio", "Automation",
    "Programs", "System Assistant", "Archive", "Settings",
)


def build_ui():
    with gr.Tabs():
            with gr.Tab("Start"):
                gr.Markdown("s")
            with gr.Tab("Tags"):
                gr.Markdown("tags here")
            with gr.Tab("Character Training"):
                gr.Markdown("open LU standard")
            with gr.Tab("Prefill"):
                gr.Markdown("prefill here")
            with gr.Tab("Image"):
                gr.Markdown("generate")
                with gr.Accordion("Slider Character Editor", open=False):
                    gr.Markdown("sliders")
            with gr.Tab("Programs"):
                gr.Markdown("programs")
            with gr.Tab("Settings"):
                gr.Markdown("settings")
"""


def self_test() -> dict:
    checks = {}
    patched, applied = patch_source(SAMPLE)
    checks["tags_not_tab"] = 'gr.Tab("Tags")' not in patched
    checks["prefill_not_tab"] = 'gr.Tab("Prefill")' not in patched
    checks["training_not_tab"] = 'gr.Tab("Character Training")' not in patched
    checks["tags_accordion_in_image"] = (
        patched.index('gr.Tab("Image")')
        < patched.index('gr.Accordion("Tags"')
        < patched.index('gr.Accordion("Slider Character Editor"')
    )
    checks["prefill_before_slider"] = patched.index(
        'gr.Accordion("Prefill"'
    ) < patched.index('gr.Accordion("Slider Character Editor"')
    checks["training_in_programs"] = (
        patched.index('gr.Tab("Programs")')
        < patched.index('gr.Accordion("Character Training"')
        < patched.index('gr.Tab("Settings")')
    )
    checks["content_kept"] = all(
        text in patched
        for text in ("tags here", "prefill here", "open LU standard", "generate")
    )
    checks["tabs_tuple_9"] = NEW_TABS_FORM in patched
    checks["parses"] = True
    try:
        ast.parse(patched)
    except SyntaxError:
        checks["parses"] = False
    again, _ = patch_source(patched)
    checks["idempotent"] = again == patched
    with tempfile.TemporaryDirectory() as tmp:
        target = Path(tmp) / "AI-Suite-WebUI.py"
        target.write_text(SAMPLE, encoding="utf-8")
        dry = process(target, execute=False)
        checks["dry_run_writes_nothing"] = (
            not dry["written"] and target.read_text(encoding="utf-8") == SAMPLE
        )
        done = process(target, execute=True)
        checks["execute_writes"] = bool(done["written"] and done["syntax_ok"])
        checks["backup_keeps_old"] = bool(done["backup"]) and 'gr.Tab("Tags")' in Path(
            done["backup"]
        ).read_text(encoding="utf-8")
    passed = sum(1 for v in checks.values() if v)
    return {
        "ok": passed == len(checks),
        "passed": passed,
        "total": len(checks),
        "checks": checks,
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        description="AI Suite structure: Tags/Prefill into Image, "
        "Character Training into Programs (9 tabs)"
    )
    parser.add_argument("--run", action="store_true")
    parser.add_argument("--confirm", action="store_true")
    parser.add_argument("--webui", type=Path, default=DEFAULT_WEBUI)
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args(argv)
    if args.self_test:
        result = self_test()
        print(json.dumps(result, indent=2, ensure_ascii=False))
        return 0 if result["ok"] else 1
    if args.run and not args.confirm:
        print("Refusing: --run needs --confirm. Nothing written.", file=sys.stderr)
        return 2
    targets = [
        args.webui,
        Path(__file__).resolve().parent / "suite-ui-rebuild-2026-12-22.py",
    ]
    rows = [process(t, execute=bool(args.run)) for t in targets]
    ok = all(r.get("syntax_ok") is not False for r in rows) and rows[0]["exists"]
    print(
        json.dumps(
            {
                "seed": SEED_DEFAULT,
                "execute": bool(args.run),
                "files": rows,
                "tabs": list(NEW_TABS),
                "ok": ok,
                "next": "stop the old Suite (Ctrl+C, port 7860), restart with "
                "Start-AI-Suite.py, open http://127.0.0.1:7860 - 9 tabs; "
                "Tags/Prefill accordions inside Image, Character "
                "Training accordion inside Programs",
            },
            indent=2,
            ensure_ascii=False,
        )
    )
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
