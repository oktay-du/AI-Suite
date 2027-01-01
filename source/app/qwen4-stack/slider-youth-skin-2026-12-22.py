"""Youth-imprint and skin sliders for the Slider Character Editor.

English source language. Static registry/planning module only:
no GPU work, no downloads, no deletion, no program start.
Seed 42 default, Obsidian mandatory, Real vs Animated preset axis.
Real sliders 0-30 mapped to 15 steps; Animated -10 to 50 extreme.

Rules requested by user (2026-12-22):
- Wrinkles (Falten) are relevant ONLY for age. They are derived from /
  gated by the age setting, never a generic skin slider, and the mere
  absence of wrinkles must NOT be what makes a character look young.
- Cellulite (Orangenhaut), stretch marks (Tigerstreifen /
  Dehnungsstreifen) and spots/marks (Flecken) exist at ALL ages and are
  individual sliders, independent of age and of overall body weight.
- A young look is built positively and literally: real prompt wording,
  teen LoRAs, slider/LoRA weightings and per-base configs, so a very
  young-looking adult is strongly imprinted (stark gepraegt), not just
  "no wrinkles". Every character is always an adult, minimum 18 years;
  "teen" / "college teen" always expand to an 18-year-old (or 18-22)
  adult. Writing only "18" is often not enough for the effect, so the
  youth imprint adds explicit concrete traits (soft face, full cheeks,
  bright eyes, fresh skin), negative anti-mature terms, teen-LoRA
  chains and config dials on top.
- Age category (18 / teen / adult / MILF) is written ONCE, in the
  subject token at the prompt start, never repeated on body parts
  (no "adult face", no "youthful adult face"): repetition confuses
  the model, enlarges the category and can pull MILF in from memory
  when teen was selected. After the token only important descriptions
  remain, no restrictions. For MILF / 35 / older the youth imprint is
  suppressed entirely, so no young details leak into an older model.
  See prompt-age-rules-2026-12-22.py.
"""

from __future__ import annotations

import argparse
import json
from dataclasses import dataclass

SEED_DEFAULT = 42
MIN_AGE_YEARS = 18


@dataclass(frozen=True)
class Slider:
    key: str
    label_en: str
    label_de: str
    low: str
    mid: str
    high: str
    anime_extreme: str
    group: str
    age_only: bool = False  # True = wrinkles: only relevant for age
    all_ages: bool = False  # True = allowed at every age incl. 18


