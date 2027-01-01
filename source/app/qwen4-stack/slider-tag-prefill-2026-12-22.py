#!/usr/bin/env python3
"""Slider character editor: clickable tags, tag search and image prefill.

Static planning code only. No GPU work, no downloads, no deletion.
Execution happens only as a confirmed Suite runtime action behind the
GPU lock. Seed 42 is the default. Obsidian QwenArchiv is mandatory.
Presets are sorted real vs animated, never adult vs non-adult.
"""

from __future__ import annotations

import argparse
import json
from dataclasses import asdict, dataclass, field

SEED = 42
OBSIDIAN_MANDATORY = True
PRESET_KINDS = ("real", "animated")
PAID_CIVITAI_IDS_EXCLUDED = (118111, 897413, 2257360, 720280, 3081585)

# Clickable tag chips in the editor. Clicking a chip toggles it and
# immediately updates the right-side module list, like the Visual
# Studio Installer workload view.
TAG_CHIPS = {
    "person": [
        "ebony",
        "singer",
        "90s",
        "teen",
        "college teen",
        "MILF",
        "granny",
        "tomboy",
        "nerd",
        "goth",
        "emo",
        "hijabi",
        "nun",
        "teacher",
        "nurse",
        "maid",
        "cheerleader",
        "gamer",
        "e-girl",
        "princess",
        "witch",
        "catgirl",
    ],
    "body": [
        "petite",
        "slim",
        "skinny",
        "athletic",
        "muscular",
        "curvy",
        "chubby",
        "BBW",
        "SSBBW",
        "spinner",
        "tall",
        "giantess",
        "amazon",
        "PAWG",
        "busty",
        "flat chested",
        "saggy",
        "perky",
    ],
    "hair": [
        "pigtails",
        "twintails",
        "ponytail",
        "braids",
        "redhead",
        "brunette",
        "blonde",
        "two-tone hair",
        "long hair",
    ],
    "face": [
        "beautiful face",
        "cute face",
        "sexy face",
        "ugly face",
        "acne",
        "clear skin",
        "makeup",
        "dental braces",
        "nose piercing",
        "glasses",
    ],
    "style": [
        "realistic",
        "animation",
        "manga",
        "anime",
        "hentai",
        "adult",
        "BDSM roleplay",
        "cosplay",
        "latex",
        "leather",
        "nylon",
        "pantyhose",
        "fishnet",
        "heels",
        "corset",
    ],
    "scene": [
        "bedroom",
        "beach",
        "pool",
        "office",
        "classroom",
        "gym",
        "library",
        "street night",
        "studio light",
        "sunlight",
        "moonlight",
        "neon light",
    ],
}

# Tag search sources, in order. Archive and installed characters win
# over the internet; the internet is manufacturer/source page first.
TAG_SEARCH_SOURCES = [
    {
        "source": "obsidian_qwenarchiv",
        "what": "vault notes, model "
        "knowledge, tags, chains, bench results, image categories",
    },
    {
        "source": "installed_lora_characters",
        "what": "LoRA character cards, triggers, strengths, preview images",
    },
    {
        "source": "mnemopi_memory",
        "what": "remembered preferences, feedback praise and criticism",
    },
    {
        "source": "internet",
        "what": "manufacturer page first, "
        "civitai.red for safetensors, free/paid check, paid Civitai "
        "ids excluded",
    },
    {
        "source": "example_images",
        "what": "reference photos for the vision model to scan and prefill from",
    },
]

SLIDERS = [
    "breast_size",
    "butt_size",
    "height",
    "weight",
    "age",
    "waist",
    "hips",
    "thighs",
    "belly",
    "muscle",
    "hair_length",
    "skin_tone",
    "mons",
    "labia",
    "pubic_hair",
    "freckles",
    "makeup",
    "face_shape",
    "eye_color",
    "lip_shape",
    "nose_shape",
]


@dataclass
class PrefillField:
    name: str
    value: object
    source: str
    confidence: float


@dataclass
class CharacterPrefill:
    query: str
    kind: str = "real"
    clicked_tags: list = field(default_factory=list)
    searched_tags: list = field(default_factory=list)
    reference_images: list = field(default_factory=list)
    sliders: dict = field(default_factory=dict)
    checkboxes: dict = field(default_factory=dict)
    fields: list = field(default_factory=list)
    seed: int = SEED
    note: str = ""

    def to_dict(self):
        return asdict(self)


def click_tags(tags):
    """Toggle clickable tag chips; unknown tags are kept as free tags."""
    known = {t for group in TAG_CHIPS.values() for t in group}
    clicked, free = [], []
    for tag in tags:
        (clicked if tag in known else free).append(tag)
    return {
        "clicked": clicked,
        "free_tags": free,
        "module_list_updates": "right side syncs checked modules",
    }


def tag_search_plan(query, tags):
    """Plan a tag search across archive, characters, memory, internet."""
    return {
        "query": query,
        "tags": list(tags),
        "sources_in_order": TAG_SEARCH_SOURCES,
        "paid_civitai_ids_excluded": list(PAID_CIVITAI_IDS_EXCLUDED),
        "dry_run": True,
        "execution": "confirmed Suite runtime action only",
    }


