"""Character Creator / Training via Locally Uncensored + Unsloth.

English source language. Static planning/registry module only:
no GPU work, no downloads, no deletion, no program start, no training run.

Scope boundary (explicit):
- THIS module = creating and TRAINING own characters: dataset building
  from images and/or voice material, LoRA/QLoRA training in Locally
  Uncensored (LU) or Unsloth Studio, voice cloning (one single point:
  copy a voice = create a character from voice material), and registering
  the finished character so the editor can use it.
- It does NOT do generation-time editing. Sliders, tags, country, age and
  the 3D viewer for image/video/3D generation live in
  slider-character-editor-2026-12-22.py, which only *consumes* the
  trained characters registered here.
Training stays a confirmed, manual Suite action behind the GPU lock.
"""

from __future__ import annotations

import argparse
import json
from dataclasses import asdict, dataclass

SEED_DEFAULT = 42
OBSIDIAN_REQUIRED = True
AGE_MIN, AGE_MAX = 18, 99

# Paid Civitai content is excluded and never retried as free.
PAID_CIVITAI_EXCLUDED = [118111, 897413, 2257360, 720280, 3081585]

ENGINES = {
    "locally_uncensored": {
        "role": "character creator + trainer UI, chat, click-only model loading",
        "endpoint": "orchestrator http://127.0.0.1:8091/v1 model auto",
        "config": (
            str(__import__("pathlib").Path.home())
            + "\\AppData\\Roaming\\locally-uncensored\\config.json"
        ),
        "trainer_root": "",  # semantics unverified, stays empty until checked
        "api_status": "planned until runtime-verified",
    },
    "unsloth_studio": {
        "role": "LoRA/QLoRA training, character trainer, dataset tools",
        "root": (str(__import__("pathlib").Path.home()) + "\\.unsloth\\studio"),
        "version": "2026.12.14",
        "python": "External runtime, verify Python and Torch separately",
        "port": 8888,  # inferred from pid file, unverified
        "api_status": "planned until routes/auth verified",
    },
}

# Training targets: which base the character LoRA is trained for.
# Base compatibility is mandatory; a Krea2 LoRA does not run on Flux3 etc.
TRAINING_BASES = {
    "krea2": {
        "encoder": "qwen3vl_4b_int8_convrot",
        "vae": "qwen_image_vae",
        "steps": 8,
        "cfg": 1.0,
    },
    "moss": {
        "encoder": "MOSS B2 Qwen3.5-2B bridge / qwen3.5_9b",
        "vae": "flux2-vae",
        "steps": 8,
        "cfg": 1.0,
    },
    "sdxl": {
        "encoder": "embedded CLIP",
        "vae": "embedded",
        "steps": "6-14 LCM",
        "cfg": "1.0-1.3",
    },
    "wan": {
        "encoder": "UMT5",
        "vae": "wan vae",
        "steps": "video preset",
        "cfg": "video preset",
    },
    "llm": {
        "encoder": "tokenizer/chat template embedded in GGUF",
        "vae": None,
        "steps": "LoRA/QLoRA preset",
        "cfg": None,
    },
}

DATASET_RULES = [
    "adult only: character age estimate 18-99, explicit model-card age wins",
    "source page saved in original into Obsidian before training",
    "free/paid check first; paid Civitai IDs excluded, never retried",
    "support files included: trigger, caption rules, adapter_config.json",
    "captions describe identity once, vary pose/clothing/background",
    "duplicate/blurry images removed from dataset copy, originals untouched",
    "voice material: consent/own material only, one voice-clone character",
    "dataset folder per character, manifest with file hashes and captions",
]

# Voice: ONE point, not two. Copying a voice IS creating a character
# from voice material.
VOICE_CLONE = {
    "name": "voice_clone_character",
    "input": "own/consented voice material (wav/mp3), clean speech segments",
    "pipeline": "ASR transcript (Qwen3-ASR) -> speaker embedding -> "
    "TTS voice profile -> character voice registered in Suite",
    "tools": "ArtCraft SoundCraft, MOSS-TTS, Fluid Speech",
    "output": "character voice usable in chat, video dubbing, audiobook",
}


@dataclass
class TrainingJob:
    character: str
    engine: str = "unsloth_studio"  # locally_uncensored | unsloth_studio
    base: str = "krea2"  # krea2|moss|sdxl|wan|llm
    trigger: str = ""
    country: str = ""
    ethnicity: str = ""
    age_min: int = AGE_MIN
    age_max: int = AGE_MAX
    dataset_images: int = 0
    voice_material: bool = False
    lora_rank: int = 32
    learning_rate: float = 1e-4
    epochs: int = 10
    seed: int = SEED_DEFAULT
    strength_default: float = 0.9
    source_url: str = ""
    civitai_id: int = 0


def validate(job: TrainingJob) -> list:
    problems = []
    if job.engine not in ENGINES:
        problems.append(f"unknown engine: {job.engine}")
    if job.base not in TRAINING_BASES:
        problems.append(f"unknown training base: {job.base}")
    if not (AGE_MIN <= job.age_min <= job.age_max <= AGE_MAX):
        problems.append("age estimate must stay within 18-99")
    if job.civitai_id in PAID_CIVITAI_EXCLUDED:
        problems.append(f"paid Civitai id excluded: {job.civitai_id}")
    if job.dataset_images and job.dataset_images < 10:
        problems.append("dataset too small: aim for 20-50 varied images")
    if not job.trigger:
        problems.append("trigger word missing")
    return problems