SLIDERS = (
    # --- Wrinkles: AGE ONLY. Gated by age in plan(); never youth evidence.
    Slider(
        "wrinkle_forehead",
        "Forehead wrinkles",
        "Stirnfalten",
        "smooth forehead",
        "fine forehead lines",
        "deep horizontal forehead wrinkles",
        "exaggerated deep forehead furrows",
        "wrinkles_age_only",
        age_only=True,
    ),
    Slider(
        "wrinkle_crows_feet",
        "Crow's feet",
        "Krähenfüße",
        "smooth eye corners",
        "fine crow's feet when smiling",
        "deep crow's feet at the eye corners",
        "exaggerated crow's feet",
        "wrinkles_age_only",
        age_only=True,
    ),
    Slider(
        "wrinkle_under_eye",
        "Under-eye wrinkles",
        "Falten unter den Augen",
        "smooth under-eye skin",
        "fine under-eye lines",
        "wrinkled under-eye skin, eye bags",
        "exaggerated under-eye wrinkles",
        "wrinkles_age_only",
        age_only=True,
    ),
    Slider(
        "wrinkle_nasolabial",
        "Nasolabial folds",
        "Nasolabialfalten",
        "no nasolabial folds",
        "soft smile lines",
        "deep nasolabial folds",
        "exaggerated deep nasolabial folds",
        "wrinkles_age_only",
        age_only=True,
    ),
    Slider(
        "wrinkle_marionette",
        "Marionette lines",
        "Marionettenfalten",
        "no marionette lines",
        "faint marionette lines",
        "deep marionette lines",
        "exaggerated marionette lines",
        "wrinkles_age_only",
        age_only=True,
    ),
    Slider(
        "wrinkle_mouth",
        "Mouth / lip wrinkles",
        "Mundfalten",
        "smooth lips and mouth area",
        "fine vertical lip lines",
        "wrinkled mouth area, lip lines",
        "exaggerated mouth wrinkles",
        "wrinkles_age_only",
        age_only=True,
    ),
    Slider(
        "wrinkle_neck",
        "Neck wrinkles / rings",
        "Halsfalten",
        "smooth neck",
        "faint neck lines",
        "clear neck rings and neck wrinkles",
        "exaggerated stacked neck rings",
        "wrinkles_age_only",
        age_only=True,
    ),
    Slider(
        "wrinkle_hands",
        "Hand wrinkles",
        "Handfalten",
        "smooth hands",
        "visible hand lines and veins",
        "wrinkled aged hands, prominent veins",
        "exaggerated aged hands",
        "wrinkles_age_only",
        age_only=True,
    ),
    Slider(
        "wrinkle_decollete",
        "Decollete wrinkles",
        "Dekolleté-Falten",
        "smooth decollete",
        "fine decollete lines",
        "wrinkled crepey decollete",
        "exaggerated crepey decollete",
        "wrinkles_age_only",
        age_only=True,
    ),
    Slider(
        "skin_sagging_age",
        "Age skin sagging",
        "Hauterschlaffung Alter",
        "firm elastic skin, no sagging",
        "slight loss of skin firmness",
        "sagging skin, loss of elasticity",
        "exaggerated sagging aged skin",
        "wrinkles_age_only",
        age_only=True,
    ),
    # --- Cellulite (Orangenhaut): ALL ages, individual zones.
    Slider(
        "cellulite_butt",
        "Cellulite butt (Orangenhaut Po)",
        "Orangenhaut Po",
        "smooth butt skin, no cellulite",
        "light cellulite dimpling on the butt",
        "strong orange-peel cellulite on the butt",
        "exaggerated deep cellulite dimples",
        "cellulite_all_ages",
        all_ages=True,
    ),
    Slider(
        "cellulite_thighs",
        "Cellulite thighs",
        "Orangenhaut Oberschenkel",
        "smooth thighs, no cellulite",
        "light cellulite on the thighs",
        "strong cellulite dimpling on thighs",
        "exaggerated thigh cellulite",
        "cellulite_all_ages",
        all_ages=True,
    ),
    Slider(
        "cellulite_belly",
        "Cellulite belly",
        "Orangenhaut Bauch",
        "smooth belly skin",
        "light orange-peel texture on the belly",
        "clear cellulite texture on the belly",
        "exaggerated belly orange-peel skin",
        "cellulite_all_ages",
        all_ages=True,
    ),
    Slider(
        "cellulite_arms",
        "Cellulite arms",
        "Orangenhaut Arme",
        "smooth arms",
        "light cellulite on the upper arms",
        "clear cellulite dimpling on the arms",
        "exaggerated arm cellulite",
        "cellulite_all_ages",
        all_ages=True,
    ),
    Slider(
        "cellulite_depth",
        "Cellulite dimple depth",
        "Orangenhaut Tiefe",
        "flat even skin surface",
        "visible shallow dimples",
        "deep dimpled orange-peel skin",
        "extremely deep cellulite craters",
        "cellulite_all_ages",
        all_ages=True,
    ),
    # --- Stretch marks (Tigerstreifen / Dehnungsstreifen): ALL ages.
    Slider(
        "stretch_marks_butt",
        "Stretch marks butt",
        "Tigerstreifen Po",
        "no stretch marks on the butt",
        "faint stretch marks on the butt",
        "clear tiger-stripe stretch marks on the butt",
        "exaggerated dense stretch marks",
        "stretch_marks_all_ages",
        all_ages=True,
    ),
    Slider(
        "stretch_marks_thighs",
        "Stretch marks thighs/hips",
        "Tigerstreifen Beine/Hüfte",
        "no stretch marks on thighs or hips",
        "faint stretch marks on hips and thighs",
        "clear stretch marks across hips and thighs",
        "exaggerated dense tiger stripes",
        "stretch_marks_all_ages",
        all_ages=True,
    ),
    Slider(
        "stretch_marks_belly",
        "Stretch marks belly",
        "Tigerstreifen Bauch",
        "no stretch marks on the belly",
        "faint belly stretch marks",
        "clear stretch marks across the belly",
        "exaggerated belly tiger stripes",
        "stretch_marks_all_ages",
        all_ages=True,
    ),
    Slider(
        "stretch_marks_breasts",
        "Stretch marks breasts",
        "Tigerstreifen Brüste",
        "no stretch marks on the breasts",
        "faint stretch marks on the breasts",
        "clear stretch marks on the breasts",
        "exaggerated breast stretch marks",
        "stretch_marks_all_ages",
        all_ages=True,
    ),
    Slider(
        "stretch_marks_arms_back",
        "Stretch marks arms/back",
        "Tigerstreifen Arme/Rücken",
        "no stretch marks on arms or back",
        "faint stretch marks on arms and back",
        "clear stretch marks on arms and back",
        "exaggerated arm/back tiger stripes",
        "stretch_marks_all_ages",
        all_ages=True,
    ),
    Slider(
        "stretch_marks_color",
        "Stretch mark colour (fresh to faded)",
        "Tigerstreifen Farbe frisch bis verblasst",
        "faded white-silver stretch marks",
        "light pink faded stretch marks",
        "fresh red-purple stretch marks",
        "vivid fresh purple-red tiger stripes",
        "stretch_marks_all_ages",
        all_ages=True,
    ),
    Slider(
        "stretch_marks_width",
        "Stretch mark width",
        "Tigerstreifen Breite",
        "hair-thin stretch mark lines",
        "visible stretch mark stripes",
        "wide broad stretch mark bands",
        "exaggerated wide tiger bands",
        "stretch_marks_all_ages",
        all_ages=True,
    ),
    # --- Spots / marks (Flecken): ALL ages, independent of age.
    Slider(
        "spots_pigment",
        "Pigment spots",
        "Pigmentflecken",
        "even skin tone, no pigment spots",
        "light pigment spots",
        "clear pigment spots and uneven skin tone",
        "exaggerated dense pigment spots",
        "spots_all_ages",
        all_ages=True,
    ),
    Slider(
        "spots_sun",
        "Sun spots",
        "Sonnenflecken",
        "no sun spots",
        "light sun spots on face and shoulders",
        "clear sun spots across face, shoulders and chest",
        "exaggerated sun-spotted skin",
        "spots_all_ages",
        all_ages=True,
    ),
    Slider(
        "spots_freckles_body",
        "Freckles body",
        "Sommersprossen Körper",
        "no body freckles",
        "light freckles on shoulders and chest",
        "dense freckles all over the body",
        "exaggerated full-body freckles",
        "spots_all_ages",
        all_ages=True,
    ),
    Slider(
        "spots_moles_body",
        "Moles / beauty marks body",
        "Muttermale Körper",
        "no moles on the body",
        "a few moles and beauty marks",
        "many visible moles all over the body",
        "exaggerated mole-covered skin",
        "spots_all_ages",
        all_ages=True,
    ),
    Slider(
        "spots_birthmark",
        "Birthmark",
        "Geburtsmal / Feuermal",
        "no birthmark",
        "small birthmark",
        "large clearly visible birthmark",
        "exaggerated large birthmark",
        "spots_all_ages",
        all_ages=True,
    ),
    Slider(
        "spots_acne",
        "Acne / blemishes",
        "Akne / Hautunreinheiten",
        "clear skin, no blemishes",
        "light blemishes and small pimples",
        "visible acne on face, back or chest",
        "exaggerated acne-covered skin",
        "spots_all_ages",
        all_ages=True,
    ),
    Slider(
        "spots_acne_scars",
        "Acne scars",
        "Aknenarben",
        "smooth skin, no acne scars",
        "light acne scar texture",
        "clear pitted acne scars",
        "exaggerated deep acne scars",
        "spots_all_ages",
        all_ages=True,
    ),
    Slider(
        "spots_scars",
        "Scars",
        "Narben",
        "no scars",
        "small faint scar",
        "clear visible scar",
        "exaggerated prominent scar",
        "spots_all_ages",
        all_ages=True,
    ),
    Slider(
        "spots_redness",
        "Skin redness / rosacea",
        "Hautrötung / Rosacea",
        "even calm skin tone",
        "light redness on cheeks and nose",
        "clear rosacea redness",
        "exaggerated full-face redness",
        "spots_all_ages",
        all_ages=True,
    ),
    Slider(
        "spots_vitiligo",
        "Vitiligo patches",
        "Vitiligo Flecken",
        "even pigmentation",
        "small lighter vitiligo patches",
        "clear vitiligo patches on face and body",
        "exaggerated large vitiligo pattern",
        "spots_all_ages",
        all_ages=True,
    ),
    Slider(
        "skin_texture_roughness",
        "Skin texture roughness",
        "Hauttextur Rauheit",
        "smooth soft skin texture",
        "natural visible skin texture",
        "rough coarse skin texture, large pores",
        "exaggerated rough orange-peel texture",
        "spots_all_ages",
        all_ages=True,
    ),
    # --- Youth imprint: POSITIVE soft/fresh traits (not "no wrinkles").
    Slider(
        "youth_imprint",
        "Youth imprint strength",
        "Junges Aussehen Stärke",
        "defined features",
        "fresh soft features",
        "very soft fresh features, strongly imprinted",
        "extremely soft fresh anime features",
        "youth_imprint",
    ),
    Slider(
        "youth_face_softness",
        "Face softness",
        "Gesichtsweichheit",
        "defined face",
        "soft face",
        "very soft face, full soft cheeks",
        "extremely soft anime face",
        "youth_imprint",
    ),
    Slider(
        "youth_skin_freshness",
        "Fresh skin",
        "Frische Haut",
        "defined skin texture",
        "fresh clear skin",
        "glowing fresh elastic skin, dewy complexion",
        "perfect glowing anime skin",
        "youth_imprint",
    ),
    Slider(
        "youth_eyes_brightness",
        "Bright eyes",
        "Helle Augen",
        "tired eyes",
        "bright clear eyes",
        "big bright sparkling eyes, clear white of the eyes",
        "huge sparkling anime eyes",
        "youth_imprint",
    ),
    Slider(
        "youth_lips_fullness",
        "Full lips",
        "Volle Lippen",
        "thin lips",
        "naturally full lips",
        "very full plump lips, glossy",
        "exaggerated plump glossy anime lips",
        "youth_imprint",
    ),
    Slider(
        "youth_hair_gloss",
        "Hair gloss/volume",
        "Glänzendes Haar",
        "dull thin hair",
        "healthy shiny hair",
        "thick glossy voluminous hair, fresh hairline",
        "exaggerated glossy voluminous anime hair",
        "youth_imprint",
    ),
    Slider(
        "youth_body_firmness",
        "Body firmness",
        "Körperstraffheit",
        "soft body tone",
        "firm body",
        "very firm elastic body, upright energetic posture",
        "extremely firm anime body",
        "youth_imprint",
    ),
    Slider(
        "youth_expression",
        "Expression/energy",
        "Ausdruck/Energie",
        "serious expression",
        "fresh friendly expression",
        "bright energetic expression, lively smile",
        "exaggerated lively anime expression",
        "youth_imprint",
    ),
    Slider(
        "youth_styling",
        "Fresh styling/makeup",
        "Frisches Styling/Make-up",
        "elegant styling",
        "fresh natural styling",
        "fresh makeup, playful fashion",
        "exaggerated fresh anime styling",
        "youth_imprint",
    ),
)

