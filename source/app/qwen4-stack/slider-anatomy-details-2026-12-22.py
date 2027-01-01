"""Detailed anatomy sliders for the Slider Character Editor (adult characters).

English source language. Static registry/planning module only:
no GPU work, no downloads, no deletion, no program start.
Every character is an adult 18-99. Real presets use slider range 0-30
mapped to 15 prompt/config steps; animated presets may use the extended
anime range -10..50 with more extreme, unrealistic proportions.

This module adds the fine anatomy detail user asked for on top of the
expanded slider set: mons pubis (Liebeshuegel), labia sizes, inner labia,
opening size, tight/loose, clit size, cameltoe, meat curtains, and a
separate natural-colour slider per body part, from black through
dark brown, brown, mauve, pink and light pink to almost white.
"""

from __future__ import annotations

import json
import sys
from dataclasses import asdict, dataclass

SEED_DEFAULT = 42
OBSIDIAN_MANDATORY = True
REAL_RANGE = (0, 30)
ANIME_RANGE = (-10, 50)
PROMPT_STEPS = 15

# ---------------------------------------------------------------------------
# Natural colour scale shared by every per-part colour slider.
# Slider 0 = black, 30 = almost white, natural tones only in between.
# ---------------------------------------------------------------------------
NATURAL_COLOUR_SCALE = (
    "black",
    "very dark brown",
    "dark brown",
    "brown",
    "warm brown",
    "dusky mauve",
    "mauve",
    "muted rose",
    "rose",
    "pink",
    "light pink",
    "pale pink",
    "very pale pink",
    "almost white",
)


def colour_name(value: float, kind: str = "real") -> str:
    """Map a colour slider value onto the natural colour scale."""
    lo, hi = ANIME_RANGE if kind == "animated" else REAL_RANGE
    clamped = max(lo, min(hi, value))
    ratio = (clamped - lo) / (hi - lo)
    index = round(ratio * (len(NATURAL_COLOUR_SCALE) - 1))
    return NATURAL_COLOUR_SCALE[index]


def prompt_step(value: float, kind: str = "real") -> int:
    """Map a slider value onto one of 15 prompt/config steps (0-14)."""
    lo, hi = ANIME_RANGE if kind == "animated" else REAL_RANGE
    clamped = max(lo, min(hi, value))
    ratio = (clamped - lo) / (hi - lo)
    return min(PROMPT_STEPS - 1, int(ratio * PROMPT_STEPS))


@dataclass(frozen=True)
class AnatomySlider:
    """One detailed anatomy slider with prompt wording per extreme."""

    key: str
    label_de: str
    label_en: str
    low_prompt: str
    mid_prompt: str
    high_prompt: str
    anime_extreme_prompt: str
    group: str


