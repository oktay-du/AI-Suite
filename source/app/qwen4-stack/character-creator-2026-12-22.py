"""Character Creator for AI Suite.

English source language. Static planning/registry module only:
no GPU work, no downloads, no deletion, no program start.
Runtime generation/training stays a confirmed Suite action behind GPU lock.
"""

from __future__ import annotations

import argparse
import json
from dataclasses import asdict, dataclass, field

SEED_DEFAULT = 42
OBSIDIAN_REQUIRED = True
AGE_MIN, AGE_MAX = 18, 99
SLIDER_MIN, SLIDER_MAX, SLIDER_STEPS = 0, 30, 15

# --- Countries / broad ethnicity -------------------------------------------
# Persistent dropdown + optional mix dropdown. Exact country LoRA/character
# is checked on the right (Visual-Studio-Installer style); missing country
# falls back to prompt plus similar-region support.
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
# Similar-region support examples when no exact country module exists.
REGION_SUPPORT = {
    "Turkey": ["Arab", "Kazakhstan", "Mongolia"],
    "Iran": ["Arab", "Afghanistan"],
    "Japan": ["Korea", "China"],
}


# --- Characters -------------------------------------------------------------
# Graphical selection: preview image, name, adult age estimate, country,
# broad ethnicity, trigger, strength, description. Classification order:
# Civitai/Obsidian description first, AI preview-image analysis second.
# Explicit model-card age wins; unknown age stays 18-99.
@dataclass
class Character:
    name: str
    country: str = ""
    ethnicity: str = ""
    trigger: str = ""
    strength: float = 0.9
    age_min: int = AGE_MIN
    age_max: int = AGE_MAX
    age_source: str = "unknown"
    description: str = ""
    preview: str = ""
    base: str = "Krea2/MOSS"
    installed: bool | None = None  # None = unverified, never guess


CHARACTERS = [
    Character(
        "Veya Yasmin",
        "Turkey",
        "Middle Eastern",
        "veya yasmin",
        0.90,
        20,
        24,
        "model card: early 20s",
        "Sunlit Turkish Lifestyle, Krea 2 / MOSS",
    ),
    Character(
        "Turkey WATW",
        "Turkey",
        "Middle Eastern",
        "",
        0.9,
        description="TurkeyK2T country module",
    ),
    Character(
        "SM Azra",
        "Turkey",
        "Middle Eastern",
        "SM_Azra",
        0.9,
        20,
        29,
        "estimate",
        "candidate, installation unverified",
        installed=None,
    ),
    Character(
        "Iran WATW",
        "Iran",
        "Middle Eastern",
        "",
        0.9,
        description="IranK2T country module",
    ),
    Character(
        "Japan WATW", "Japan", "Asian", "", 0.9, description="JapanK2T country module"
    ),
    Character("Noor", "", "Middle Eastern", "", 0.9, 30, 40, "estimate"),
    Character(
        "Ebony",
        "",
        "Ebony",
        "",
        0.9,
        description="favourite, almost always very good with the "
        "reference prompt, especially demonstrating opening",
    ),
    Character(
        "Rlyasha",
        "",
        "Mixed",
        "",
        0.9,
        description="provisional classification, preview to verify",
    ),
    Character(
        "Denali",
        "",
        "White/European",
        "",
        0.9,
        description="provisional classification, preview to verify",
    ),
]

# --- Age expansions (adults only) ------------------------------------------
AGE_EXPANSIONS = {
    "teen": {
        "age": 18,
        "prompt": "18-year-old adult, young, innocent, petite, youthful adult",
        "extras": ["teen LoRAs", "frequently dental braces"],
    },
    "college_teen": {
        "age": (18, 22),
        "prompt": "18-to-22-year-old adult college girl, young adult, youthful, petite",
        "extras": [
            "frequently colored two-tone Harley-Quinn-style hair",
            "nose piercing",
        ],
    },
    "milf": {"age": 35, "prompt": "35-year-old, middle-aged, well-rounded"},
    "granny": {"age": 50, "prompt": "50-year-old, mature, well-rounded"},
}