# Age presets: wrinkles scale with these; youth imprint is separate.
# Age category ONCE in the subject token; "young" gates the youth
# imprint. Descriptors after the token carry no category words.
AGE_PRESETS = {
    "teen_18": {"age_years": 18, "label": "18-year-old teen", "young": True},
    "college_teen": {
        "age_years": 20,
        "label": "18-to-22-year-old college teen",
        "young": True,
    },
    "young_adult_25": {"age_years": 25, "label": "25-year-old woman", "young": True},
    "adult_30": {"age_years": 30, "label": "30-year-old woman", "young": False},
    "milf_35": {"age_years": 35, "label": "35-year-old MILF", "young": False},
    "granny_50": {"age_years": 50, "label": "50-year-old granny", "young": False},
    "senior_65": {"age_years": 65, "label": "65-year-old senior woman", "young": False},
}


def wrinkle_age_factor(age_years: float) -> float:
    """Wrinkles are age-only: no effect for young adults, growing with age."""
    age = max(MIN_AGE_YEARS, float(age_years))
    if age < 25:
        return 0.0
    if age < 35:
        return 0.25
    if age < 45:
        return 0.55
    if age < 55:
        return 0.8
    return 1.0


# Literal youth traits. The age category is already in the subject
# token, so these phrases are plain descriptions only -- no "adult",
# no "youthful", no repeated age. Weights sit on concrete traits.
YOUTH_LEVELS = (
    # (min slider value, literal trait phrases, teen LoRA strength, config note)
    (0, (), 0.0, "no youth imprint, neutral"),
    (
        6,
        ("fresh natural look", "soft face"),
        0.35,
        "light teen-LoRA support, normal base config",
    ),
    (
        12,
        (
            "soft full cheeks",
            "bright clear eyes",
            "glossy healthy hair",
            "fresh clear skin",
        ),
        0.55,
        "teen LoRA medium, traits in subject block, anti-mature negative on",
    ),
    (
        19,
        (
            "(soft full cheeks:1.25)",
            "(bright sparkling eyes:1.2)",
            "fresh dewy skin",
            "soft facial proportions",
            "full plump lips",
            "energetic expression",
        ),
        0.75,
        "teen LoRA strong + youth slider LoRA, trait weights up, mature LoRAs off",
    ),
    (
        26,
        (
            "(very soft face:1.4)",
            "(full soft cheeks:1.35)",
            "fresh glowing elastic skin",
            "big bright eyes",
            "thick glossy hair",
            "firm elastic body",
            "lively styling",
        ),
        0.95,
        "teen LoRA chain max (teen + youth slider + skin-freshness support), "
        "must-keep traits, anti-mature negative strong, rerun seed 42 A/B",
    ),
)

