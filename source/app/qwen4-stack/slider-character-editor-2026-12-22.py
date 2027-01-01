"""Slider Character Editor for AI Suite (image / video / 3D generation).

English source language. Static planning/registry module only:
no GPU work, no downloads, no deletion, no program start.

Scope boundary (explicit):
- THIS module = the visual slider editor used BEFORE generation. It turns
  sliders, tags, country, age and character selection into a generation
  plan (prompt, LoRA chain, morph targets) for image, video and 3D.
- It does NOT train anything. Creating/training own character LoRAs from
  images or voice material lives in character-training-2026-12-22.py
  (Locally Uncensored + Unsloth). Trained characters produced there are
  only *consumed* here as selectable character modules.
Runtime generation stays a confirmed Suite action behind the GPU lock.
"""

from __future__ import annotations

import argparse
import json
from dataclasses import asdict, dataclass, field

SEED_DEFAULT = 42
OBSIDIAN_REQUIRED = True
AGE_MIN, AGE_MAX = 18, 99
SLIDER_MIN, SLIDER_MAX, SLIDER_STEPS = 0, 30, 15
MEDIA_TARGETS = ("image", "video", "3d")

# --- Categories (shared taxonomy, managed in Obsidian/Learning/Reports) -----
# Realistic and Animation are separate and NOT adult. Manga is NOT adult.
# Adult contains Hentai and BDSM. "Banal" is not a category: plain content
# is simply Realistic.
CATEGORIES = {
    "realistic": {"adult": False, "sub": []},
    "animation": {"adult": False, "sub": []},
    "manga": {"adult": False, "sub": []},
    "adult": {"adult": True, "sub": ["hentai", "bdsm"]},
}

# --- Countries / broad ethnicity -------------------------------------------
COUNTRIES = [
    "Turkey",
    "Iran",
    "Japan",
    "Arab",
    "Kazakhstan",
    "Mongolia",
    "Uzbekistan",
    "Afghanistan",
    "Bahrain",
    "Kuwait",
    "Iraq",
    "New Zealand",
    "Tuvalu",
    "Germany",
    "France",
    "Italy",
    "Spain",
    "Greece",
    "Russia",
    "Ukraine",
    "Poland",
    "China",
    "Korea",
    "Thailand",
    "Vietnam",
    "Philippines",
    "India",
    "Pakistan",
    "Brazil",
    "Mexico",
    "Nigeria",
    "Ethiopia",
    "Morocco",
    "Egypt",
    "USA",
    "UK",
]
BROAD_ETHNICITY_TAGS = [
    "Middle Eastern",
    "Black",
    "White",
    "Redhead",
    "Brunette",
    "Blonde",
    "Asian",
    "Southeast Asian",
    "African",
    "Latina",
    "European",
    "Ebony",
]
REGION_SUPPORT = {
    "Turkey": ["Arab", "Kazakhstan", "Mongolia"],
    "Iran": ["Arab", "Afghanistan"],
    "Japan": ["Korea", "China"],
}

# Age expansions: every character is an adult, 18-99.
AGE_EXPANSIONS = {
    "teen": "18-year-old adult, young, innocent, petite, youthful adult, "
    "frequently dental braces",
    "college_teen": "18-to-22-year-old adult college girl, young adult, "
    "youthful, petite, frequently colored two-tone "
    "Harley-Quinn-style hair, nose piercing",
    "milf": "35-year-old, middle-aged, well-rounded",
    "granny": "50-year-old, mature, well-rounded",
}


# --- Characters (consumed here, trained elsewhere) --------------------------
@dataclass
class CharacterModule:
    name: str
    country: str = ""
    ethnicity: str = ""
    age_min: int = AGE_MIN
    age_max: int = AGE_MAX
    trigger: str = ""
    strength: float = 0.9
    base: str = ""  # krea2 | moss | sdxl | wan | ""
    source: str = "obsidian"  # civitai | obsidian | lu-training | unsloth-training
    preview: str = ""
    description: str = ""
    verified: bool = True