# ---------------------------------------------------------------------------
# Shape / size sliders
# ---------------------------------------------------------------------------
ANATOMY_SLIDERS = (
    AnatomySlider(
        "mons_pubis_size",
        "Liebeshügel Größe",
        "mons pubis size",
        "flat mons pubis",
        "softly rounded mons pubis",
        "large prominent mons pubis, pronounced Venus mound",
        "extremely exaggerated mons pubis",
        "mons",
    ),
    AnatomySlider(
        "mons_pubis_height",
        "Liebeshügel Höhe",
        "mons pubis height",
        "low flat mons",
        "natural mons height",
        "high raised mons pubis",
        "towering exaggerated mons",
        "mons",
    ),
    AnatomySlider(
        "mons_pubis_fullness",
        "Liebeshügel Fülle",
        "mons pubis fullness",
        "lean mons",
        "soft full mons",
        "very plump fatty mons pubis",
        "overflowing plump mons",
        "mons",
    ),
    AnatomySlider(
        "labia_majora_size",
        "Äußere Labien Größe",
        "outer labia size",
        "small flat outer labia",
        "natural outer labia",
        "large full outer labia",
        "hugely exaggerated outer labia",
        "labia",
    ),
    AnatomySlider(
        "labia_majora_fullness",
        "Äußere Labien Fülle",
        "outer labia fullness",
        "thin outer labia",
        "softly padded outer labia",
        "thick meaty outer labia",
        "extremely thick meaty labia",
        "labia",
    ),
    AnatomySlider(
        "labia_minora_size",
        "Innere Labien Größe",
        "inner labia size",
        "tiny hidden inner labia",
        "small inner labia peeking out",
        "large protruding inner labia",
        "very long exaggerated inner labia",
        "labia",
    ),
    AnatomySlider(
        "labia_minora_length",
        "Innere Labien Länge",
        "inner labia length",
        "short inner labia",
        "medium inner labia length",
        "long dangling inner labia",
        "extremely long inner labia",
        "labia",
    ),
    AnatomySlider(
        "meat_curtains",
        "Meat Curtains",
        "meat curtains",
        "no protrusion, neat innie",
        "slight inner labia protrusion",
        "pronounced meat curtains, long hanging inner labia",
        "extreme meat curtains",
        "labia",
    ),
    AnatomySlider(
        "labia_asymmetry",
        "Labien Asymmetrie",
        "labia asymmetry",
        "perfectly symmetric labia",
        "slightly asymmetric labia",
        "clearly asymmetric labia, one side longer",
        "strongly asymmetric labia",
        "labia",
    ),
    AnatomySlider(
        "innie_outie",
        "Innie / Outie",
        "innie to outie",
        "tight closed innie",
        "soft innie with slight peek",
        "full outie, inner labia outside",
        "extreme outie presentation",
        "labia",
    ),
    AnatomySlider(
        "vaginal_opening_size",
        "Öffnung Größe",
        "opening size",
        "tiny closed opening",
        "natural small opening",
        "large open opening",
        "exaggerated gaping opening",
        "opening",
    ),
    AnatomySlider(
        "tight_loose",
        "Eng / Locker",
        "tight to loose",
        "very tight",
        "natural tightness",
        "loose and relaxed",
        "extremely loose",
        "opening",
    ),
    AnatomySlider(
        "gaping",
        "Gaping",
        "gaping",
        "fully closed",
        "slightly parted",
        "clearly gaping open",
        "extreme gaping",
        "opening",
    ),
    AnatomySlider(
        "clit_size",
        "Klitoris Größe",
        "clitoris size",
        "tiny hidden clitoris",
        "small visible clitoris",
        "large prominent clitoris",
        "hugely exaggerated clitoris",
        "clitoris",
    ),
    AnatomySlider(
        "clit_hood",
        "Klitorisvorhaut",
        "clitoral hood",
        "clitoris fully exposed, no hood",
        "natural clitoral hood",
        "large hood covering clitoris",
        "exaggerated hood",
        "clitoris",
    ),
    AnatomySlider(
        "clit_protrusion",
        "Klitoris Hervorstehen",
        "clitoris protrusion",
        "clitoris flush",
        "clitoris slightly protruding",
        "clitoris strongly protruding",
        "extreme protrusion",
        "clitoris",
    ),
    AnatomySlider(
        "cameltoe",
        "Cameltoe",
        "cameltoe",
        "smooth flat front, no cameltoe",
        "subtle cameltoe outline",
        "pronounced cameltoe through clothing",
        "extreme cameltoe outline",
        "clothing_fit",
    ),
    AnatomySlider(
        "areola_size",
        "Areola Größe",
        "areola size",
        "tiny areolae",
        "natural areolae",
        "large areolae",
        "hugely exaggerated areolae",
        "breast_detail",
    ),
    AnatomySlider(
        "areola_puffiness",
        "Areola Puffiness",
        "areola puffiness",
        "flat areolae",
        "softly raised areolae",
        "very puffy areolae",
        "extreme puffy areolae",
        "breast_detail",
    ),
    AnatomySlider(
        "nipple_size",
        "Nippel Größe",
        "nipple size",
        "tiny nipples",
        "natural nipples",
        "large long nipples",
        "exaggerated nipples",
        "breast_detail",
    ),
    AnatomySlider(
        "nipple_protrusion",
        "Nippel Hervorstehen",
        "nipple protrusion",
        "inverted nipples",
        "soft nipples",
        "hard erect protruding nipples",
        "extreme protrusion",
        "breast_detail",
    ),
    AnatomySlider(
        "wetness",
        "Wetness",
        "wetness",
        "dry",
        "slightly glistening",
        "very wet and glossy",
        "dripping wet",
        "state",
    ),
    AnatomySlider(
        "anus_size",
        "Anus Größe",
        "anus size",
        "tiny closed anus",
        "natural anus",
        "large relaxed anus",
        "exaggerated anus",
        "opening",
    ),
    AnatomySlider(
        "perineum_length",
        "Damm Länge",
        "perineum length",
        "short perineum",
        "natural perineum",
        "long perineum",
        "exaggerated perineum",
        "anatomy",
    ),
)

ANATOMY_SLIDER_KEYS = tuple(s.key for s in ANATOMY_SLIDERS)