# --- Tag catalog (dimensions, Visual-Studio-Installer style) ---------------
# Left: workloads/tags. Right: Installation details, included checked,
# optional unchecked. Only simultaneous same-dimension values conflict;
# conflict auto-unchecks the weaker module with popup + override.
# Anatomy, clothing state, pose/action, genital state, scene, lighting,
# framing and quality are separate dimensions and combine sequentially.
TAG_DIMENSIONS = {
    "person_character": ["character LoRA", "multiple person LoRAs"],
    "archetype": [
        "tomboy",
        "nerd",
        "prostitute look",
        "high class escort",
        "stripper",
        "goth",
        "emo",
        "hijabi",
        "nun",
        "teacher",
        "nurse",
        "maid",
        "secretary",
        "businesswoman",
        "cheerleader",
        "athlete",
        "gamer",
        "e-girl",
        "alt",
        "punk",
        "biker",
        "cowgirl",
        "princess",
        "queen",
        "witch",
        "vampire",
        "angel",
        "demon",
        "catgirl",
        "bunny",
        "housewife",
        "librarian",
        "waitress",
        "bartender",
        "influencer",
        "model",
        "pornstar",
        "camgirl",
        "onlyfans",
        "bimbo",
        "girl-next-door",
        "shy",
        "nympho",
        "cosplay",
        "goddess",
        "femdom",
        "dominatrix",
    ],
    "body": [
        "BBW",
        "SSBBW",
        "chubby",
        "curvy",
        "plumper",
        "spinner",
        "petite",
        "slim",
        "skinny",
        "athletic",
        "muscular",
        "tall",
        "giantess",
        "amazon",
        "PAWG",
        "busty",
        "flat chested",
        "saggy",
        "perky",
    ],
    "anatomy": ["innie", "meaty labia", "big labia", "big clit", "puffy nipples"],
    "genital_state": ["open", "spread", "gaping", "closed"],
    "pose_action": [
        "doggy",
        "bend over",
        "kneeling",
        "standing",
        "POV",
        "voyeur",
        "facesitting",
    ],
    "solo_practice": ["fingering", "rubbing", "fisting"],
    "toy": ["dildo", "vibrator", "butt plug", "speculum", "pump"],
    "object": [
        "hairbrush",
        "electric toothbrush",
        "deodorant",
        "bottle",
        "showerhead",
        "pillow",
    ],
    "food": [
        "cucumber",
        "banana",
        "carrot",
        "zucchini",
        "eggplant",
        "corn",
        "sausage",
        "pickle",
        "melon",
    ],
    "hair": ["pigtails", "twintails", "ponytail", "braids", "hairy bush", "shaved"],
    "face": [
        "ugly face",
        "beautiful face",
        "cute face",
        "sexy face",
        "acne",
        "clear skin",
        "makeup",
        "dental braces",
        "metal braces",
        "colored braces",
    ],
    "accessory": [
        "anklet",
        "necklace",
        "choker",
        "earrings",
        "glasses",
        "watch",
        "ring",
        "foot",
        "latex",
        "leather",
        "nylon",
        "pantyhose",
        "fishnet",
        "heels",
        "corset",
        "oiled",
    ],
    "scene_location": [
        "garage",
        "bedroom",
        "hospital",
        "adult classroom",
        "car",
        "hell",
        "heaven",
        "living room",
        "beach",
        "desert",
        "water",
        "pool",
        "concrete",
        "forest",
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
    ],
    "lighting_camera": [
        "studio",
        "camera flash",
        "sunlight",
        "moonlight",
        "night vision",
        "candle",
        "neon",
        "red",
        "blue",
        "back light",
        "rim light",
        "overcast",
        "sunset",
        "sunrise",
        "fluorescent",
        "TV",
        "fire",
        "underwater",
        "spot",
        "laser",
    ],
    "skin_quality": [
        "messy",
        "clean",
        "spotless",
        "freckles",
        "tan lines",
        "moles",
        "scars",
        "tattoos",
    ],
    "bdsm": [
        "BDSM roleplay",
        "bondage",
        "bound",
        "forced orgasm roleplay",
        "whipped",
        "scratches",
        "redness",
        "fake blood",
        "bruises",
        "fear expression",
        "smeared lipstick",
        "smeared eye makeup",
        "tears",
        "rope marks",
        "handcuffs",
        "collar",
        "blindfold",
        "gag",
        "spanking marks",
        "dominant",
        "submissive",
    ],
}
# BDSM: toggle + intensity, prompt wording simply "BDSM roleplay",
# no consensual/staged explanatory wording in the prompt.
BDSM = {
    "toggle": False,
    "intensity": 0,
    "prompt": "BDSM roleplay",
    "support": "bruises LoRA",
}