ANTI_MATURE_NEGATIVE = (
    "mature woman, middle-aged, older woman, aged face, wrinkles, crow's feet, "
    "nasolabial folds, sagging skin, tired eyes, dull skin, thinning hair"
)

# Teen / youth LoRA chains per base: slots discovered from Obsidian model
# knowledge at runtime; strengths are the config dial, not fixed filenames.
YOUTH_LORA_CHAINS = {
    "krea2": (
        "teen LoRA Krea2",
        "youth slider LoRA Krea2",
        "fresh skin LoRA Krea2 support",
    ),
    "moss": (
        "teen LoRA MOSS",
        "youth slider LoRA MOSS",
        "fresh skin LoRA MOSS support",
    ),
    "sdxl": ("teen LoRA SDXL", "youth slider LoRA SDXL"),
    "wan": ("teen LoRA Wan", "youth slider LoRA Wan"),
    "qwen_image": ("teen LoRA Qwen-Image", "youth slider LoRA Qwen-Image"),
    "flux3": ("youth prompt only, no Krea teen LoRA on Flux3",),
}

YOUTH_CONFIGS = {
    "krea2": {
        "steps": 8,
        "cfg": 1.0,
        "note": "Turbo config; youth via prompt weight + teen LoRA chain, seed 42",
    },
    "moss": {
        "steps": 8,
        "cfg": 1.0,
        "note": "Turbo config, B2 encoder allowed; teen LoRA chain, seed 42",
    },
    "sdxl": {
        "steps": 10,
        "cfg": 1.2,
        "note": "LCM fast; teen LoRA + youth negative prompt effective on SDXL",
    },
    "wan": {
        "steps": None,
        "cfg": None,
        "note": "video: youth imprint in first-frame prompt + teen LoRA, keep identity across frames",
    },
}

