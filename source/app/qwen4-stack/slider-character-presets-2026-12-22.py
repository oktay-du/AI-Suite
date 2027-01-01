"""Slider Character Editor presets: import by name/images, AI prefill, save.

English source language. Static planning/registry module only:
no GPU work, no downloads, no deletion, no program start, no web fetch.
Runtime lookup/generation stays a confirmed Suite action behind GPU lock.

Flow requested by user:
1. Add example images and/or type a name in the Slider Character Editor.
2. The AI model searches, in order, Obsidian QwenArchiv vault, installed
   LoRA characters, mnemopi memories, then the internet (manufacturer /
   source pages first), and builds a preset from what it finds.
3. Sliders (0-30) and checkboxes/tags are prefilled automatically.
4. user may fine-tune afterwards, or not at all.
5. "Save preset" stores the finished character preset.

Preset distinction is REAL vs ANIMATED only (not adult / non-adult):
- real: realistic people (example: Mia Khalifa as size/reference preset).
- animated: anime/hentai model with its own functions (cel shading,
  line art, eye style, hair color blocks, outfit canon, chibi toggle),
  example presets Misty (Pokemon) and Sakura (Naruto).
Adult content (hentai, BDSM) remains a separate category flag inside a
preset, it is not the preset sorting axis. Every character is an adult
18-99; animated characters are always rendered as adult versions.
"""

from __future__ import annotations

import argparse
import json
from dataclasses import asdict, dataclass, field

SEED_DEFAULT = 42
OBSIDIAN_REQUIRED = True
AGE_MIN, AGE_MAX = 18, 99
SLIDER_MIN, SLIDER_MAX, SLIDER_STEPS = 0, 30, 15
PRESET_KINDS = ("real", "animated")  # sorting axis, NOT adult flag
MEDIA_TARGETS = ("image", "video", "3d")
LOOKUP_ORDER = ("obsidian_vault", "lora_characters", "mnemopi_memory", "internet")
PAID_CIVITAI_EXCLUDED = (118111, 897413, 2257360, 720280, 3081585)

SLIDERS = (
    "breast_size",
    "butt_size",
    "height",
    "weight",
    "waist",
    "hips",
    "thighs",
    "belly",
    "muscle",
    "age_look",
    "hair_length",
    "skin_tone",
    "areola_size",
    "mons",
    "labia",
    "clit_size",
    "wetness",
    "skin_gloss",
    "freckles",
    "makeup",
    "shoulder_width",
)
CHECKBOX_GROUPS = (
    "archetype",
    "body",
    "anatomy",
    "genital_state",
    "pose_action",
    "clothing",
    "hair",
    "face",
    "accessory",
    "location",
    "lighting",
    "bdsm",
)
# Anime/hentai model: different functions than the real model.
ANIME_FUNCTIONS = {
    "cel_shading": "flat cel shading steps 1-4",
    "line_art": "line weight, clean/sketchy outline",
    "eye_style": "eye size, iris detail, highlights, ahegao optional adult",
    "hair_blocks": "solid color blocks, gradient tips, ahoge, twintails",
    "outfit_canon": "canonical outfit vs custom outfit toggle",
    "chibi_toggle": "chibi proportion toggle (adult character, stylized)",
    "expression_set": "anime expression sheet: smile, wink, blush, angry",
    "background_style": "anime background, speed lines, screentone",
    "adult_hentai": "adult hentai functions only inside adult category",
}
REAL_FUNCTIONS = {
    "skin_detail": "pores, freckles, moles, tan lines, skin gloss",
    "body_hair_zones": "11 separate zones smooth to full bush",
    "photo_lighting": "studio, flash, sunlight, neon, rim light",
    "camera": "lens, depth of field, POV, framing",
}


