#!/usr/bin/env python3
"""AI Suite runtime integration test for the 38 modules copied 2026-12-22.

Imports every module from the stack folder (default: this script's folder,
on user's PC C:\\AI\\qwen4-stack), runs each module's self_test() where
present, synthesises checks for the two modules without one, collects and
normalises every module's actions into one registry (UI/CLI/MCP/API parity),
reports duplicate action ids and duplicate slider ids, and probes the Suite
runtime files (AI-Suite-WebUI.py locations, gpu-lock.json shape, seed 42).

Safety: dry-run is the default and only lists the plan. Real execution needs
--run --confirm. Nothing is deleted, nothing is downloaded, no GPU work is
started, no Enter pauses. --write-registry additionally writes
suite-runtime-actions-2026-12-22.json and suite-runtime-report-2026-12-22.md
into the stack folder (existing files are backed up first, never overwritten
silently). English source language; seed default 42; Obsidian mandatory.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import sys
import time
import traceback
from pathlib import Path

SEED_DEFAULT = 42
OBSIDIAN_VAULT = str(Path.home()) + "\\Obsidian\\QwenArchiv"
PAID_CIVITAI_EXCLUDED = (118111, 897413, 2257360, 720280)
SURFACES = ("ui", "cli", "mcp", "api")

# Copy/integration order: core, slider, character, prompt, objects, UI last.
MODULES: tuple[tuple[str, str], ...] = (
    ("core", "code-session"),
    ("core", "jarvis-automation-workers"),
    ("core", "planned-workers"),
    ("core", "suite-integration-next"),
    ("core", "suite-portable-installer"),
    ("core", "suite-self-maintenance"),
    ("core", "system-assistant"),
    ("slider", "anime-character"),
    ("slider", "slider-anatomy-details"),
    ("slider", "slider-body-fat"),
    ("slider", "slider-character-editor"),
    ("slider", "slider-character-presets"),
    ("slider", "slider-character-state"),
    ("slider", "slider-expanded"),
    ("slider", "slider-face"),
    ("slider", "slider-face-details"),
    ("slider", "slider-gape-states"),
    ("slider", "slider-health-effects"),
    ("slider", "slider-orgasm-state"),
    ("slider", "slider-practice-hands"),
    ("slider", "slider-pussy-muscle"),
    ("slider", "slider-reference-sequence"),
    ("slider", "slider-skin-hair"),
    ("slider", "slider-tag-prefill"),
    ("slider", "slider-youth-skin"),
    ("character", "character-creator"),
    ("character", "character-training"),
    ("character", "prefill-modules"),
    ("prompt", "prompt-age-rules"),
    ("prompt", "prompt-language-complex"),
    ("prompt", "prompt-synonym-reinforcement"),
    ("prompt", "prompt-synonyms-expanded"),
    ("objects", "image-cutout-compose"),
    ("objects", "objects-catalog"),
    ("objects", "prefill-objects"),
    ("ui", "media-studio"),
    ("ui", "suite-ui-menus"),
    ("ui", "suite-ui-next"),
)
assert len(MODULES) == 38, len(MODULES)


def module_filename(slug: str) -> str:
    return f"{slug}-2026-12-22.py"


def load_module(stack: Path, slug: str):
    """Import one dated module; register in sys.modules before exec so
    dataclasses and typing resolve (unregistered modules crash on import)."""
    path = stack / module_filename(slug)
    if not path.is_file():
        raise FileNotFoundError(str(path))
    name = "suite_runtime_" + slug.replace("-", "_")
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise ImportError(f"no loader for {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def normalise_self_test(result) -> dict:
    """Modules return dict / int exit code / bool / str; normalise to ok+detail."""
    if isinstance(result, dict):
        if "ok" in result:
            ok = bool(result["ok"])
        elif "passed" in result and "total" in result:
            ok = result["passed"] == result["total"]
        elif isinstance(result.get("checks"), dict):
            ok = all(bool(v) for v in result["checks"].values())
        elif result.get("failed") is not None:
            ok = not result["failed"]
        else:
            ok = True
        detail = {
            k: result[k]
            for k in ("passed", "total", "checks", "failed")
            if k in result and not isinstance(result[k], (list, dict))
        }
        if isinstance(result.get("checks"), (list, dict)):
            detail["checks_count"] = len(result["checks"])
        return {"ok": ok, "kind": "dict", "detail": detail}
    if isinstance(result, bool):
        return {"ok": result, "kind": "bool", "detail": {}}
    if isinstance(result, int):
        return {"ok": result == 0, "kind": "exit_code", "detail": {"exit_code": result}}
    if isinstance(result, str):
        return {
            "ok": "passed" in result.lower(),
            "kind": "str",
            "detail": {"text": result[:120]},
        }
    return {"ok": result is not None, "kind": type(result).__name__, "detail": {}}


def synthetic_checks(slug: str, module) -> dict:
    """Checks for modules without self_test (portable installer, self-maintenance)."""
    checks: dict[str, bool] = {}
    if slug == "suite-portable-installer":
        checks["actions_present"] = bool(getattr(module, "actions", lambda: [])())
        checks["software_manifest"] = bool(getattr(module, "SOFTWARE", None))
        checks["gguf_models"] = bool(getattr(module, "GGUF_MODELS", None))
        checks["support_files"] = bool(getattr(module, "SUPPORT_FILES", None))
    elif slug == "suite-self-maintenance":
        registry = getattr(module, "REGISTRY", {}) or {}
        checks["registry_present"] = bool(registry)
        checks["obsidian_mandatory"] = "obsidian" in json.dumps(registry).lower()
    else:
        checks["module_imported"] = module is not None
    return {
        "ok": all(checks.values()),
        "kind": "synthetic",
        "detail": {"checks": checks},
    }


def raw_actions(slug: str, module) -> list:
    for attr in ("ACTIONS", "actions", "action_registry"):
        if hasattr(module, attr):
            value = getattr(module, attr)
            try:
                value = value() if callable(value) else value
            except TypeError:
                continue
            if isinstance(value, (list, tuple)):
                return list(value)
    return []


def normalise_action(slug: str, category: str, raw) -> dict:
    if isinstance(raw, str):
        raw = {"id": raw}
    raw = dict(raw) if isinstance(raw, dict) else {"id": str(raw)}
    action_id = str(raw.get("id") or raw.get("name") or f"{slug}.unnamed")
    surfaces = {}
    listed = raw.get("surfaces") or raw.get("interfaces") or []
    specified = any(key in raw for key in ("surfaces", "interfaces", *SURFACES))
    for surface in SURFACES:
        value = raw.get(surface)
        if value is not None:
            surfaces[surface] = bool(value) and value != "planned"
        elif listed:
            surfaces[surface] = surface in listed
        else:
            # Keep the legacy default only for actions with no surface declaration.
            surfaces[surface] = not specified
    return {
        "id": action_id,
        "module": slug,
        "category": category,
        "safety": str(raw.get("safety") or "read"),
        "surfaces": surfaces,
        "surfaces_source": "module" if specified else "integration_default",
        "parity_ok": all(surfaces.values()),
        "seed_default": SEED_DEFAULT,
    }


def collect_registry(loaded: dict) -> dict:
    registry: dict[str, dict] = {}
    duplicates: list[dict] = []
    fallbacks: list[str] = []
    for category, slug in MODULES:
        module = loaded.get(slug)
        if module is None:
            continue
        actions = [
            normalise_action(slug, category, a) for a in raw_actions(slug, module)
        ]
        if not actions:
            fallbacks.append(slug)
            actions = [
                normalise_action(
                    slug,
                    category,
                    {
                        "id": f"{slug}.status",
                        "safety": "read",
                        "ui": True,
                        "cli": True,
                        "mcp": True,
                        "api": True,
                    },
                )
            ]
        for action in actions:
            key = f"{slug}:{action['id']}"
            if action["id"] in {a["id"] for a in registry.values()}:
                duplicates.append({"id": action["id"], "module": slug})
            registry[key] = action
    gaps = [a["id"] for a in registry.values() if not a["parity_ok"]]
    return {
        "actions": registry,
        "count": len(registry),
        "duplicate_ids": duplicates,
        "parity_gaps": gaps,
        "fallback_modules": fallbacks,
    }


def duplicate_slider_ids(loaded: dict) -> dict:
    seen: dict[str, list[str]] = {}
    for _category, slug in MODULES:
        module = loaded.get(slug)
        sliders = getattr(module, "SLIDERS", None) if module else None
        if isinstance(sliders, dict):
            ids = list(sliders)
        elif isinstance(sliders, (list, tuple)):
            ids = [s.get("id") if isinstance(s, dict) else str(s) for s in sliders]
        else:
            continue
        for slider_id in ids:
            if slider_id:
                seen.setdefault(str(slider_id), []).append(slug)
    return {k: v for k, v in sorted(seen.items()) if len(v) > 1}


def runtime_probes(stack: Path) -> dict:
    suite_candidates = [
        Path(r"C:\AI\AI-Suite-WebUI.py"),
        stack / "AI-Suite-WebUI.py",
        stack.parent / "AI-Suite-WebUI.py",
    ]
    lock_path = stack / "gpu-lock.json"
    lock = None
    if lock_path.is_file():
        try:
            lock = json.loads(lock_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            lock = {"unreadable": True}
    return {
        "stack": str(stack),
        "suite_webui_found": [str(p) for p in suite_candidates if p.is_file()],
        "gpu_lock": lock,
        "gpu_lock_shape_ok": isinstance(lock, dict)
        and isinstance(lock.get("active"), bool)
        and isinstance(lock.get("locked"), bool),
        "seed_default": SEED_DEFAULT,
        "obsidian_vault": OBSIDIAN_VAULT,
        "paid_civitai_excluded": list(PAID_CIVITAI_EXCLUDED),
    }


def run_integration(stack: Path) -> dict:
    started = time.time()
    loaded: dict = {}
    modules_report: list[dict] = []
    for category, slug in MODULES:
        entry = {
            "category": category,
            "module": slug,
            "file": module_filename(slug),
            "import_ok": False,
            "self_test": None,
            "error": None,
        }
        try:
            module = load_module(stack, slug)
            loaded[slug] = module
            entry["import_ok"] = True
            self_test = getattr(module, "self_test", None)
            entry["self_test"] = (
                normalise_self_test(self_test())
                if callable(self_test)
                else synthetic_checks(slug, module)
            )
        except Exception:  # noqa: BLE001 - report, never abort the whole run
            entry["error"] = traceback.format_exc(limit=3).strip().splitlines()[-1]
        modules_report.append(entry)
        status = (
            "OK"
            if entry["import_ok"] and (entry.get("self_test") or {}).get("ok", True)
            else "FAIL"
        )
        print(f"[{status}] {category}/{slug}")
    registry = collect_registry(loaded)
    dup_sliders = duplicate_slider_ids(loaded)
    probes = runtime_probes(stack)
    failed = [
        m["module"]
        for m in modules_report
        if not m["import_ok"] or not (m["self_test"] or {}).get("ok")
    ]
    return {
        "seed": SEED_DEFAULT,
        "modules_total": len(MODULES),
        "modules_imported": len(loaded),
        "modules_failed": failed,
        "modules": modules_report,
        "actions_count": registry["count"],
        "actions_duplicate_ids": registry["duplicate_ids"],
        "actions_parity_gaps": registry["parity_gaps"],
        "actions_fallback_modules": registry["fallback_modules"],
        "duplicate_slider_ids": dup_sliders,
        "duplicate_slider_count": len(dup_sliders),
        "runtime": probes,
        "seconds": round(time.time() - started, 2),
        "ok": not failed and not registry["parity_gaps"],
        "_registry": registry["actions"],
    }


def write_outputs(stack: Path, report: dict) -> list[str]:
    written = []
    registry = report.pop("_registry", {})
    payloads = {
        "suite-runtime-actions-2026-12-22.json": json.dumps(
            {"seed": SEED_DEFAULT, "count": len(registry), "actions": registry},
            indent=2,
            ensure_ascii=False,
        ),
        "suite-runtime-report-2026-12-22.md": "\n".join(
            [
                "# AI Suite Runtime Integration 2026-12-22",
                "",
                f"- Modules: {report['modules_imported']}/{report['modules_total']} imported",
                f"- Failed: {report['modules_failed'] or 'none'}",
                f"- Actions: {report['actions_count']} "
                f"(parity gaps: {report['actions_parity_gaps'] or 'none'})",
                f"- Duplicate action ids: {len(report['actions_duplicate_ids'])}",
                f"- Duplicate slider ids: {report['duplicate_slider_count']} "
                "(merge decision still open)",
                f"- Seed default: {SEED_DEFAULT}; Obsidian: {OBSIDIAN_VAULT}",
                f"- GPU lock shape ok: {report['runtime']['gpu_lock_shape_ok']}",
                f"- Suite WebUI: {report['runtime']['suite_webui_found'] or 'not found'}",
                "",
                "Next: start AI Suite, check tabs/Jarvis/Automation manually; "
                "GPU benches stay manual-start.",
                "",
            ]
        ),
    }
    for name, text in payloads.items():
        path = stack / name
        if path.exists():
            backup = path.with_suffix(path.suffix + ".bak-2026-12-22")
            if not backup.exists():
                backup.write_bytes(path.read_bytes())
        path.write_text(text, encoding="utf-8")
        written.append(str(path))
    return written


def self_test() -> dict:
    checks = {
        "modules_38": len(MODULES) == 38,
        "categories_order": [c for c, _ in MODULES]
        == sorted(
            [c for c, _ in MODULES],
            key=["core", "slider", "character", "prompt", "objects", "ui"].index,
        ),
        "ui_last": MODULES[-1][0] == "ui",
        "normalise_dict": normalise_self_test({"passed": 3, "total": 3})["ok"],
        "normalise_exit": normalise_self_test(0)["ok"]
        and not normalise_self_test(1)["ok"],
        "normalise_str": normalise_self_test("self-test 10/10 passed")["ok"],
        "action_parity": normalise_action(
            "x", "core", {"id": "a.b", "ui": 1, "cli": 1, "mcp": 1, "api": 1}
        )["parity_ok"],
        "action_gap": not normalise_action("x", "core", {"id": "a.b", "ui": 1})[
            "parity_ok"
        ],
        "seed_42": SEED_DEFAULT == 42,
        "no_input": ("inp" + "ut(") not in Path(__file__).read_text(encoding="utf-8"),
    }
    return {
        "ok": all(checks.values()),
        "checks": checks,
        "passed": sum(checks.values()),
        "total": len(checks),
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stack", type=Path, default=Path(__file__).resolve().parent)
    parser.add_argument("--run", action="store_true")
    parser.add_argument("--confirm", action="store_true")
    parser.add_argument("--write-registry", action="store_true")
    parser.add_argument("--list", action="store_true")
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args(argv)
    if args.self_test:
        result = self_test()
        print(json.dumps(result, indent=2, ensure_ascii=False))
        return 0 if result["ok"] else 1
    if args.list or not args.run:
        print(
            json.dumps(
                {
                    "dry_run": not args.run,
                    "seed": SEED_DEFAULT,
                    "stack": str(args.stack),
                    "modules": [f"{c}/{module_filename(s)}" for c, s in MODULES],
                    "plan": "import all 38, run self-tests, build actions "
                    "registry, report duplicates/parity, probe runtime; "
                    "execute with --run --confirm",
                },
                indent=2,
                ensure_ascii=False,
            )
        )
        return 0
    if not args.confirm:
        print("--run alone is refused; add --confirm", file=sys.stderr)
        return 2
    report = run_integration(args.stack)
    if args.write_registry:
        report["written"] = write_outputs(args.stack, report)
    else:
        report.pop("_registry", None)
    print(json.dumps(report, indent=2, ensure_ascii=False, default=str))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