def dataset_plan(job: TrainingJob) -> dict:
    return {
        "folder": rf"C:\AI\qwen4-stack\trainer\{job.character}\dataset",
        "images": job.dataset_images,
        "captions": "one .txt per image, trigger first, identity constant",
        "voice": VOICE_CLONE if job.voice_material else None,
        "rules": DATASET_RULES,
        "originals": "never renamed or deleted, only copies are processed",
    }


def build_plan(job: TrainingJob) -> dict:
    """Dry-run training plan. Nothing trains, downloads or starts here."""
    return {
        "module": "character-training",
        "purpose": "create/train own character (LU + Unsloth), no slider editing",
        "job": asdict(job),
        "engine": ENGINES.get(job.engine),
        "base_config": TRAINING_BASES.get(job.base),
        "dataset": dataset_plan(job),
        "steps": [
            "1 check source page, licence, free/paid, exact files",
            "2 save source page original + model note into Obsidian QwenArchiv",
            "3 build dataset copy with captions and manifest",
            "4 dry-run config check (rank, lr, epochs, seed 42, base match)",
            "5 manual confirmed training behind GPU lock, ETA in Jarvis",
            "6 seed-42 bench against baseline, user judges visually",
            "7 register character: trigger, strength, country, age, preview",
            "8 hand over to slider character editor as selectable module",
            "9 keep rollback: previous character version stays, never deleted",
        ],
        "output": {
            "lora": rf"C:\AI\models\comfyui\loras\{job.base}\{job.character}.safetensors",
            "obsidian": rf"Knowledge\Models\Characters\{job.character}.md",
            "editor_handover": "slider-character-editor character module "
            f"(source={job.engine}-training)",
        },
        "problems": validate(job),
        "execution": "dry-run plan; training is a confirmed manual Suite "
        "action behind GPU lock, never automatic",
        "obsidian_required": OBSIDIAN_REQUIRED,
    }


ACTIONS = [
    {
        "id": f"training.{name}",
        "ui": True,
        "cli": True,
        "mcp": True,
        "api": True,
        "safety": safety,
    }
    for name, safety in [
        ("engines_list", "read"),
        ("dataset_check", "read"),
        ("dataset_build", "confirm"),
        ("plan_build", "read"),
        ("train_lu", "confirm+gpu_lock"),
        ("train_unsloth", "confirm+gpu_lock"),
        ("voice_clone", "confirm+gpu_lock"),
        ("bench_seed42", "confirm+gpu_lock"),
        ("character_register", "confirm"),
        ("character_versions", "read"),  # versions kept, never deleted
    ]
]


def self_test() -> dict:
    checks = []

    def check(name, ok):
        checks.append({"name": name, "ok": bool(ok)})

    check("seed_default_42", SEED_DEFAULT == 42)
    check(
        "two_engines_lu_unsloth",
        set(ENGINES) == {"locally_uncensored", "unsloth_studio"},
    )
    check("voice_clone_single_point", VOICE_CLONE["name"] == "voice_clone_character")
    check("paid_excluded", 720280 in PAID_CIVITAI_EXCLUDED)
    job = TrainingJob(
        character="test-char",
        trigger="testchar",
        country="Turkey",
        age_min=20,
        age_max=24,
        dataset_images=30,
        voice_material=True,
    )
    plan = build_plan(job)
    check("plan_no_problems", plan["problems"] == [])
    check("plan_no_slider_editing", "no slider editing" in plan["purpose"])
    check(
        "editor_handover",
        "slider-character-editor" in plan["output"]["editor_handover"],
    )
    bad = build_plan(TrainingJob(character="x", civitai_id=720280))
    check("paid_job_rejected", any("excluded" in p for p in bad["problems"]))
    check(
        "age_18_99_enforced",
        validate(TrainingJob(character="x", trigger="t", age_min=10)),
    )
    check(
        "actions_parity",
        all(a["ui"] and a["cli"] and a["mcp"] and a["api"] for a in ACTIONS),
    )
    passed = sum(c["ok"] for c in checks)
    return {"passed": passed, "total": len(checks), "checks": checks}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("self-test")
    sub.add_parser("engines")
    p = sub.add_parser("plan")
    p.add_argument("--character", required=True)
    p.add_argument("--engine", default="unsloth_studio", choices=list(ENGINES))
    p.add_argument("--base", default="krea2", choices=list(TRAINING_BASES))
    p.add_argument("--trigger", default="")
    p.add_argument("--country", default="")
    p.add_argument("--images", type=int, default=0)
    p.add_argument("--voice", action="store_true")
    args = parser.parse_args()
    if args.cmd == "self-test":
        result = self_test()
        print(json.dumps(result, indent=2, ensure_ascii=False))
        return 0 if result["passed"] == result["total"] else 1
    if args.cmd == "engines":
        print(json.dumps(ENGINES, indent=2, ensure_ascii=False))
        return 0
    job = TrainingJob(
        character=args.character,
        engine=args.engine,
        base=args.base,
        trigger=args.trigger,
        country=args.country,
        dataset_images=args.images,
        voice_material=args.voice,
    )
    print(json.dumps(build_plan(job), indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