# --- Sliders 0-30 -> 15 prompt/config steps --------------------------------
# Each axis maps to prompt wording, slider LoRA (base-compatible only),
# 3D morph, material/texture where applicable. Indirect LoRA support
# counts (thick/phat/detailed-vulva/stubble can support large mons pubis).
SLIDERS = {
    "breast_size": {
        "low": "completely flat chest",
        "mid": "medium natural breasts",
        "high": "gigantic breasts",
        "lora": {
            "Krea2": "BreastSlider-KREA2-v2.safetensors",
            "MOSS": "Moss-BreastSlider-v2.safetensors",
            "Wan": "Wan2.2_breast_slider_v2_low_noise.safetensors",
        },
        "morph": "breast_size",
    },
    "butt_size": {
        "low": "flat small butt",
        "mid": "natural round butt",
        "high": "huge butt",
        "lora": {
            "MOSS": "Moss-AssSlider-v1.safetensors",
            "Wan": "wan2.2_ass_slider_v1_low_noise.safetensors",
        },
        "morph": "butt_size",
    },
    "height": {
        "low": "very short petite adult",
        "mid": "average height",
        "high": "very tall long-legged adult",
        "morph": "height",
    },
    "weight": {
        "low": "very slim",
        "mid": "balanced natural weight",
        "high": "very heavy full body",
        "lora": {
            "MOSS": "weight_slider_moss_v5_100.safetensors",
            "Krea2": "WeightSlider-KREA2_v2.safetensors",
            "Wan": "Wan2.2_skinny_fat_slider_v1_low_noise.safetensors",
        },
        "morph": "weight",
    },
    "age": {
        "low": "18-year-old adult",
        "mid": "adult",
        "high": "mature adult",
        "lora": {"MOSS": "MOSS_age_slider.safetensors"},
        "morph": "age",
    },
    "waist": {
        "low": "very narrow waist",
        "mid": "natural waist",
        "high": "very wide waist",
        "morph": "waist",
    },
    "hips": {
        "low": "very narrow hips",
        "mid": "natural hips",
        "high": "very wide hips",
        "morph": "hips",
    },
    "thighs": {
        "low": "slim thighs",
        "mid": "natural thighs",
        "high": "very thick thighs",
        "morph": "thighs",
    },
    "belly": {
        "low": "flat firm belly",
        "mid": "soft natural belly",
        "high": "large round belly",
        "morph": "belly",
    },
    "muscle": {
        "low": "soft, no visible muscle",
        "mid": "light muscle tone",
        "high": "very muscular defined",
        "lora": {"Wan": "Wan2.2_muscle_slider_v1_high_noise.safetensors"},
        "morph": "muscle",
    },
    "areola_size": {
        "low": "tiny areolae",
        "mid": "natural areolae",
        "high": "very large areolae",
        "lora": {"MOSS": "Moss-AreolaSlider-v1.safetensors"},
        "morph": "areola_size",
    },
    "hair_length": {
        "low": "very short hair",
        "mid": "shoulder-length hair",
        "high": "very long hair",
        "morph": "hair_length",
    },
    "skin_tone": {
        "low": "very pale skin",
        "mid": "natural skin tone",
        "high": "very dark skin",
        "material": "skin_tone",
    },
    "mons": {
        "low": "flat mons pubis",
        "mid": "natural mons pubis",
        "high": "large prominent mons pubis",
        "morph": "mons",
    },
    "labia": {
        "low": "innie",
        "mid": "natural labia",
        "high": "outie, meaty labia",
        "morph": "labia",
    },
    "tight_loose": {
        "low": "tight",
        "mid": "natural",
        "high": "loose",
        "morph": "tight_loose",
    },
    "clit_size": {
        "low": "small clit",
        "mid": "natural clit",
        "high": "big clit",
        "morph": "clit_size",
    },
    "wetness": {
        "low": "dry",
        "mid": "slightly wet",
        "high": "very wet",
        "lora": {"MOSS": "Moss-WetnessSlider-v1.safetensors"},
        "material": "wetness",
    },
    "skin_gloss": {
        "low": "matte skin",
        "mid": "natural sheen",
        "high": "oiled glossy skin",
        "material": "skin_gloss",
    },
    "freckles": {
        "low": "no freckles",
        "mid": "light freckles",
        "high": "dense freckles",
        "texture": "freckles",
    },
    "makeup": {
        "low": "no makeup",
        "mid": "natural makeup",
        "high": "heavy glam makeup",
        "texture": "makeup",
    },
}
# Separate detailed body-hair zones: smooth -> stubble -> natural -> bush.
BODY_HAIR_ZONES = [
    "pubic_top_mons",
    "around_vagina",
    "around_anus",
    "armpits",
    "arms",
    "belly_trail",
    "lower_butt_fuzz_crease",
    "legs",
    "back",
    "chest",
    "facial_fuzz",
]
BODY_HAIR_STEPS = ["smooth", "stubble", "natural", "full bush/unshaved"]
BODY_HAIR_PRESETS = {"amateur_hair": 2, "smooth": 0, "full_bush": 3}
FACE_OPTIONS = {
    "face_shape": ["oval", "round", "heart", "square", "long"],
    "eye_color": ["brown", "blue", "green", "grey", "hazel", "amber"],
    "lip_shape": ["thin", "natural", "full", "very full"],
    "nose_shape": ["small", "natural", "straight", "upturned", "broad"],
    "hair_color": ["black", "brown", "blonde", "red", "two-tone colored"],
    "hair_texture": ["straight", "wavy", "curly", "coily"],
    "piercing": ["none", "nose", "ear", "navel", "nipple", "multiple"],
    "nail_length": ["short", "natural", "long"],
    "posture": ["slouched", "upright", "arched model posture"],
    "shoulder_width": ["narrow", "natural", "broad"],
    "neck_length": ["short", "natural", "long"],
}