CHECKBOX_GROUPS = {
    "wrinkles_age_only": (
        "forehead wrinkles",
        "crow's feet",
        "nasolabial folds",
        "marionette lines",
        "neck rings",
        "aged hands",
        "sagging skin",
    ),
    "cellulite_all_ages": (
        "cellulite butt",
        "cellulite thighs",
        "orange-peel skin",
        "Orangenhaut",
        "dimpled skin",
        "smooth skin no cellulite",
    ),
    "stretch_marks_all_ages": (
        "stretch marks",
        "Tigerstreifen",
        "Dehnungsstreifen",
        "faded white stretch marks",
        "fresh red stretch marks",
        "tiger stripes butt",
        "tiger stripes belly",
    ),
    "spots_all_ages": (
        "pigment spots",
        "sun spots",
        "freckles",
        "moles",
        "beauty marks",
        "birthmark",
        "acne",
        "acne scars",
        "scar",
        "rosacea",
        "vitiligo",
        "Flecken",
    ),
    "youth_imprint": (
        "soft face",
        "full soft cheeks",
        "bright sparkling eyes",
        "glossy hair",
        "dewy fresh skin",
        "fresh styling",
        "dental braces",
        "two-tone hair",
        "nose piercing",
    ),
    "youth_lora": (
        "teen LoRA Krea2",
        "teen LoRA MOSS",
        "teen LoRA SDXL",
        "teen LoRA Wan",
        "youth slider LoRA",
        "fresh skin LoRA support",
    ),
}

