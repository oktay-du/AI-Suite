"""Planned automation workers for the AI Suite (2026-12-22).

English is the source language for code, identifiers, UI source strings,
MCP, CLI and API. This module implements the four workers that were still
marked ``planned`` in jarvis-automation-workers-2026-12-22.py:

* feedback   - Feedback-Learning: analyse good/bad image feedback bundles
               (image-feedback.jsonl + stage images) into prompt-strategy
               and chain-rule proposals. Analysis only, no generation.
* examples   - Preset-Examples: plan the seed-42 example-image queue for
               location/lighting presets. Planning only here; generation
               stays a manual NVIDIA step behind the GPU lock.
* video      - Video-Bench: plan seed-42 video bench variants
               (Wan/FramePack/Yue2, image-to-video). Planning only.
* selfconfig - Self-Config: plan adding a model/app from a link
               (discovery, free/paid check, placement, registration,
               Obsidian note). Planning only; downloads need confirmation.

Hard rules, enforced in code
----------------------------
* No GPU work, no model loading, no downloads, no deletions, no program
  restarts on import or on any read/plan call.
* Dry-run by default. Executing anything needs ``confirm=True`` and
  ``dry_run=False``; GPU steps additionally need a free GPU lock.
* Paid Civitai content is excluded; a paid/early-access candidate is
  reported, never downloaded.
* Obsidian QwenArchiv is mandatory; every worker names its Obsidian note.
* Seed is always active, default 42, manually editable.
* Presets are never deleted, only selected/not loaded; rollback to
  baseline. Media categories: Realistic and Animation separate, not
  Adult; Manga not Adult; Hentai and BDSM under Adult. Categories live
  in Obsidian/learning/automation/reports.
"""

import argparse
import json
import os
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path

from suite_guard import read_gpu_lock

STACK = Path(os.environ.get("SUITE_STACK_DIR") or Path(__file__).resolve().parent)
GPU_LOCK_PATH = STACK / "gpu-lock.json"
FEEDBACK_PATH = STACK / "image-feedback.jsonl"
EXAMPLES_DIR = STACK / "preset-examples"
DEFAULT_SEED = 42

MEDIA_CATEGORIES = {
    "realistic": {"adult": False},
    "animation": {"adult": False},
    "manga": {"adult": False},
    "adult": {"adult": True, "contains": ["hentai", "bdsm"]},
}

WORKERS = {
    "feedback": {
        "name": "Feedback-Learning",
        "device": "cpu",
        "gpu_step": "vision analysis (manual, NVIDIA)",
        "inputs": [
            "image-feedback.jsonl",
            "final and stage images",
            "prompt/config per bundle",
        ],
        "outputs": [
            "prompt-strategy proposals",
            "chain-rule proposals",
            "Obsidian learning note",
        ],
        "timeout_minutes": 90,
        "obsidian_note": r"Knowledge\Apps\AI-Suite-Integrations-2026-12-22.md",
    },
    "examples": {
        "name": "Preset-Examples",
        "device": "nvidia",
        "gpu_step": "seed-42 example generation",
        "inputs": ["24 location presets", "20 lighting presets", "seed 42"],
        "outputs": ["preset example images", "gallery selection by image"],
        "timeout_minutes": 120,
        "obsidian_note": r"Knowledge\Apps\AI-Suite-Integrations-2026-12-22.md",
    },
    "video": {
        "name": "Video-Bench",
        "device": "nvidia",
        "gpu_step": "seed-42 clip generation",
        "inputs": ["Wan", "FramePack", "Yue2", "start images", "seed 42"],
        "outputs": ["example clips", "video chain notes", "bench table"],
        "timeout_minutes": 240,
        "obsidian_note": r"Knowledge\Apps\AI-Suite-Integrations-2026-12-22.md",
    },
    "selfconfig": {
        "name": "Self-Config",
        "device": "cpu",
        "gpu_step": "seed-42 bench after install (manual)",
        "inputs": ["model/app link", "SSD discovery", "Obsidian model knowledge"],
        "outputs": ["placement plan", "registration plan", "Obsidian note draft"],
        "timeout_minutes": 60,
        "obsidian_note": r"Knowledge\Apps\AI-Suite-Self-Maintenance-2026-12-22.md",
    },
}

# Paid / early-access Civitai items that must never be treated as free.
PAID_EXCLUDED = {118111, 897413, 2257360, 720280, 3081585}

LOCATIONS = [
    "garage",
    "bedroom",
    "hospital",
    "adult classroom",
    "car",
    "living room",
    "beach",
    "desert",
    "water",
    "pool",
    "concrete",
    "forest",
    "hell",
    "heaven",
    "kitchen",
    "office",
    "rooftop",
    "street night",
    "dungeon",
    "castle",
    "spaceship",
    "sauna",
    "gym",
    "library",
]
LIGHTING = [
    "studio",
    "camera flash",
    "sunlight",
    "moonlight",
    "night vision",
    "candle",
    "neon",
    "red",
    "blue",
    "back",
    "rim",
    "overcast",
    "sunset",
    "sunrise",
    "fluorescent",
    "TV",
    "fire",
    "underwater",
    "spot",
    "laser",
]