def slider_step(value: int) -> int:
    """Map UI slider 0-30 to one of 15 prompt/config steps (0-14)."""
    if not SLIDER_MIN <= value <= SLIDER_MAX:
        raise ValueError(f"slider out of range 0-30: {value}")
    return round(value / SLIDER_MAX * (SLIDER_STEPS - 1))


def slider_prompt(axis: str, value: int) -> str:
    spec = SLIDERS[axis]
    step = slider_step(value)
    if step <= 4:
        return spec["low"]
    if step >= 10:
        return spec["high"]
    return spec["mid"]


# --- 3D creator --------------------------------------------------------------
# Right side scrollable, realtime, drag yaw/pitch, views front/side/back/
# top/bottom, zoom breasts/butt/mons/full body. Procedural ellipsoid
# mannequin fallback (browser-generated, no download/CDN/GPU).
# Real model path: Blender (newest, 5.3) + MakeHuman/MPFB adult base mesh,
# named shape keys -> base_body.glb morph targets + morph-map.json,
# locally vendored Three.js GLTFLoader/OrbitControls morphTargetInfluences.
# SMPL-X is not default (registration / non-commercial research licence).
MODEL_3D = {
    "fallback": "procedural ellipsoid mannequin, drag yaw/pitch, zoom",
    "real_path": "Blender 5.3 + MakeHuman/MPFB adult base mesh, named "
    "shape keys, morph targets",
    "glb": r"C:\AI\qwen4-stack\character-3d\base_body.glb",
    "morph_map": r"C:\AI\qwen4-stack\character-3d\morph-map.json",
    "viewer": "locally vendored Three.js GLTFLoader/OrbitControls",
    "views": ["front", "side", "back", "top", "bottom"],
    "zoom_targets": ["breasts", "butt", "mons", "full body"],
    "materials": [
        "hair",
        "eye",
        "skin",
        "tattoos",
        "body hair",
        "piercings",
        "wetness",
        "gloss",
    ],
    "not_default": "SMPL-X (registration, non-commercial research licence)",
    "verified": False,  # MPFB/base mesh not yet runtime-verified
}