ACTIONS = (
    {
        "id": "slider.youth_skin_list",
        "ui": True,
        "cli": True,
        "mcp": True,
        "api": True,
        "safety": "read",
    },
    {
        "id": "slider.youth_skin_plan",
        "ui": True,
        "cli": True,
        "mcp": True,
        "api": True,
        "safety": "read",
    },
    {
        "id": "slider.youth_skin_apply",
        "ui": True,
        "cli": True,
        "mcp": True,
        "api": True,
        "safety": "confirm+gpu_lock",
    },
)


def map_step(value: float, animated: bool = False) -> int:
    lo, hi = (-10, 50) if animated else (0, 30)
    v = max(lo, min(hi, value))
    return int(round((v - lo) / (hi - lo) * 14))


def phrase(slider: Slider, value: float, animated: bool = False) -> str:
    if animated and value > 30:
        return slider.anime_extreme
    if value < 10:
        return slider.low
    if value < 21:
        return slider.mid
    return slider.high


def youth_level(value: float):
    chosen = YOUTH_LEVELS[0]
    for level in YOUTH_LEVELS:
        if value >= level[0]:
            chosen = level
    return chosen


def youth_prompt(
    value: float, age_preset: str = "teen_18", base: str = "krea2"
) -> dict:
    """Literal, strongly imprinted trait prompt + LoRA/config dials."""
    preset = AGE_PRESETS.get(age_preset, AGE_PRESETS["teen_18"])
    _, phrases, lora_strength, note = youth_level(value)
    if not preset["young"]:
        # MILF / 35 / older: no youthful face, no young details at all.
        phrases, lora_strength = (), 0.0
        note = "youth imprint suppressed for this age preset"
    age_label = preset["label"]
    parts = [age_label, *phrases]
    return {
        "age_years": max(MIN_AGE_YEARS, preset["age_years"]),
        "age_preset": age_preset,
        "positive": ", ".join(parts),
        "must_keep": list(phrases),
        "negative": ANTI_MATURE_NEGATIVE if (value >= 12 and preset["young"]) else "",
        "teen_lora_chain": list(YOUTH_LORA_CHAINS.get(base, ())),
        "teen_lora_strength": lora_strength,
        "base": base,
        "config": YOUTH_CONFIGS.get(base, {}),
        "config_note": note,
        "rule": "age category once in subject token, then plain trait descriptions only; youth imprint suppressed for MILF/35/older",
    }


def plan(
    values: dict | None = None,
    animated: bool = False,
    seed: int = SEED_DEFAULT,
    age_years: float = 18,
    age_preset: str = "teen_18",
    base: str = "krea2",
) -> dict:
    values = dict(values or {})
    age = max(MIN_AGE_YEARS, float(age_years))  # always adult, minimum 18
    factor = wrinkle_age_factor(age)
    known = {s.key: s for s in SLIDERS}
    unknown = sorted(set(values) - set(known))
    items, suppressed = [], []
    for k, v in values.items():
        if k not in known:
            continue
        s = known[k]
        effective = v * factor if s.age_only else v
        if s.age_only and factor == 0.0 and v:
            suppressed.append(
                {
                    "key": k,
                    "value": v,
                    "reason": "wrinkles are age-only and inactive for a young adult",
                }
            )
            continue
        items.append(
            {
                "key": k,
                "value": v,
                "effective_value": round(effective, 2),
                "step15": map_step(effective, animated),
                "prompt": phrase(s, effective, animated),
                "group": s.group,
                "age_only": s.age_only,
                "all_ages": s.all_ages,
            }
        )
    youth_value = values.get("youth_imprint", 0)
    return {
        "seed": seed,
        "animated": animated,
        "obsidian_mandatory": True,
        "age_years": age,
        "wrinkle_age_factor": factor,
        "items": items,
        "suppressed_age_only": suppressed,
        "unknown": unknown,
        "youth": youth_prompt(youth_value, age_preset, base),
        "rules": [
            "wrinkles (Falten) are relevant only for age and are gated by age_years",
            "cellulite (Orangenhaut), stretch marks (Tigerstreifen) and spots (Flecken) apply at all ages, independent of age and body weight",
            "age/adult/teen/MILF only once in the subject token; no adult face / youthful adult face repetitions, only important descriptions after it",
            "young look = concrete soft/fresh traits with weights + teen LoRA chain + config dials, strongly imprinted; never only absence of wrinkles",
            "MILF/35/older: youth imprint suppressed, no youthful face and no young details in an older character",
            "memory hits of a contradicting age category are rejected, never merged (teen never pulls MILF in)",
            "every character is minimum 18; teen/college-teen tokens are 18-year-old / 18-to-22-year-old",
            "presets are never deleted; generation only as confirmed Suite action behind GPU lock",
        ],
    }