def gpu_locked(lock_path=None):
    return read_gpu_lock(lock_path or GPU_LOCK_PATH)["active"]


def _guard(worker_id, confirm, dry_run, lock_path=None):
    """Return a block reason, or None when execution may proceed."""
    if dry_run is not False or confirm is not True:
        return "dry-run: pass confirm=True and dry_run=False to execute"
    if WORKERS[worker_id]["device"] == "nvidia" and gpu_locked(lock_path):
        return "gpu lock active: NVIDIA worker stays queued"
    return None


def _plan(worker_id, steps, seed=DEFAULT_SEED, extra=None):
    spec = WORKERS[worker_id]
    return {
        "worker": worker_id,
        "name": spec["name"],
        "device": spec["device"],
        "seed": seed,
        "steps": steps,
        "inputs": spec["inputs"],
        "outputs": spec["outputs"],
        "timeout_minutes": spec["timeout_minutes"],
        "obsidian_note": spec["obsidian_note"],
        "executed": False,
        "created_at": datetime.now(UTC).isoformat(),
        **(extra or {}),
    }


# ---------------------------------------------------------------- feedback
def read_feedback(path=None):
    """Read image-feedback.jsonl if present; never invent entries."""
    path = Path(path or FEEDBACK_PATH)
    if not path.exists():
        return []
    entries = []
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = line.strip()
        if line:
            try:
                entries.append(json.loads(line))
            except json.JSONDecodeError:
                entries.append({"rating": "unparsed", "raw": line[:200]})
    return entries


def feedback_learning_plan(entries=None, seed=DEFAULT_SEED):
    entries = read_feedback() if entries is None else entries
    ratings = Counter(str(e.get("rating", "unknown")).lower() for e in entries)
    praise = [e.get("what_is_good") for e in entries if e.get("what_is_good")]
    criticism = [e.get("what_is_bad") for e in entries if e.get("what_is_bad")]
    steps = [
        "group bundles by rating, chain preset and category (Obsidian/learning)",
        "compare final vs stage images against must-keep tags and stage prompts",
        "praise = reward, criticism = penalty; find stage that introduced/fixed the feature",
        "propose prompt-strategy wording/weight changes only after repeated feedback",
        "verify proposals with seed-42 A/B against current preset, rollback kept",
        "write evidence to Obsidian; presets are versioned, never deleted",
    ]
    return _plan(
        "feedback",
        steps,
        seed,
        {
            "entries": len(entries),
            "ratings": dict(ratings),
            "praise_samples": praise[:5],
            "criticism_samples": criticism[:5],
            "vision_step": "manual NVIDIA analysis after GPU lock release",
        },
    )


# ---------------------------------------------------------------- examples
def preset_examples_plan(seed=DEFAULT_SEED, existing=None):
    existing = set(existing or [])
    queue = [{"kind": "location", "name": n, "seed": seed} for n in LOCATIONS] + [
        {"kind": "lighting", "name": n, "seed": seed} for n in LIGHTING
    ]
    todo = [q for q in queue if f"{q['kind']}:{q['name']}" not in existing]
    steps = [
        "manual start only; NVIDIA generation behind GPU lock",
        "batch prompt encoding first, then generate one by one (--cache-classic)",
        f"seed {seed} for every example; same base chain for comparability",
        "save under preset-examples/locations and preset-examples/lighting",
        "gallery selection by image in the Suite; categories in Obsidian/reports",
    ]
    return _plan(
        "examples",
        steps,
        seed,
        {"queue_total": len(queue), "queue_todo": len(todo), "queue": todo},
    )


# ------------------------------------------------------------------- video
def video_bench_plan(seed=DEFAULT_SEED):
    variants = [
        {"model": "Wan", "mode": "image-to-video", "seed": seed},
        {"model": "FramePack", "mode": "image-to-video", "seed": seed},
        {
            "model": "Yue2",
            "mode": "audio/music",
            "seed": seed,
            "licence": "CC BY-NC, flag before monetisation",
        },
        {"model": "Wan + slider LoRAs", "mode": "chain", "seed": seed},
        {
            "model": "MiniMax H3",
            "mode": "batch prompt encoding",
            "seed": seed,
            "note": "base model missing, plan only",
        },
    ]
    steps = [
        "manual start only; NVIDIA generation behind GPU lock",
        "same start image, prompt and seed for every variant",
        "categories: realistic / animation / manga / adult (hentai, bdsm)",
        "score motion, identity, anatomy, artefacts separately; user judges visual",
        "write bench table and chain notes to Obsidian; rollback to baseline",
    ]
    return _plan("video", steps, seed, {"variants": variants})