# ---------------------------------------------------------------------------
# Per-part natural colour sliders: black -> ... -> light pink -> almost white
# ---------------------------------------------------------------------------
COLOUR_SLIDERS = (
    ("mons_colour", "Liebeshügel Farbe", "mons pubis colour"),
    ("labia_majora_colour", "Äußere Labien Farbe", "outer labia colour"),
    ("labia_minora_colour", "Innere Labien Farbe", "inner labia colour"),
    ("meat_curtains_colour", "Meat Curtains Farbe", "inner labia edge colour"),
    ("clit_colour", "Klitoris Farbe", "clitoris colour"),
    ("vaginal_opening_colour", "Öffnung Innenfarbe", "inner opening colour"),
    ("areola_colour", "Areola Farbe", "areola colour"),
    ("nipple_colour", "Nippel Farbe", "nipple colour"),
    ("anus_colour", "Anus Farbe", "anus colour"),
    ("skin_colour", "Hautfarbe", "skin colour"),
    ("pubic_hair_colour", "Schamhaar Farbe", "pubic hair colour"),
    ("lip_colour", "Lippen Farbe", "lip colour"),
)
COLOUR_SLIDER_KEYS = tuple(k for k, _de, _en in COLOUR_SLIDERS)

# Colour presets: one click sets every part colour coherently.
COLOUR_PRESETS = {
    "dark": {
        "skin_colour": 4,
        "mons_colour": 4,
        "labia_majora_colour": 3,
        "labia_minora_colour": 6,
        "clit_colour": 6,
        "areola_colour": 3,
        "nipple_colour": 3,
        "anus_colour": 3,
        "vaginal_opening_colour": 8,
        "meat_curtains_colour": 6,
        "lip_colour": 6,
        "pubic_hair_colour": 0,
    },
    "medium_brown": {
        "skin_colour": 10,
        "mons_colour": 10,
        "labia_majora_colour": 8,
        "labia_minora_colour": 13,
        "clit_colour": 13,
        "areola_colour": 8,
        "nipple_colour": 8,
        "anus_colour": 8,
        "vaginal_opening_colour": 16,
        "meat_curtains_colour": 13,
        "lip_colour": 12,
        "pubic_hair_colour": 2,
    },
    "light": {
        "skin_colour": 22,
        "mons_colour": 22,
        "labia_majora_colour": 19,
        "labia_minora_colour": 22,
        "clit_colour": 21,
        "areola_colour": 18,
        "nipple_colour": 18,
        "anus_colour": 19,
        "vaginal_opening_colour": 24,
        "meat_curtains_colour": 21,
        "lip_colour": 20,
        "pubic_hair_colour": 8,
    },
    "very_light_pink": {
        "skin_colour": 27,
        "mons_colour": 27,
        "labia_majora_colour": 25,
        "labia_minora_colour": 26,
        "clit_colour": 25,
        "areola_colour": 24,
        "nipple_colour": 24,
        "anus_colour": 25,
        "vaginal_opening_colour": 27,
        "meat_curtains_colour": 25,
        "lip_colour": 25,
        "pubic_hair_colour": 18,
    },
}

# Checkbox companions for the detailed sliders.
ANATOMY_CHECKBOXES = {
    "mons": ("flat mons", "prominent mons", "fatty mons", "high mons"),
    "labia_type": (
        "innie",
        "outie",
        "meaty labia",
        "big labia",
        "meat curtains",
        "asymmetric labia",
    ),
    "genital_state": ("closed", "open", "spread", "gaping"),
    "tightness": ("tight", "natural", "loose"),
    "clitoris": (
        "hidden clit",
        "visible clit",
        "large clit",
        "hooded clit",
        "exposed clit",
    ),
    "clothing_fit": ("cameltoe", "no cameltoe", "tight clothing front"),
    "colour_family": ("dark", "medium brown", "light", "very light pink"),
}


def slider_prompt(key: str, value: float, kind: str = "real") -> str:
    """Prompt phrase for one anatomy slider value."""
    slider = next(s for s in ANATOMY_SLIDERS if s.key == key)
    step = prompt_step(value, kind)
    if kind == "animated" and value > REAL_RANGE[1]:
        return slider.anime_extreme_prompt
    if step <= 4:
        return slider.low_prompt
    if step <= 9:
        return slider.mid_prompt
    return slider.high_prompt


def colour_prompt(key: str, value: float, kind: str = "real") -> str:
    """Prompt phrase for one per-part colour slider value."""
    label = next(en for k, _de, en in COLOUR_SLIDERS if k == key)
    return f"{colour_name(value, kind)} {label}"


def build_detail_prompt(values: dict, kind: str = "real") -> dict:
    """Build ordered prompt fragments from slider/colour values.

    Unknown keys are reported, never silently dropped. Colour preset
    name may be passed as values['colour_preset'] and is expanded first;
    explicit per-part colour values override the preset.
    """
    merged = {}
    preset = values.get("colour_preset")
    if preset:
        if preset not in COLOUR_PRESETS:
            raise ValueError(f"unknown colour preset: {preset}")
        merged.update(COLOUR_PRESETS[preset])
    merged.update({k: v for k, v in values.items() if k != "colour_preset"})

    fragments, unknown = [], []
    for key, value in merged.items():
        if key in ANATOMY_SLIDER_KEYS:
            fragments.append(slider_prompt(key, value, kind))
        elif key in COLOUR_SLIDER_KEYS:
            fragments.append(colour_prompt(key, value, kind))
        else:
            unknown.append(key)
    return {
        "kind": kind,
        "seed": SEED_DEFAULT,
        "obsidian_mandatory": OBSIDIAN_MANDATORY,
        "prompt_fragments": fragments,
        "unknown_keys": unknown,
        "values": merged,
    }


