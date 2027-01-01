"""AI Suite integration layer (2026-12-22).

Unifies the prepared modules without GPU work, downloads, deletion or
disturbing a running quantization:
- suite-portable-installer-2026-12-22.py  (discovery/install plan/updates)
- suite-self-maintenance-2026-12-22.py    (self-maintenance rules)
- jarvis-automation-workers-2026-12-22.py (Jarvis popup + manual workers)
- feed-prep-2026-12-22.py                 (feed presets, MOSS B2, Skydive)
- preset-system-2026-12-22.py             (120 presets, rollback)

English source language. Dry-run by default; every executing action needs
explicit confirmation and respects the GPU lock.
"""

import argparse
import importlib.util
import json
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
MODULES = {
    "portable": "suite-portable-installer-2026-12-22.py",
    "maintenance": "suite-self-maintenance-2026-12-22.py",
    "jarvis": "jarvis-automation-workers-2026-12-22.py",
    "feed": "feed-prep-2026-12-22.py",
    "presets": "preset-system-2026-12-22.py",
}
GPU_LOCK = HERE / "gpu-lock.json"

# Media categories: Realistic and Animation are separate and not Adult;
# Manga is not Adult; Hentai and BDSM belong to Adult. Categories live in
# Obsidian / learning / automation / reports, not as a media block.
MEDIA_CATEGORIES = {
    "realistic": {"adult": False},
    "animation": {"adult": False},
    "manga": {"adult": False},
    "adult": {"adult": True, "contains": ["hentai", "bdsm"]},
}
# ArtCraft and Blender are mentioned inside the media areas, never as
# separate blocks. Voice cloning = character from voice material (one item).
MEDIA_STUDIO = {
    "image": ["ComfyUI MOSS/Jib B2", "Krea2 Moody", "ArtCraft PhotoCraft/LightCraft"],
    "character": ["tags", "sliders 0-30", "countries", "age 18-99", "3D creator"],
    "video_animation": ["Wan", "FramePack", "ArtCraft FilmCraft/AniCraft"],
    "model_3d_textures": [
        "Blender 5.3 MPFB",
        "ArtCraft TextureCraft/MaterialCraft/SolidCraft",
    ],
    "audio_voice": [
        "ArtCraft SoundCraft",
        "voice cloning / character from voice material",
    ],
    "documents": [
        "ArtCraft WordCraft/DeckCraft/GridCraft/NoteCraft/MailCraft/PdfCraft",
        "book",
        "EPUB",
        "PDF",
    ],
}


def load_module(name):
    path = HERE / MODULES[name]
    if not path.exists():
        return None
    spec = importlib.util.spec_from_file_location(f"suite_{name}", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def gpu_locked():
    from suite_guard import read_gpu_lock

    return read_gpu_lock(GPU_LOCK)["active"]


def actions():
    """UI/CLI/MCP/API parity registry for the integrated modules."""
    return [
        {"id": "portable.discover", "module": "portable", "safety": "read"},
        {"id": "portable.install_missing", "module": "portable", "safety": "confirm"},
        {"id": "portable.check_updates", "module": "portable", "safety": "read"},
        {"id": "portable.apply_config", "module": "portable", "safety": "confirm"},
        {"id": "maintenance.plan", "module": "maintenance", "safety": "read"},
        {"id": "maintenance.add_model", "module": "maintenance", "safety": "confirm"},
        {"id": "jarvis.snapshot", "module": "jarvis", "safety": "read"},
        {"id": "jarvis.intent", "module": "jarvis", "safety": "confirm"},
        {"id": "automation.plan_worker", "module": "jarvis", "safety": "read"},
        {
            "id": "automation.run_worker",
            "module": "jarvis",
            "safety": "confirm+gpu_lock",
        },
        {"id": "feed.presets", "module": "feed", "safety": "read"},
        {"id": "presets.choose", "module": "presets", "safety": "read"},
        {"id": "presets.rollback", "module": "presets", "safety": "read"},
    ]


def status():
    loaded = {}
    for name in MODULES:
        try:
            loaded[name] = load_module(name) is not None
        except Exception as exc:  # keep integration usable if one module breaks
            loaded[name] = f"error: {type(exc).__name__}"
    return {
        "modules": loaded,
        "actions": len(actions()),
        "gpu_locked": gpu_locked(),
        "media_studio": MEDIA_STUDIO,
        "media_categories": MEDIA_CATEGORIES,
        "rules": [
            "dry-run default, confirmation before execution",
            "GPU lock blocks NVIDIA workers, never disturb quantization",
            "presets are never deleted, only loading selection changes",
            "Obsidian QwenArchiv is mandatory for the Suite",
            "paid Civitai content excluded, token never shown",
        ],
    }


def self_test():
    checks = []
    state = status()
    checks.append(
        ("all modules load", all(v is True for v in state["modules"].values()))
    )
    checks.append(("actions registered", state["actions"] >= 13))
    presets = load_module("presets")
    _rollback_fn = getattr(presets, "rollback", None) or getattr(
        presets, "rollback_preset", None
    )
    checks.append(
        (
            "preset rollback",
            bool(_rollback_fn) and _rollback_fn("qwen4::dflash2") == "qwen4::baseline",
        )
    )
    jarvis = load_module("jarvis")
    checks.append(("jarvis workers", len(jarvis.WORKER_SPECS) == 12))
    checks.append(
        (
            "adult categories",
            MEDIA_CATEGORIES["adult"]["contains"] == ["hentai", "bdsm"]
            and not MEDIA_CATEGORIES["manga"]["adult"]
            and not MEDIA_CATEGORIES["realistic"]["adult"]
            and not MEDIA_CATEGORIES["animation"]["adult"],
        )
    )
    failed = [name for name, ok in checks if not ok]
    return {"checks": len(checks), "failed": failed, "ok": not failed}


def main(argv=None):
    parser = argparse.ArgumentParser(description="AI Suite integration layer")
    parser.add_argument(
        "command",
        choices=["status", "actions", "self-test"],
        nargs="?",
        default="status",
    )
    args = parser.parse_args(argv)
    result = {"status": status, "actions": actions, "self-test": self_test}[
        args.command
    ]()
    print(json.dumps(result, indent=2, ensure_ascii=False, default=str))
    return 0 if result.get("ok", True) else 1


if __name__ == "__main__":
    raise SystemExit(main())