CHARACTERS = [
    CharacterModule(
        "Veya Yasmin",
        "Turkey",
        "Middle Eastern",
        20,
        24,
        "veya yasmin",
        0.90,
        "krea2/moss",
        "civitai",
        description="Sunlit Turkish lifestyle, model 3080450",
    ),
    CharacterModule(
        "Turkey WATW", "Turkey", "Middle Eastern", trigger="TurkeyK2T", base="krea2"
    ),
    CharacterModule(
        "SM Azra",
        "Turkey",
        "Middle Eastern",
        20,
        29,
        "SM_Azra",
        0.85,
        "krea2",
        "civitai",
        description="candidate, installation unverified",
        verified=False,
    ),
    CharacterModule(
        "Iran WATW", "Iran", "Middle Eastern", trigger="IranK2T", base="krea2"
    ),
    CharacterModule("Japan WATW", "Japan", "Asian", trigger="JapanK2T", base="krea2"),
    CharacterModule("Noor", "", "Middle Eastern", 30, 40),
    CharacterModule(
        "Ebony", "", "Ebony", description="favourite, almost always very good"
    ),
    CharacterModule("Rlyasha", "", "Mixed", verified=False),
    CharacterModule("Denali", "", "White/European", verified=False),
]


# --- Sliders 0-30 -> 15 prompt/config steps --------------------------------
# Each slider maps to: prompt wording per step, optional base-compatible
# slider LoRA, and a GLB morph target for the 3D viewer / Blender export.
@dataclass
class Slider:
    key: str
    label: str
    low: str
    high: str
    morph: str = ""
    lora_bases: tuple = ("krea2", "moss", "wan")


SLIDERS = [
    Slider(
        "breast_size", "Breast size", "flat chest", "gigantic breasts", "breast_size"
    ),
    Slider("butt_size", "Butt size", "small butt", "huge butt", "butt_size"),
    Slider("height", "Height", "short", "very tall", "height"),
    Slider("weight", "Weight", "skinny", "SSBBW", "weight"),
    Slider("age_look", "Age look", "18-year-old adult look", "mature 50-year-old look"),
    Slider("waist", "Waist", "wide waist", "tiny waist", "waist"),
    Slider("hips", "Hips", "narrow hips", "wide hips", "hips"),
    Slider("thighs", "Thighs", "slim thighs", "thick thighs", "thighs"),
    Slider("belly", "Belly", "flat belly", "soft round belly", "belly"),
    Slider("muscle", "Muscle", "soft body", "muscular athletic", "muscle"),
    Slider("areola", "Areola", "small areola", "large puffy areola"),
    Slider("mons", "Mons pubis", "flat mons", "large prominent mons pubis", "mons"),
    Slider("labia", "Labia", "innie", "meaty outie labia"),
    Slider("tightness", "Tightness", "tight", "loose gaping"),
    Slider("hair_length", "Hair length", "short hair", "very long hair"),
    Slider("skin_tone", "Skin tone", "pale skin", "deep dark skin"),
    Slider("makeup", "Makeup", "no makeup", "heavy glam makeup"),
    Slider("freckles", "Freckles", "clear skin", "heavy freckles"),
    Slider("wetness", "Wetness", "dry skin", "wet oiled skin"),
    Slider("skin_gloss", "Skin gloss", "matte skin", "glossy shiny skin"),
    Slider("clit_size", "Clit size", "small clit", "large prominent clit"),
]

BODY_HAIR_ZONES = [
    "pubic_top_mons",
    "around_vagina",
    "around_anus",
    "armpits",
    "arms",
    "belly_trail",
    "lower_butt_fuzz",
    "legs",
    "back",
    "chest",
    "facial_fuzz",
]
BODY_HAIR_LEVELS = ["smooth", "stubble", "natural", "full bush unshaved"]
BODY_HAIR_PRESETS = {
    "amateur_hair": {z: "natural" for z in BODY_HAIR_ZONES},
    "smooth": {z: "smooth" for z in BODY_HAIR_ZONES},
    "full_bush": {z: "full bush unshaved" for z in BODY_HAIR_ZONES},
}

# Tag dimensions (Visual-Studio-Installer style: left tags, right modules).
# Anatomy and genital state are separate sequential dimensions, no conflict.
TAG_DIMENSIONS = [
    "person_character",
    "archetype",
    "body",
    "anatomy",
    "genital_state",
    "pose_action",
    "solo_position",
    "solo_practice",
    "toy",
    "object",
    "food",
    "clothing",
    "scene_location",
    "lighting_camera",
    "skin_quality",
    "face",
    "grooming",
    "hair",
    "accessory",
    "framing",
    "bdsm",
]
LOCATIONS = 24  # preset count, examples generated manually, seed 42
LIGHTING = 20  # preset count, examples generated manually, seed 42