def morph_influences(sliders: dict[str, int]) -> dict[str, float]:
    """Slider values -> GLB morphTargetInfluences (0.0-1.0)."""
    out = {}
    for axis, value in sliders.items():
        morph = SLIDERS.get(axis, {}).get("morph")
        if morph:
            out[morph] = round(slider_step(value) / (SLIDER_STEPS - 1), 4)
    return out


# --- Character config / prompt ----------------------------------------------
@dataclass
class CharacterConfig:
    name: str = ""
    country: str = ""
    country_mix: str = ""
    ethnicity: str = ""
    age: int = 25
    age_tag: str = ""  # teen / college_teen / milf / granny
    tags: dict = field(default_factory=dict)  # dimension -> [tags]
    sliders: dict = field(default_factory=dict)  # axis -> 0..30
    body_hair: dict = field(default_factory=dict)  # zone -> 0..3
    face: dict = field(default_factory=dict)
    characters: list = field(default_factory=list)  # selected LoRA names
    bdsm: bool = False
    bdsm_intensity: int = 0
    seed: int = SEED_DEFAULT

    def validate(self) -> list[str]:
        errors = []
        if not AGE_MIN <= self.age <= AGE_MAX:
            errors.append(f"age must be adult {AGE_MIN}-{AGE_MAX}")
        if self.country and self.country not in COUNTRIES:
            errors.append(f"unknown country: {self.country}")
        if self.country_mix and self.country_mix not in COUNTRIES:
            errors.append(f"unknown country mix: {self.country_mix}")
        for axis, value in self.sliders.items():
            if axis not in SLIDERS:
                errors.append(f"unknown slider: {axis}")
            elif not SLIDER_MIN <= value <= SLIDER_MAX:
                errors.append(f"slider {axis} out of range 0-30")
        for zone, step in self.body_hair.items():
            if zone not in BODY_HAIR_ZONES:
                errors.append(f"unknown body-hair zone: {zone}")
            elif not 0 <= step < len(BODY_HAIR_STEPS):
                errors.append(f"body-hair {zone} step out of range")
        for dim, tags in self.tags.items():
            if dim not in TAG_DIMENSIONS:
                errors.append(f"unknown tag dimension: {dim}")
            else:
                for tag in tags:
                    if tag not in TAG_DIMENSIONS[dim]:
                        errors.append(f"unknown tag {dim}: {tag}")
        return errors

    def country_support(self) -> dict:
        exact = [c.name for c in CHARACTERS if c.country == self.country]
        return {
            "country": self.country,
            "mix": self.country_mix,
            "exact_modules": exact,
            "fallback_support": [] if exact else REGION_SUPPORT.get(self.country, []),
            "rule": "exact country LoRA/character checked right, "
            "otherwise prompt plus similar-region support",
        }

    def prompt(self) -> str:
        """Ordered scene prompt, not tag soup. Subject/body/hair/clothing,
        one main pose/action, anatomy/state, object, scene, lighting/
        camera, quality last. Short ~90 words, full up to ~170."""
        parts = []
        if self.age_tag in AGE_EXPANSIONS:
            parts.append(AGE_EXPANSIONS[self.age_tag]["prompt"])
        else:
            parts.append(f"{self.age}-year-old adult woman")
        if self.country:
            mix = f" mixed with {self.country_mix}" if self.country_mix else ""
            parts.append(f"{self.country}{mix} appearance")
        if self.ethnicity:
            parts.append(self.ethnicity)
        for axis in (
            "breast_size",
            "butt_size",
            "height",
            "weight",
            "waist",
            "hips",
            "muscle",
            "hair_length",
            "skin_tone",
        ):
            if axis in self.sliders:
                parts.append(slider_prompt(axis, self.sliders[axis]))
        for dim in (
            "archetype",
            "body",
            "pose_action",
            "solo_practice",
            "anatomy",
            "genital_state",
            "toy",
            "object",
            "food",
            "hair",
            "face",
            "accessory",
            "scene_location",
            "lighting_camera",
            "skin_quality",
        ):
            parts.extend(self.tags.get(dim, []))
        if self.bdsm:
            parts.append(BDSM["prompt"])
            parts.extend(self.tags.get("bdsm", []))
        seen, ordered = set(), []
        for part in parts:  # dedupe, keep order, never drop subject/pose
            if part.lower() not in seen:
                seen.add(part.lower())
                ordered.append(part)
        return ", ".join(ordered)

    def plan(self, base: str = "MOSS") -> dict:
        errors = self.validate()
        slider_loras = {
            axis: SLIDERS[axis]["lora"][base]
            for axis in self.sliders
            if base in SLIDERS.get(axis, {}).get("lora", {})
        }
        return {
            "dry_run": True,
            "errors": errors,
            "base": base,
            "seed": self.seed,
            "prompt": self.prompt(),
            "country_support": self.country_support(),
            "selected_characters": [
                asdict(c) for c in CHARACTERS if c.name in self.characters
            ],
            "slider_loras_base_compatible_only": slider_loras,
            "morph_influences": morph_influences(self.sliders),
            "model_3d": MODEL_3D,
            "obsidian_required": OBSIDIAN_REQUIRED,
            "category_storage": ["Obsidian", "Learning", "Automation", "Reports"],
            "note": "generation/training only as confirmed Suite action "
            "behind GPU lock; trainer via LU/Unsloth, own "
            "characters trainable from images",
        }