@dataclass
class CharacterPreset:
    name: str
    kind: str = "real"  # real | animated
    media: str = "image"
    age_min: int = AGE_MIN
    age_max: int = AGE_MAX
    country: str = ""
    ethnicity: str = ""
    source: str = ""  # obsidian|lora|memory|internet|manual
    reference_images: list = field(default_factory=list)
    sliders: dict = field(default_factory=dict)  # name -> 0..30
    checkboxes: dict = field(default_factory=dict)  # group -> [tags]
    functions: dict = field(default_factory=dict)  # anime/real options
    lora_trigger: str = ""
    lora_strength: float = 0.9
    adult: bool = False  # category flag, not sorting axis
    notes: str = ""

    def validate(self) -> list:
        errors = []
        if self.kind not in PRESET_KINDS:
            errors.append(f"kind must be one of {PRESET_KINDS}")
        if not (AGE_MIN <= self.age_min <= self.age_max <= AGE_MAX):
            errors.append("age range must stay within adult 18-99")
        for key, value in self.sliders.items():
            if key not in SLIDERS:
                errors.append(f"unknown slider: {key}")
            if not (SLIDER_MIN <= value <= SLIDER_MAX):
                errors.append(f"slider {key} outside 0-30")
        for group in self.checkboxes:
            if group not in CHECKBOX_GROUPS:
                errors.append(f"unknown checkbox group: {group}")
        return errors

    def slider_step(self, name: str) -> int:
        """Map slider 0-30 to one of 15 prompt/config steps."""
        value = self.sliders.get(name, 15)
        return min(SLIDER_STEPS - 1, value * SLIDER_STEPS // (SLIDER_MAX + 1))


def import_plan(name: str, images: list | None = None, kind: str = "real") -> dict:
    """Plan: name + example images -> AI lookup -> prefilled preset."""
    return {
        "action": "slider_character.import_preset",
        "name": name,
        "kind": kind,
        "reference_images": images or [],
        "lookup_order": list(LOOKUP_ORDER),
        "lookup_detail": {
            "obsidian_vault": "Knowledge/Models character notes, tags, "
            "chains, bench results, original source page",
            "lora_characters": "installed character LoRAs: trigger, "
            "strength, base, preview, age, country",
            "mnemopi_memory": "remembered preferences, feedback, prior "
            "presets and prompt strategy",
            "internet": "manufacturer/source page first (civitai.red for "
            "safetensors), exact files, free/paid check",
        },
        "image_analysis": "vision model estimates sliders/checkboxes from "
        "example images; description text wins over image",
        "prefill": "all sliders 0-30 and checkbox groups prefilled, "
        "confidence + source shown per field",
        "fine_tune": "optional manual fine-tuning after prefill",
        "save": "Save preset stores JSON + Obsidian note, never deletes "
        "older preset versions",
        "paid_excluded": list(PAID_CIVITAI_EXCLUDED),
        "seed": SEED_DEFAULT,
        "obsidian_required": OBSIDIAN_REQUIRED,
        "dry_run_default": True,
        "execution": "confirmed Suite action only, GPU lock respected",
    }


def example_presets() -> list:
    """Built-in examples: one real, two animated."""
    mia = CharacterPreset(
        name="Mia Khalifa (reference)",
        kind="real",
        country="Lebanon",
        ethnicity="Middle Eastern",
        age_min=30,
        age_max=35,
        source="internet+obsidian",
        sliders={
            "breast_size": 24,
            "butt_size": 18,
            "height": 14,
            "weight": 16,
            "waist": 12,
            "hips": 20,
            "hair_length": 24,
            "skin_tone": 16,
            "makeup": 18,
        },
        checkboxes={
            "hair": ["long dark brown hair", "glasses"],
            "body": ["curvy", "busty"],
            "archetype": ["adult reference look"],
        },
        functions={"skin_detail": "natural skin, freckles light"},
        notes="Size/look reference. Example images can be imported to refine prefill.",
    )
    misty = CharacterPreset(
        name="Misty (Pokemon)",
        kind="animated",
        age_min=18,
        age_max=25,
        source="obsidian+internet",
        sliders={
            "breast_size": 12,
            "height": 14,
            "weight": 10,
            "hair_length": 10,
            "skin_tone": 8,
        },
        checkboxes={
            "hair": ["orange side ponytail"],
            "clothing": ["yellow crop top", "denim shorts", "red suspenders"],
            "archetype": ["anime trainer girl"],
        },
        functions={
            "cel_shading": "2 steps",
            "eye_style": "large teal eyes",
            "outfit_canon": "canonical outfit on",
            "expression_set": "smile, wink, angry",
        },
        notes="Animated preset, adult version, sorted under animated.",
    )
    sakura = CharacterPreset(
        name="Sakura (Naruto)",
        kind="animated",
        age_min=18,
        age_max=25,
        source="obsidian+internet",
        sliders={
            "breast_size": 10,
            "height": 15,
            "weight": 10,
            "hair_length": 16,
            "skin_tone": 7,
        },
        checkboxes={
            "hair": ["pink hair", "red headband"],
            "clothing": ["red qipao top", "ninja outfit"],
            "archetype": ["anime kunoichi"],
        },
        functions={
            "cel_shading": "2 steps",
            "eye_style": "large green eyes",
            "hair_blocks": "solid pink blocks",
            "outfit_canon": "canonical outfit on",
        },
        notes="Animated preset, adult version, sorted under animated.",
    )
    return [mia, misty, sakura]


def save_preset_plan(preset: CharacterPreset) -> dict:
    errors = preset.validate()
    return {
        "action": "slider_character.save_preset",
        "preset": asdict(preset),
        "errors": errors,
        "storage": "character-presets/<kind>/<name>.json + Obsidian note "
        "Knowledge/Characters/<name>.md",
        "versioning": "new version file, old presets never deleted",
        "sorting": "real vs animated (not adult / non-adult)",
        "dry_run_default": True,
    }


ACTIONS = [
    {
        "id": f"slider_character.{name}",
        "ui": True,
        "cli": True,
        "mcp": True,
        "api": True,
        "safety": "confirm+gpu_lock"
        if name in ("import_preset",)
        else "read"
        if name in ("list_presets", "preset_detail")
        else "confirm",
    }
    for name in (
        "import_preset",
        "prefill_from_images",
        "save_preset",
        "list_presets",
        "preset_detail",
        "fine_tune",
        "anime_functions",
        "real_functions",
    )
]


def self_test() -> dict:
    presets = example_presets()
    checks = {
        "three_examples": len(presets) == 3,
        "kinds_real_animated": {p.kind for p in presets} == {"real", "animated"},
        "mia_real": presets[0].kind == "real",
        "misty_sakura_animated": all(p.kind == "animated" for p in presets[1:]),
        "all_valid": all(not p.validate() for p in presets),
        "adult_not_sorting": all(p.kind in PRESET_KINDS for p in presets),
        "lookup_order": LOOKUP_ORDER[0] == "obsidian_vault"
        and LOOKUP_ORDER[-1] == "internet",
        "anime_functions": "cel_shading" in ANIME_FUNCTIONS
        and "eye_style" in ANIME_FUNCTIONS,
        "slider_steps": presets[0].slider_step("breast_size") in range(15),
        "seed_42": SEED_DEFAULT == 42,
        "actions_parity": all(
            a["ui"] and a["cli"] and a["mcp"] and a["api"] for a in ACTIONS
        ),
    }
    return {
        "passed": sum(checks.values()),
        "total": len(checks),
        "checks": checks,
        "ok": all(checks.values()),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "command", choices=("self-test", "examples", "import", "actions")
    )
    parser.add_argument("--name", default="Mia Khalifa")
    parser.add_argument("--kind", default="real", choices=PRESET_KINDS)
    parser.add_argument("--images", nargs="*", default=[])
    args = parser.parse_args()
    if args.command == "self-test":
        print(json.dumps(self_test(), indent=2))
    elif args.command == "examples":
        print(json.dumps([asdict(p) for p in example_presets()], indent=2))
    elif args.command == "import":
        print(json.dumps(import_plan(args.name, args.images, args.kind), indent=2))
    else:
        print(json.dumps(ACTIONS, indent=2))


if __name__ == "__main__":
    main()