# 3D viewer: procedural ellipsoid mannequin fallback (no download/CDN/GPU),
# real path Blender 5.3 + MakeHuman/MPFB -> base_body.glb morph targets +
# morph-map.json, locally vendored Three.js GLTFLoader/OrbitControls.
VIEWER = {
    "fallback": "procedural ellipsoid mannequin, drag yaw/pitch, zoom",
    "views": ["front", "side", "back", "top", "bottom"],
    "zoom_targets": ["breasts", "butt", "mons", "full_body"],
    "real_path": "Blender 5.3 + MPFB adult base mesh, named shape keys, "
    "C:\\AI\\qwen4-stack\\character-3d\\base_body.glb + morph-map.json",
    "tools": "Blender 5.3, ArtCraft TextureCraft/MaterialCraft/SolidCraft",
}

BASES = {
    "image": [
        "MOSS/Jib Turbo + B2 encoder",
        "Krea2 Moody",
        "SDXL mop/DirtyRealism",
        "Qwen-Image-2.1",
        "Flux3",
    ],
    "video": ["Wan", "FramePack", "Yue2 (CC BY-NC)"],
    "3d": ["Blender 5.3 MPFB", "ArtCraft SolidCraft/CADCraft"],
}


def slider_step(value: int) -> int:
    """Map slider 0-30 onto 15 prompt/config steps (0-14)."""
    value = max(SLIDER_MIN, min(SLIDER_MAX, int(value)))
    return round(value / SLIDER_MAX * (SLIDER_STEPS - 1))


def slider_prompt(slider: Slider, value: int) -> str:
    step = slider_step(value)
    if step <= 2:
        return slider.low
    if step >= SLIDER_STEPS - 3:
        return slider.high
    return f"{slider.label.lower()} level {step + 1} of {SLIDER_STEPS}"


def morph_influences(values: dict) -> dict:
    """Slider values -> GLB morphTargetInfluences (0.0-1.0)."""
    out = {}
    for s in SLIDERS:
        if s.morph and s.key in values:
            out[s.morph] = round(max(0, min(30, values[s.key])) / 30, 3)
    return out


@dataclass
class EditorState:
    media: str = "image"  # image | video | 3d
    category: str = "realistic"  # realistic|animation|manga|adult
    subcategory: str = ""  # hentai | bdsm (only under adult)
    country: str = ""
    country_mix: str = ""
    age_key: str = ""
    characters: list = field(default_factory=list)  # names, multiple allowed
    sliders: dict = field(default_factory=dict)  # key -> 0..30
    body_hair: dict = field(default_factory=dict)  # zone -> level
    tags: dict = field(default_factory=dict)  # dimension -> [tags]
    bdsm: bool = False
    bdsm_intensity: int = 0
    seed: int = SEED_DEFAULT


def validate(state: EditorState) -> list:
    problems = []
    if state.media not in MEDIA_TARGETS:
        problems.append(f"unknown media target: {state.media}")
    cat = CATEGORIES.get(state.category)
    if cat is None:
        problems.append(f"unknown category: {state.category}")
    elif state.subcategory and state.subcategory not in cat["sub"]:
        problems.append(f"{state.subcategory} is not under {state.category}")
    if state.country and state.country not in COUNTRIES:
        problems.append(f"unknown country: {state.country}")
    for key, value in state.sliders.items():
        if key not in {s.key for s in SLIDERS}:
            problems.append(f"unknown slider: {key}")
        elif not SLIDER_MIN <= value <= SLIDER_MAX:
            problems.append(f"slider {key} out of range: {value}")
    for zone, level in state.body_hair.items():
        if zone not in BODY_HAIR_ZONES or level not in BODY_HAIR_LEVELS:
            problems.append(f"invalid body-hair entry: {zone}={level}")
    return problems