ACTIONS = [
    {
        "id": f"character.{name}",
        "safety": safety,
        "interfaces": ["ui", "cli", "mcp", "api"],
    }
    for name, safety in [
        ("catalog", "read"),
        ("tags", "read"),
        ("sliders", "read"),
        ("countries", "read"),
        ("plan", "read"),
        ("prompt", "read"),
        ("morph_map", "read"),
        ("generate", "confirm+gpu_lock"),
        ("train", "confirm+gpu_lock"),
        ("export_3d", "confirm"),
    ]
]


def self_test() -> dict:
    checks = []
    checks.append(slider_step(0) == 0 and slider_step(30) == 14)
    checks.append(slider_prompt("breast_size", 0) == "completely flat chest")
    checks.append(slider_prompt("breast_size", 30) == "gigantic breasts")
    cfg = CharacterConfig(
        country="Turkey",
        age_tag="teen",
        sliders={"breast_size": 30, "butt_size": 15},
        tags={"anatomy": ["innie"], "genital_state": ["open"]},
        characters=["Veya Yasmin"],
        bdsm=True,
    )
    plan = cfg.plan("MOSS")
    checks.append(plan["errors"] == [])
    checks.append("18-year-old adult" in plan["prompt"])
    checks.append("BDSM roleplay" in plan["prompt"])
    checks.append(plan["seed"] == 42 and plan["dry_run"] is True)
    checks.append("Veya Yasmin" in plan["country_support"]["exact_modules"])
    checks.append(plan["morph_influences"]["breast_size"] == 1.0)
    checks.append(CharacterConfig(age=17).validate() != [])
    checks.append(len(COUNTRIES) == 36 and len(BODY_HAIR_ZONES) == 11)
    checks.append(len(ACTIONS) == 10)
    checks.append(all(c.age_min >= 18 for c in CHARACTERS))
    return {"ok": all(checks), "checks": len(checks), "passed": sum(checks)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "command",
        nargs="?",
        default="self-test",
        choices=["self-test", "catalog", "plan"],
    )
    parser.add_argument("--country", default="Turkey")
    parser.add_argument("--age-tag", default="")
    args = parser.parse_args()
    if args.command == "catalog":
        print(
            json.dumps(
                {
                    "countries": COUNTRIES,
                    "characters": [asdict(c) for c in CHARACTERS],
                    "tag_dimensions": TAG_DIMENSIONS,
                    "sliders": list(SLIDERS),
                },
                ensure_ascii=False,
                indent=2,
            )
        )
    elif args.command == "plan":
        print(
            json.dumps(
                CharacterConfig(country=args.country, age_tag=args.age_tag).plan(),
                ensure_ascii=False,
                indent=2,
            )
        )
    else:
        print(
            json.dumps(
                {
                    "self_test": self_test(),
                    "countries": len(COUNTRIES),
                    "characters": len(CHARACTERS),
                    "sliders": len(SLIDERS),
                    "tag_dimensions": len(TAG_DIMENSIONS),
                    "actions": len(ACTIONS),
                },
                ensure_ascii=False,
                indent=2,
            )
        )
