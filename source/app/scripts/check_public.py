"""Check the source export before building binaries or starting services."""

import ast
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
manifest = ROOT / "scripts" / "source-files.txt"
expected = set(manifest.read_text(encoding="utf8").splitlines())
found = set()
errors = []
for item in ROOT.rglob("*"):
    relative = item.relative_to(ROOT)
    if relative.parts[0] == ".git":
        continue
    name = relative.as_posix()
    if item.is_symlink():
        errors.append(f"Unexpected symlink at {name}")
        continue
    if item.is_dir():
        continue
    found.add(name)
    if name not in expected:
        continue
    if item.suffix in {".png", ".gif"} and relative.parts[:2] == ("site", "media"):
        continue
    text = item.read_text(encoding="utf-8-sig")
    if re.search(
        r"(?i)(?:[a-z]:[\\/]+users[\\/]+[^%\s\\/]+|/(?:home|workspace|Users)/[^/\s]+/|-----BEGIN [A-Z ]*PRIVATE KEY-----|\bgh[pousr]_[a-zA-Z0-9]{32,})",
        text,
    ):
        errors.append(f"Review path or credential in {name}")
    if item.suffix == ".py":
        tree = ast.parse(text, filename=name)
        for node in ast.walk(tree):
            if isinstance(node, ast.Name) and re.search(r"[äöüß]", node.id, re.I):
                errors.append(f"Review identifier at {name}:{node.lineno}")
            if isinstance(
                node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Module)
            ):
                doc = ast.get_docstring(node) or ""
                if re.search(
                    r"\b(?:wird|durch|müssen|dateien|prüfen|einstellungen|benutzer)\b",
                    doc,
                    re.I,
                ):
                    errors.append(f"Review docstring in {name}")
    if item.suffix == ".json":
        json.loads(text)
    if item.parent.name == "workflows":
        for action in re.findall(r"uses:\s*(\S+)", text):
            if not re.fullmatch(r"[\w./-]+@[0-9a-f]{40}", action):
                errors.append(f"Pin {action} to a full commit")
for name in sorted(expected ^ found):
    errors.append(f"Check source manifest entry {name}")
settings = json.loads(
    (ROOT / "qwen4-stack/suite-settings.example.json").read_text("utf8")
)
for key in (
    "language",
    "ui_language",
    "source_language",
    "code_language",
    "api_language",
    "mcp_language",
    "ai_language",
    "cli_language",
):
    if settings.get(key) != "en":
        errors.append(f"Expected English default for {key}")
messages = json.loads((ROOT / "suite_locales.json").read_text("utf8"))
for key, values in messages.items():
    if any(not values.get(code, "").strip() for code in ("de", "tr", "ar")):
        errors.append(f"Translation missing for {key}")
if errors:
    sys.exit("\n".join(errors))
print(
    f"{len(found)} source files checked, {len(messages)} desktop messages with three translations"
)