def build_plan(state: EditorState) -> dict:
    """Ordered scene prompt plan (not tag soup) + chain + morphs. Dry-run."""
    problems = validate(state)
    chars = [c for c in CHARACTERS if c.name in state.characters]
    subject = []
    if state.age_key in AGE_EXPANSIONS:
        subject.append(AGE_EXPANSIONS[state.age_key])
    if state.country:
        subject.append(f"{state.country} woman")
        if state.country_mix:
            subject.append(f"mixed with {state.country_mix}")
    subject += [c.trigger or c.name for c in chars]
    body = [
        slider_prompt(s, state.sliders[s.key])
        for s in SLIDERS
        if s.key in state.sliders
    ]
    hair = [
        f"{zone.replace('_', ' ')} {level}" for zone, level in state.body_hair.items()
    ]
    prompt_parts = subject + body + hair
    if state.bdsm:
        prompt_parts.append("BDSM roleplay")
    return {
        "module": "slider-character-editor",
        "purpose": "generation input only, no training",
        "media": state.media,
        "category": state.category,
        "subcategory": state.subcategory or None,
        "adult": CATEGORIES[state.category]["adult"],
        "seed": state.seed,
        "bases": BASES[state.media],
        "characters": [asdict(c) for c in chars],
        "country_support": REGION_SUPPORT.get(state.country, []),
        "ordered_prompt": ", ".join(prompt_parts),
        "morph_influences": morph_influences(state.sliders),
        "viewer": VIEWER if state.media == "3d" else None,
        "problems": problems,
        "execution": "dry-run plan; generation is a confirmed Suite action "
        "behind GPU lock, manual start only",
        "obsidian_required": OBSIDIAN_REQUIRED,
    }


ACTIONS = [
    {
        "id": f"editor.{name}",
        "ui": True,
        "cli": True,
        "mcp": True,
        "api": True,
        "safety": safety,
    }
    for name, safety in [
        ("state_read", "read"),
        ("state_update", "confirm"),
        ("characters_list", "read"),
        ("sliders_list", "read"),
        ("plan_build", "read"),
        ("morph_export", "confirm"),
        ("generate_image", "confirm+gpu_lock"),
        ("generate_video", "confirm+gpu_lock"),
        ("export_3d", "confirm+gpu_lock"),
        ("preset_save", "confirm"),  # presets are versioned, never deleted
    ]
]


def self_test() -> dict:
    checks = []

    def check(name, ok):
        checks.append({"name": name, "ok": bool(ok)})

    check("seed_default_42", SEED_DEFAULT == 42)
    check("realistic_not_adult", not CATEGORIES["realistic"]["adult"])
    check(
        "animation_separate_not_adult",
        "animation" in CATEGORIES and not CATEGORIES["animation"]["adult"],
    )
    check("manga_not_adult", not CATEGORIES["manga"]["adult"])
    check("hentai_bdsm_under_adult", CATEGORIES["adult"]["sub"] == ["hentai", "bdsm"])
    check("slider_0_30_to_15_steps", slider_step(0) == 0 and slider_step(30) == 14)
    check(
        "breast_0_flat_30_gigantic",
        "flat" in slider_prompt(SLIDERS[0], 0)
        and "gigantic" in slider_prompt(SLIDERS[0], 30),
    )
    check("body_hair_zones_11", len(BODY_HAIR_ZONES) == 11)
    check(
        "characters_age_18_99",
        all(18 <= c.age_min <= c.age_max <= 99 for c in CHARACTERS),
    )
    plan = build_plan(
        EditorState(
            media="video",
            category="adult",
            subcategory="hentai",
            country="Turkey",
            age_key="teen",
            characters=["Veya Yasmin"],
            sliders={"breast_size": 30, "butt_size": 15},
            body_hair={"pubic_top_mons": "natural"},
        )
    )
    check("plan_no_problems", plan["problems"] == [])
    check("plan_morphs", plan["morph_influences"].get("breast_size") == 1.0)
    check("no_training_here", "no training" in plan["purpose"])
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
    sub.add_parser("characters")
    p = sub.add_parser("plan")
    p.add_argument("--media", default="image", choices=MEDIA_TARGETS)
    p.add_argument("--category", default="realistic")
    p.add_argument("--subcategory", default="")
    p.add_argument("--country", default="")
    p.add_argument("--age", default="", dest="age_key")
    args = parser.parse_args()
    if args.cmd == "self-test":
        result = self_test()
        print(json.dumps(result, indent=2, ensure_ascii=False))
        return 0 if result["passed"] == result["total"] else 1
    if args.cmd == "characters":
        print(json.dumps([asdict(c) for c in CHARACTERS], indent=2, ensure_ascii=False))
        return 0
    state = EditorState(
        media=args.media,
        category=args.category,
        subcategory=args.subcategory,
        country=args.country,
        age_key=args.age_key,
    )
    print(json.dumps(build_plan(state), indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