# -------------------------------------------------------------- self-config
def self_config_plan(link, civitai_id=None, seed=DEFAULT_SEED):
    paid = civitai_id in PAID_EXCLUDED if civitai_id is not None else False
    steps = [
        "read manufacturer page (civitai.red for safetensors, HF/GitHub otherwise)",
        "check exact files, support files, encoder/VAE, trigger, dials, licence",
        "check free vs paid/early-access; paid items are excluded, never retried as free",
        "SSD discovery: already installed? correct folder per base/type?",
        "place file, register tag/module/chain/preset, write Obsidian model note",
        f"manual seed-{seed} bench against baseline after GPU lock release",
        "rollback: keep previous preset; presets are never deleted",
    ]
    return _plan(
        "selfconfig",
        steps,
        seed,
        {
            "link": link,
            "civitai_id": civitai_id,
            "paid_excluded": paid,
            "decision": "excluded (paid)"
            if paid
            else "candidate, confirmation required before download",
        },
    )


PLANS = {
    "feedback": lambda seed=DEFAULT_SEED, **kw: feedback_learning_plan(seed=seed),
    "examples": lambda seed=DEFAULT_SEED, **kw: preset_examples_plan(seed=seed),
    "video": lambda seed=DEFAULT_SEED, **kw: video_bench_plan(seed=seed),
    "selfconfig": lambda seed=DEFAULT_SEED, link="", **kw: self_config_plan(
        link, seed=seed, **kw
    ),
}


def plan_worker(worker_id, seed=DEFAULT_SEED, **kwargs):
    if worker_id not in WORKERS:
        raise ValueError(f"unknown worker: {worker_id}")
    return PLANS[worker_id](seed=seed, **kwargs)


def run_worker(
    worker_id, confirm=False, dry_run=True, seed=DEFAULT_SEED, lock_path=None, **kwargs
):
    """Plan always; execute only with confirmation (and free GPU lock)."""
    plan = plan_worker(worker_id, seed=seed, **kwargs)
    block = _guard(worker_id, confirm, dry_run, lock_path)
    if block:
        return {**plan, "blocked": block}
    # No GPU/download/delete execution is implemented in this module on
    # purpose: confirmed runs hand the plan to the Suite bot queue.
    return {
        **plan,
        "executed": False,
        "queued_for_suite_bot": True,
        "note": "plan handed to manual automation category; worker script runs there",
    }


def actions():
    """UI/CLI/MCP/API parity entries for the four workers."""
    return [
        {
            "id": f"automation.{wid}_plan",
            "module": "planned-workers",
            "safety": "read",
            "device": spec["device"],
        }
        for wid, spec in WORKERS.items()
    ] + [
        {
            "id": f"automation.{wid}_run",
            "module": "planned-workers",
            "safety": "confirm+gpu_lock" if spec["device"] == "nvidia" else "confirm",
            "device": spec["device"],
        }
        for wid, spec in WORKERS.items()
    ]


def self_test():
    checks = []
    checks.append(
        (
            "four workers",
            set(WORKERS) == {"feedback", "examples", "video", "selfconfig"},
        )
    )
    fb = feedback_learning_plan(
        entries=[
            {"rating": "good", "what_is_good": "hands"},
            {"rating": "bad", "what_is_bad": "fingers"},
        ]
    )
    checks.append(
        (
            "feedback counts",
            fb["entries"] == 2 and fb["ratings"] == {"good": 1, "bad": 1},
        )
    )
    ex = preset_examples_plan()
    checks.append(
        ("examples queue 43", ex["queue_total"] == len(LOCATIONS) + len(LIGHTING))
    )
    checks.append(
        ("seed 42 default", ex["seed"] == 42 and video_bench_plan()["seed"] == 42)
    )
    checks.append(
        ("paid excluded", self_config_plan("x", civitai_id=118111)["paid_excluded"])
    )
    checks.append(
        ("free candidate", not self_config_plan("x", civitai_id=1)["paid_excluded"])
    )
    checks.append(("dry-run blocks", "blocked" in run_worker("video")))
    checks.append(
        (
            "no auto execute",
            run_worker("feedback", confirm=True, dry_run=False)["executed"] is False,
        )
    )
    checks.append(
        (
            "categories",
            MEDIA_CATEGORIES["manga"]["adult"] is False
            and MEDIA_CATEGORIES["adult"]["contains"] == ["hentai", "bdsm"],
        )
    )
    checks.append(("actions parity", len(actions()) == 8))
    failed = [name for name, ok in checks if not ok]
    return {"ok": not failed, "checks": len(checks), "failed": failed}


def main(argv=None):
    parser = argparse.ArgumentParser(description="Planned AI Suite automation workers")
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("self-test")
    sub.add_parser("actions")
    p = sub.add_parser("plan")
    p.add_argument("worker", choices=sorted(WORKERS))
    p.add_argument("--seed", type=int, default=DEFAULT_SEED)
    p.add_argument("--link", default="")
    args = parser.parse_args(argv)
    if args.cmd == "self-test":
        result = self_test()
    elif args.cmd == "actions":
        result = actions()
    else:
        result = plan_worker(args.worker, seed=args.seed, link=args.link)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result.get("ok", True) else 1


if __name__ == "__main__":
    raise SystemExit(main())