def image_scan_prefill(query, tags, reference_images):
    """Plan: AI vision model scans reference images and prefills.

    Description text wins over image analysis. Every prefilled field
    carries source and confidence so the user can fine-tune or not.
    """
    return {
        "query": query,
        "tags": list(tags),
        "reference_images": list(reference_images),
        "vision_model": "qwen35-2b-vision-heretic first, qwen4-vision for hard cases",
        "prefills": [
            "sliders 0-30 mapped to 15 steps",
            "checkbox groups",
            "country and ethnicity",
            "hair, face, body, style, scene",
        ],
        "rule": "description first, image analysis second",
        "gpu": "manual, behind GPU lock",
    }


def example_aaliyah():
    """Example: 'ebony singer 90s like Aaliyah'.

    Clicking ebony + singer + 90s, or typing the query, searches for
    Aaliyah pictures from the 90s; the AI scans those images and
    prefills sliders and checkboxes before any fine-tuning.
    """
    tags = ["ebony", "singer", "90s"]
    prefill = CharacterPrefill(
        query="ebony singer 90s like Aaliyah",
        kind="real",
        clicked_tags=tags,
        searched_tags=["Aaliyah", "90s R&B singer", "ebony singer"],
        reference_images=["aaliyah-90s-reference-1.jpg", "aaliyah-90s-reference-2.jpg"],
        sliders={
            "breast_size": 12,
            "butt_size": 14,
            "height": 16,
            "weight": 10,
            "age": 6,
            "waist": 9,
            "hips": 14,
            "hair_length": 24,
            "skin_tone": 22,
            "makeup": 14,
        },
        checkboxes={
            "person": ["ebony", "singer"],
            "hair": ["long hair", "brunette"],
            "style": ["realistic"],
            "scene": ["studio light"],
        },
        note="Size and look reference from scanned 90s pictures; "
        ""
        "Fine-tuning afterwards is optional, then Save Preset.",
    )
    prefill.fields = [
        PrefillField("hair_length", 24, "image_scan", 0.8),
        PrefillField("skin_tone", 22, "image_scan", 0.85),
        PrefillField("style", "realistic", "clicked_tag", 1.0),
        PrefillField("era", "90s", "clicked_tag", 1.0),
    ]
    return prefill


def save_preset_plan(prefill):
    """Save Preset plan: JSON plus Obsidian note, never delete old."""
    return {
        "path": f"character-presets/{prefill.kind}/",
        "sort": "real vs animated, not adult vs non-adult",
        "obsidian_note": "Knowledge/Apps character preset note",
        "old_versions": "kept, never deleted",
        "seed": SEED,
    }


ACTIONS = [
    {"id": "slider.tags_click", "safety": "read"},
    {"id": "slider.tag_search", "safety": "read"},
    {"id": "slider.image_scan_prefill", "safety": "confirm+gpu_lock"},
    {"id": "slider.preset_save", "safety": "confirm"},
    {"id": "slider.preset_list", "safety": "read"},
    {"id": "slider.preset_load", "safety": "read"},
]
for _a in ACTIONS:
    _a["interfaces"] = ["ui", "cli", "mcp", "api"]


def self_test():
    checks = []
    checks.append(SEED == 42)
    checks.append(OBSIDIAN_MANDATORY is True)
    checks.append(PRESET_KINDS == ("real", "animated"))
    clicked = click_tags(["ebony", "singer", "90s", "free tag"])
    checks.append(clicked["clicked"] == ["ebony", "singer", "90s"])
    checks.append(clicked["free_tags"] == ["free tag"])
    plan = tag_search_plan("ebony singer 90s like Aaliyah", ["ebony", "singer", "90s"])
    checks.append(plan["sources_in_order"][0]["source"] == "obsidian_qwenarchiv")
    checks.append(118111 in plan["paid_civitai_ids_excluded"])
    scan = image_scan_prefill("Aaliyah 90s", ["ebony"], ["aaliyah-90s-reference-1.jpg"])
    checks.append("qwen4-vision" in scan["vision_model"])
    ex = example_aaliyah()
    checks.append(ex.kind == "real" and ex.sliders["hair_length"] == 24)
    checks.append(all(f.confidence > 0 for f in ex.fields))
    checks.append(
        all(set(a["interfaces"]) == {"ui", "cli", "mcp", "api"} for a in ACTIONS)
    )
    checks.append("never deleted" in save_preset_plan(ex)["old_versions"])
    passed = sum(checks)
    print(f"self-test {passed}/{len(checks)} passed")
    return passed == len(checks)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="cmd")
    sub.add_parser("self-test")
    p = sub.add_parser("plan")
    p.add_argument("query", nargs="+")
    args = parser.parse_args()
    if args.cmd == "self-test":
        raise SystemExit(0 if self_test() else 1)
    if args.cmd == "plan":
        query = " ".join(args.query)
        tags = [t for group in TAG_CHIPS.values() for t in group if t in query.lower()]
        print(
            json.dumps(
                {
                    "click": click_tags(tags),
                    "tag_search": tag_search_plan(query, tags),
                    "image_scan": image_scan_prefill(query, tags, []),
                    "example": example_aaliyah().to_dict(),
                },
                indent=2,
                ensure_ascii=False,
            )
        )
        return
    parser.print_help()


if __name__ == "__main__":
    main()