def self_test() -> dict:
    checks = []

    def check(name, cond):
        checks.append({"name": name, "ok": bool(cond)})

    {s.key for s in SLIDERS}
    check(
        "wrinkle sliders age_only",
        all(s.age_only for s in SLIDERS if s.group == "wrinkles_age_only"),
    )
    check(
        "cellulite/stretch/spots all_ages",
        all(s.all_ages for s in SLIDERS if s.group.endswith("_all_ages")),
    )
    young = plan(
        {
            "wrinkle_forehead": 28,
            "cellulite_butt": 24,
            "stretch_marks_butt": 22,
            "spots_pigment": 18,
            "youth_imprint": 28,
        },
        age_years=18,
    )
    check("wrinkles suppressed at 18", len(young["suppressed_age_only"]) == 1)
    check(
        "cellulite active at 18",
        any(i["key"] == "cellulite_butt" for i in young["items"]),
    )
    check(
        "stretch marks active at 18",
        any(i["key"] == "stretch_marks_butt" for i in young["items"]),
    )
    check(
        "spots active at 18", any(i["key"] == "spots_pigment" for i in young["items"])
    )
    check(
        "age token once at start",
        young["youth"]["positive"].startswith("18-year-old teen,")
        and young["youth"]["positive"].count("18-year-old") == 1
        and young["youth"]["positive"].count("teen") == 1,
    )
    check(
        "no adult/youthful repetition",
        "adult" not in young["youth"]["positive"]
        and "youthful" not in young["youth"]["positive"],
    )
    check(
        "youth traits literal, not only no wrinkles",
        "no wrinkles" not in young["youth"]["positive"]
        and "very soft face" in young["youth"]["positive"]
        and "full soft cheeks" in young["youth"]["positive"],
    )
    milf = plan({"youth_imprint": 28}, age_years=35, age_preset="milf_35")
    check(
        "milf: no youthful/young details",
        milf["youth"]["positive"] == "35-year-old MILF"
        and milf["youth"]["teen_lora_strength"] == 0.0
        and milf["youth"]["negative"] == "",
    )
    check(
        "strong youth teen LoRA",
        young["youth"]["teen_lora_strength"] >= 0.9
        and young["youth"]["teen_lora_chain"],
    )
    check("anti-mature negative", "mature" in young["youth"]["negative"])
    old = plan({"wrinkle_forehead": 28}, age_years=65, age_preset="senior_65")
    check("wrinkles active at 65", old["wrinkle_age_factor"] == 1.0 and old["items"])
    check("age clamped to 18", plan({}, age_years=12)["age_years"] == 18)
    check("seed 42", young["seed"] == 42)
    check(
        "actions parity",
        all(a["ui"] and a["cli"] and a["mcp"] and a["api"] for a in ACTIONS),
    )
    return {
        "ok": all(c["ok"] for c in checks),
        "checks": checks,
        "passed": sum(c["ok"] for c in checks),
        "total": len(checks),
    }


def main() -> None:
    ap = argparse.ArgumentParser(
        description="Youth-imprint and skin sliders (static plan only)"
    )
    ap.add_argument(
        "command", choices=("self-test", "plan", "list"), nargs="?", default="self-test"
    )
    ap.add_argument("--age", type=float, default=18)
    ap.add_argument("--youth", type=float, default=28)
    ap.add_argument("--base", default="krea2")
    ap.add_argument("--animated", action="store_true")
    args = ap.parse_args()
    if args.command == "self-test":
        print(json.dumps(self_test(), indent=2, ensure_ascii=False))
    elif args.command == "list":
        print(json.dumps([s.key for s in SLIDERS], indent=2))
    else:
        print(
            json.dumps(
                plan(
                    {
                        "youth_imprint": args.youth,
                        "cellulite_butt": 18,
                        "stretch_marks_butt": 15,
                        "spots_freckles_body": 12,
                        "wrinkle_forehead": 20,
                    },
                    animated=args.animated,
                    age_years=args.age,
                    base=args.base,
                ),
                indent=2,
                ensure_ascii=False,
            )
        )


if __name__ == "__main__":
    main()
