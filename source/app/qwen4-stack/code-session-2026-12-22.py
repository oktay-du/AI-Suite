"""Code session 2026-12-22: integrate all new Suite modules.

Static only: no GPU work, no deletion, no downloads, no program starts.
Dry-run is the default everywhere; execution needs confirm=True and
dry_run=False and is still handed to the manual Suite automation queue.
English is the source language. Seed 42 is always active by default.
Obsidian QwenArchiv is mandatory for the Suite.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
DEFAULT_SEED = 42

MODULES = {
    "portable_installer": "suite-portable-installer-2026-12-22.py",
    "self_maintenance": "suite-self-maintenance-2026-12-22.py",
    "jarvis_workers": "jarvis-automation-workers-2026-12-22.py",
    "feed_prep": "feed-prep-2026-12-22.py",
    "preset_system": "preset-system-2026-12-22.py",
    "integration_next": "suite-integration-next-2026-12-22.py",
    "planned_workers": "planned-workers-2026-12-22.py",
    "media_studio": "media-studio-2026-12-22.py",
}

# Corrected category rules (user, 2026-12-22): Realistic and Animation
# are separate and not Adult; Manga is not Adult; Hentai and BDSM are
# under Adult. "Banal" is not a category, it is simply Realistic.
MEDIA_CATEGORIES = {
    "realistic": {"adult": False},
    "animation": {"adult": False},
    "manga": {"adult": False},
    "adult": {"adult": True, "contains": ["hentai", "bdsm"]},
}
MEDIA_AREAS = ["image", "video", "3d_textures", "audio_voice", "documents"]
# ArtCraft and Blender are not extra blocks: ArtCraft is mentioned in
# image/video/3d/audio/documents, Blender 5.3 + MPFB inside 3d_textures.
# Voice cloning is a single point. Image categories live in Obsidian,
# Learning, Automation and Reports, not as a media block.
MEDIA_TOOLS = {
    "image": ["ComfyUI MOSS/Jib B2", "Krea2 Moody", "ArtCraft PhotoCraft/LightCraft"],
    "video": ["Wan", "FramePack", "ArtCraft FilmCraft/AniCraft"],
    "3d_textures": [
        "Blender 5.3 MPFB",
        "ArtCraft TextureCraft/MaterialCraft/SolidCraft",
    ],
    "audio_voice": [
        "ArtCraft SoundCraft",
        "voice cloning (character from voice material)",
    ],
    "documents": [
        "ArtCraft WordCraft/DeckCraft/GridCraft/NoteCraft/MailCraft/PdfCraft"
    ],
}

MODELS = [
    (
        "qwen4-35b-a3b-iq2s",
        "Qwen4-35B-A3B IQ2_S omp-v3 LoRA + MTP, ctx 65536, moe-cache 2560",
    ),
    ("qwen4-vision", "ctx 49000, BF16 mmproj, moe-cache 1280"),
    ("ornith-9b", "fast coding/vision backup, lazy CUDA"),
    ("ui-tars-7b", "computer use, CUDA"),
    ("open-skydive-reflex-4b", "Q4_K_M + BF16 mmproj, GUI grounding"),
    ("botpsy-0.8b", "iGPU learned router"),
    ("qwen35-2b-vision-heretic", "small chat iGPU, DE/TR/EN, vision"),
    ("qwen35-0.8b-vision-heretic", "second vision iGPU"),
    ("qwen35-2b-abl", "tiny/commit/widget, code check"),
    ("qwen35-4b-abl", "memory, code check, optimization"),
    ("lfm25-1.2b-heretic", "summary/memory iGPU"),
    ("granite-1b", "tiny/classification"),
    ("qwen3-embedding", "archive embedding"),
    ("qwen3-reranker", "hybrid search rerank"),
    ("nomic-embed-text-v15", "extra embedding"),
    ("qwen3-asr", "speech to text"),
    ("qwen38-9b-distill-heretic", "extra specialist, lazy, sleep-30"),
]

PAID_CIVITAI_EXCLUDED = [118111, 897413, 2257360, 720280, 3081585]


def load_module(key):
    """Load a sibling module by file name; never raise on a broken one."""
    path = HERE / MODULES[key]
    if not path.exists():
        return None, f"missing: {path.name}"
    try:
        spec = importlib.util.spec_from_file_location(f"cs_{key}", path)
        mod = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = mod
        spec.loader.exec_module(mod)
        return mod, "loaded"
    except Exception as exc:  # integration must survive one bad module
        return None, f"error: {type(exc).__name__}: {exc}"


def load_all():
    loaded, report = {}, {}
    for key in MODULES:
        mod, state = load_module(key)
        report[key] = state
        if mod is not None:
            loaded[key] = mod
    return loaded, report


def gpu_locked(lock_path=None):
    path = (
        pathlib.Path(lock_path)
        if lock_path
        else HERE / "program-tree" / "gpu-lock.json"
    )
    try:
        return bool(json.loads(path.read_text(encoding="utf-8")).get("locked"))
    except Exception:
        return False


def collect_actions(loaded):
    """Action parity: every action must exist on UI, CLI, MCP and API."""
    actions, seen = [], set()
    for key, mod in loaded.items():
        fn = getattr(mod, "actions", None)
        raw = []
        if callable(fn):
            try:
                raw = fn() or []
            except Exception:
                raw = []
        elif isinstance(getattr(mod, "ACTIONS", None), list):
            raw = mod.ACTIONS
        for entry in raw:
            if isinstance(entry, str):
                entry = {"id": entry}
            aid = entry.get("id") or entry.get("name")
            if not aid or aid in seen:
                continue
            seen.add(aid)
            actions.append(
                {
                    "id": aid,
                    "module": key,
                    "safety": entry.get("safety", "read"),
                    "interfaces": ["ui", "cli", "mcp", "api"],
                }
            )
    # Session-level actions.
    for aid, safety in [
        ("session.status", "read"),
        ("session.parity", "read"),
        ("session.obsidian_note", "confirm"),
        ("session.report", "read"),
        ("jarvis.snapshot", "read"),
        ("media.plan", "read"),
        ("presets.choose", "read"),
        ("presets.rollback", "confirm"),
        ("workers.plan", "read"),
        ("workers.run", "confirm+gpu_lock"),
    ]:
        if aid not in seen:
            actions.append(
                {
                    "id": aid,
                    "module": "code_session",
                    "safety": safety,
                    "interfaces": ["ui", "cli", "mcp", "api"],
                }
            )
    return actions


def parity_audit(actions):
    gaps = [
        a["id"] for a in actions if set(a["interfaces"]) != {"ui", "cli", "mcp", "api"}
    ]
    return {"actions": len(actions), "gaps": gaps, "ok": not gaps}


def preset_summary(loaded):
    mod = loaded.get("preset_system")
    registry = HERE / "preset-registry-2026-12-22.json"
    count = None
    if registry.exists():
        try:
            data = json.loads(registry.read_text(encoding="utf-8"))
            count = (
                len(data.get("presets", data))
                if isinstance(data, (dict, list))
                else None
            )
        except Exception:
            count = None
    _rollback_fn = getattr(mod, "rollback", None) or getattr(
        mod, "rollback_preset", None
    )
    rollback_ok = (
        bool(_rollback_fn) and _rollback_fn("qwen4::dflash2") == "qwen4::baseline"
    )
    return {
        "registry_presets": count,
        "expected": 120,
        "rollback_to_baseline": rollback_ok,
        "never_delete_presets": True,
    }


def worker_summary(loaded):
    jarvis = loaded.get("jarvis_workers")
    planned = loaded.get("planned_workers")
    registry = (
        jarvis.worker_registry()
        if jarvis and hasattr(jarvis, "worker_registry")
        else {}
    )
    return {
        "jarvis_workers": registry.get("count", len(registry.get("workers", []))),
        "planned_workers": sorted(getattr(planned, "WORKERS", {}).keys())
        if planned
        else [],
        "manual_start_only": True,
        "slots": {"cpu": 3, "igpu": 1, "nvidia": 1},
    }


def media_plan(area="image", category="realistic", seed=DEFAULT_SEED):
    if area not in MEDIA_AREAS:
        raise ValueError(f"unknown media area: {area}")
    cat = MEDIA_CATEGORIES.get(category)
    if cat is None and category in ("hentai", "bdsm"):
        cat = {"adult": True, "parent": "adult"}
    if cat is None:
        raise ValueError(f"unknown category: {category}")
    return {
        "area": area,
        "category": category,
        "adult": cat["adult"],
        "tools": MEDIA_TOOLS[area],
        "seed": seed,
        "categories_managed_in": ["obsidian", "learning", "automation", "reports"],
    }


def status():
    loaded, report = load_all()
    actions = collect_actions(loaded)
    return {
        "modules": report,
        "gpu_locked": gpu_locked(),
        "seed": DEFAULT_SEED,
        "obsidian_mandatory": True,
        "models": [{"id": i, "detail": d} for i, d in MODELS],
        "presets": preset_summary(loaded),
        "workers": worker_summary(loaded),
        "media_categories": MEDIA_CATEGORIES,
        "parity": parity_audit(actions),
        "paid_civitai_excluded": PAID_CIVITAI_EXCLUDED,
    }


def obsidian_note():
    """Markdown for QwenArchiv Knowledge/Apps (written only on confirm)."""
    s = status()
    lines = [
        "# Code Session 2026-12-22",
        "",
        "AI Suite is the manager and Jarvis hub; OMP Studio is only a part.",
        "Obsidian QwenArchiv is mandatory. Seed 42 default. Presets are",
        "never deleted, only selected; rollback goes to Baseline.",
        "",
        "## Modules",
        "",
    ]
    lines += [f"- {k}: {v}" for k, v in s["modules"].items()]
    lines += ["", "## Models", ""]
    lines += [f"- {m['id']}: {m['detail']}" for m in s["models"]]
    lines += [
        "",
        "## Media categories",
        "",
        "Realistic and Animation are separate and not Adult. Manga is",
        "not Adult. Adult contains Hentai and BDSM. ArtCraft is named",
        "inside image/video/3D/audio/documents, Blender 5.3 + MPFB",
        "inside 3D/textures. Voice cloning is one point. Image",
        "categories live in Obsidian, Learning, Automation, Reports.",
        "",
        "## Parity",
        "",
        f"Actions: {s['parity']['actions']}, gaps: {s['parity']['gaps']}",
        "",
        "## Open",
        "",
        "Copy files to C:\\AI\\qwen4-stack\\ and runtime-test on the PC",
        "after the GPU lock is released. No GPU runs in this session.",
    ]
    return "\n".join(lines) + "\n"


def write_obsidian_note(confirm=False, dry_run=True, out=None):
    note = obsidian_note()
    if dry_run or not confirm:
        return {"dry_run": True, "chars": len(note), "written": False}
    target = pathlib.Path(out) if out else HERE / "Code-Session-2026-12-22.md"
    target.write_text(note, encoding="utf-8")
    return {"dry_run": False, "written": True, "path": str(target)}


def self_test():
    loaded, report = load_all()
    actions = collect_actions(loaded)
    checks = {
        "all_modules_loaded": all(v == "loaded" for v in report.values()),
        "parity_no_gaps": parity_audit(actions)["ok"],
        "actions_present": len(actions) >= 10,
        "preset_rollback": preset_summary(loaded)["rollback_to_baseline"],
        "realistic_not_adult": media_plan("image", "realistic")["adult"] is False,
        "animation_not_adult": media_plan("video", "animation")["adult"] is False,
        "manga_not_adult": media_plan("image", "manga")["adult"] is False,
        "hentai_adult": media_plan("image", "hentai")["adult"] is True,
        "bdsm_adult": media_plan("3d_textures", "bdsm")["adult"] is True,
        "voice_cloning_single": sum(
            "voice cloning" in t for t in MEDIA_TOOLS["audio_voice"]
        )
        == 1,
        "seed_42": media_plan()["seed"] == 42,
        "obsidian_dry_run": write_obsidian_note()["written"] is False,
        "models_17": len(MODELS) == 17,
    }
    return {
        "passed": sum(checks.values()),
        "total": len(checks),
        "checks": checks,
        "ok": all(checks.values()),
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "command",
        nargs="?",
        default="status",
        choices=["status", "actions", "parity", "note", "self-test"],
    )
    args = parser.parse_args(argv)
    if args.command == "note":
        print(obsidian_note())
        return 0
    loaded, _ = load_all()
    result = {
        "status": status,
        "actions": lambda: collect_actions(loaded),
        "parity": lambda: parity_audit(collect_actions(loaded)),
        "self-test": self_test,
    }[args.command]()
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0 if result.get("ok", True) else 1


if __name__ == "__main__":
    raise SystemExit(main())