def registry() -> dict:
    """Full registry for UI/CLI/MCP/API parity."""
    return {
        "seed_default": SEED_DEFAULT,
        "obsidian_mandatory": OBSIDIAN_MANDATORY,
        "real_range": REAL_RANGE,
        "anime_range": ANIME_RANGE,
        "prompt_steps": PROMPT_STEPS,
        "natural_colour_scale": NATURAL_COLOUR_SCALE,
        "anatomy_sliders": [asdict(s) for s in ANATOMY_SLIDERS],
        "colour_sliders": [
            {"key": k, "label_de": de, "label_en": en} for k, de, en in COLOUR_SLIDERS
        ],
        "colour_presets": COLOUR_PRESETS,
        "checkboxes": ANATOMY_CHECKBOXES,
        "actions": [
            {
                "id": "slider.anatomy_registry",
                "ui": True,
                "cli": True,
                "mcp": True,
                "api": True,
                "safety": "read",
            },
            {
                "id": "slider.anatomy_prompt",
                "ui": True,
                "cli": True,
                "mcp": True,
                "api": True,
                "safety": "read",
            },
            {
                "id": "slider.colour_preset",
                "ui": True,
                "cli": True,
                "mcp": True,
                "api": True,
                "safety": "read",
            },
        ],
    }


def self_test() -> dict:
    checks = []

    def check(name, condition):
        checks.append({"name": name, "passed": bool(condition)})

    keys = set(ANATOMY_SLIDER_KEYS)
    for required in (
        "mons_pubis_size",
        "labia_majora_size",
        "labia_minora_size",
        "labia_minora_length",
        "meat_curtains",
        "vaginal_opening_size",
        "tight_loose",
        "clit_size",
        "cameltoe",
    ):
        check(f"slider {required}", required in keys)
    check("unique slider keys", len(keys) == len(ANATOMY_SLIDER_KEYS))
    check("unique colour keys", len(set(COLOUR_SLIDER_KEYS)) == len(COLOUR_SLIDER_KEYS))
    check(
        "colour scale black to almost white",
        NATURAL_COLOUR_SCALE[0] == "black"
        and NATURAL_COLOUR_SCALE[-1] == "almost white"
        and "light pink" in NATURAL_COLOUR_SCALE,
    )
    check(
        "colour mapping extremes",
        colour_name(0) == "black" and colour_name(30) == "almost white",
    )
    check("prompt steps 0-14", prompt_step(0) == 0 and prompt_step(30) == 14)
    check(
        "anime extreme wording",
        "exaggerated" in slider_prompt("mons_pubis_size", 50, "animated"),
    )
    result = build_detail_prompt(
        {
            "colour_preset": "dark",
            "mons_pubis_size": 28,
            "meat_curtains": 26,
            "cameltoe": 24,
            "tight_loose": 4,
            "labia_minora_colour": 26,
        }
    )
    check(
        "preset expanded and overridden",
        result["values"]["skin_colour"] == 4
        and result["values"]["labia_minora_colour"] == 26,
    )
    check("prompt fragments built", len(result["prompt_fragments"]) >= 10)
    check(
        "unknown keys reported",
        build_detail_prompt({"nope": 1})["unknown_keys"] == ["nope"],
    )
    check(
        "seed 42 and obsidian mandatory",
        result["seed"] == 42 and result["obsidian_mandatory"] is True,
    )
    reg = registry()
    check(
        "action parity",
        all(a["ui"] and a["cli"] and a["mcp"] and a["api"] for a in reg["actions"]),
    )
    passed = sum(1 for c in checks if c["passed"])
    return {"passed": passed, "total": len(checks), "checks": checks}


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv and argv[0] == "self-test":
        result = self_test()
        print(json.dumps(result, indent=2, ensure_ascii=False))
        return 0 if result["passed"] == result["total"] else 1
    if argv and argv[0] == "demo":
        print(
            json.dumps(
                build_detail_prompt(
                    {
                        "colour_preset": "medium_brown",
                        "mons_pubis_size": 26,
                        "labia_minora_length": 24,
                        "meat_curtains": 22,
                        "clit_size": 18,
                        "cameltoe": 20,
                        "tight_loose": 8,
                    }
                ),
                indent=2,
                ensure_ascii=False,
            )
        )
        return 0
    print(json.dumps(registry(), indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
