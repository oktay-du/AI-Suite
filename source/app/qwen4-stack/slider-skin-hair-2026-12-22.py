"""Slider skin impurities and body hair: blemishes, peach fuzz, stubble, zones.

English source language. Static registry/planning only, no GPU/downloads/deletion.
Seed 42 default, Obsidian mandatory. Real 0-30 -> 15 steps, Animated -10..50.
"""

from dataclasses import dataclass

SEED = 42


@dataclass(frozen=True)
class S:
    key: str
    de: str
    low: str
    mid: str
    high: str
    group: str = "skin"


IMPURITIES = (
    S(
        "acne_face",
        "Gesichtsakne",
        "clear facial skin",
        "a few small pimples on face",
        "visible facial acne with several pimples",
    ),
    S(
        "acne_back",
        "Rückenakne",
        "clear back skin",
        "a few pimples on back",
        "visible back acne",
    ),
    S(
        "acne_chest",
        "Brustakne",
        "clear chest skin",
        "small chest pimples",
        "visible chest acne",
    ),
    S(
        "blackheads",
        "Mitesser",
        "no visible blackheads",
        "some blackheads on nose and chin",
        "many visible blackheads",
    ),
    S(
        "whiteheads",
        "Whiteheads",
        "no whiteheads",
        "a few whiteheads",
        "many whiteheads",
    ),
    S(
        "pores",
        "Poren",
        "fine barely visible pores",
        "visible natural pores",
        "large clearly visible pores",
    ),
    S(
        "oily_skin",
        "Fettige Haut",
        "matte skin",
        "natural slight skin sheen",
        "oily shiny skin",
    ),
    S(
        "dry_skin",
        "Trockene Haut",
        "hydrated smooth skin",
        "slightly dry skin",
        "dry flaky skin patches",
    ),
    S(
        "redness",
        "Rötungen",
        "even skin tone",
        "slight redness on cheeks and nose",
        "strong facial redness",
    ),
    S(
        "rosacea",
        "Rosacea",
        "no rosacea",
        "mild rosacea redness",
        "clear rosacea pattern",
    ),
    S(
        "pigment_spots",
        "Pigmentflecken",
        "even pigmentation",
        "a few pigment spots",
        "many pigment spots",
    ),
    S(
        "sun_spots",
        "Sonnenflecken",
        "no sun spots",
        "a few sun spots",
        "many sun spots",
    ),
    S(
        "freckles_body",
        "Sommersprossen Körper",
        "no body freckles",
        "light freckles on shoulders and chest",
        "dense freckles over body",
    ),
    S(
        "moles_body",
        "Muttermale Körper",
        "almost no moles",
        "several natural moles",
        "many moles over body",
    ),
    S(
        "birthmark",
        "Geburtsmal",
        "no birthmark",
        "small faint birthmark",
        "clear visible birthmark",
    ),
    S(
        "acne_scars",
        "Aknenarben",
        "smooth skin without acne scars",
        "light acne scars",
        "clear acne scar texture",
    ),
    S(
        "scars_body",
        "Narben Körper",
        "no visible scars",
        "one or two small scars",
        "several visible scars",
    ),
    S(
        "vitiligo",
        "Vitiligo",
        "even skin color",
        "small vitiligo patches",
        "clear vitiligo patches",
    ),
    S(
        "keratosis_pilaris",
        "Reibeisenhaut",
        "smooth upper arms and thighs",
        "slight keratosis pilaris bumps",
        "clear keratosis pilaris texture",
    ),
    S(
        "ingrown_hairs",
        "Eingewachsene Haare",
        "no ingrown hairs",
        "a few ingrown hairs",
        "many ingrown hair bumps",
    ),
    S(
        "razor_bumps",
        "Rasurpickel",
        "no razor bumps",
        "slight razor bumps",
        "clear razor bump irritation",
    ),
    S(
        "skin_texture_roughness",
        "Hauttextur rau",
        "very smooth skin texture",
        "natural realistic skin texture",
        "rough uneven skin texture",
    ),
)
BODY_HAIR_ZONES = (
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
    "upper_lip",
    "chin_jaw",
    "neck",
    "shoulders",
    "hands_fingers",
    "feet_toes",
    "nipple_areola",
    "inner_thighs",
    "lower_back",
)
HAIR_LEVELS = (
    "smooth",
    "peach_fuzz",
    "fine_hairs",
    "stubble",
    "short_natural",
    "natural",
    "full",
    "full_bush_unshaved",
)
HAIR_SLIDERS = tuple(
    S(
        f"hair_{z}",
        f"Körperhaare {z}",
        "smooth hairless",
        "peach fuzz / fine hairs / light stubble",
        "natural full hair, unshaved",
        "body_hair",
    )
    for z in BODY_HAIR_ZONES
)
EXTRA_HAIR = (
    S(
        "peach_fuzz_face",
        "Peach Fuzz Gesicht",
        "no facial peach fuzz",
        "fine facial peach fuzz in light",
        "clear peach fuzz on cheeks and jaw",
        "body_hair",
    ),
    S(
        "peach_fuzz_body",
        "Peach Fuzz Körper",
        "no body peach fuzz",
        "fine peach fuzz on arms belly and back",
        "clear peach fuzz over body in light",
        "body_hair",
    ),
    S(
        "stubble_legs",
        "Beinstoppeln",
        "smooth shaved legs",
        "light leg stubble",
        "clear coarse leg stubble",
        "body_hair",
    ),
    S(
        "stubble_armpits",
        "Achselstoppeln",
        "smooth armpits",
        "light armpit stubble",
        "clear armpit stubble",
        "body_hair",
    ),
    S(
        "stubble_pubic",
        "Schamstoppeln",
        "smooth pubic area",
        "light pubic stubble",
        "coarse pubic stubble",
        "body_hair",
    ),
    S(
        "hair_color_body",
        "Körperhaarfarbe",
        "almost invisible blond body hair",
        "natural brown body hair",
        "dark black body hair",
        "body_hair",
    ),
    S(
        "hair_thickness_body",
        "Körperhaardicke",
        "very fine thin body hairs",
        "natural medium body hairs",
        "thick coarse body hairs",
        "body_hair",
    ),
    S(
        "hair_length_body",
        "Körperhaarlänge",
        "very short body hairs",
        "natural short body hairs",
        "longer natural body hairs",
        "body_hair",
    ),
    S(
        "isolated_hairs",
        "Einzelne Härchen",
        "no isolated stray hairs",
        "a few isolated stray hairs",
        "many isolated stray hairs",
        "body_hair",
    ),
)
ALL = IMPURITIES + HAIR_SLIDERS + EXTRA_HAIR
PRESETS = {
    "smooth": 0,
    "peach_fuzz": 6,
    "stubble": 12,
    "natural": 20,
    "full_bush": 28,
    "amateur_hair": 22,
    "clear_skin": 2,
    "realistic_skin": 12,
    "blemished_skin": 24,
}
ACTIONS = [
    {
        "id": f"slider.skin_hair.{x}",
        "ui": True,
        "cli": True,
        "mcp": True,
        "api": True,
        "safety": "read",
    }
    for x in ("list", "plan", "preset")
]


def step(v, animated=False):
    lo, hi = (-10, 50) if animated else (0, 30)
    v = max(lo, min(hi, v))
    return round((v - lo) / (hi - lo) * 14)


def plan(values=None, animated=False):
    values = values or {}
    known = {s.key: s for s in ALL}
    out = []
    unknown = []
    for k, v in values.items():
        if k not in known:
            unknown.append(k)
            continue
        s = known[k]
        txt = s.low if v < 10 else s.mid if v < 21 else s.high
        out.append(
            {
                "key": k,
                "de": s.de,
                "value": v,
                "step15": step(v, animated),
                "prompt": txt,
                "group": s.group,
            }
        )
    return {
        "seed": SEED,
        "obsidian_mandatory": True,
        "animated": animated,
        "sliders": out,
        "unknown": unknown,
        "zones": BODY_HAIR_ZONES,
        "levels": HAIR_LEVELS,
        "presets": PRESETS,
        "actions": ACTIONS,
    }


def self_test():
    p = plan(
        {
            "acne_face": 18,
            "hair_armpits": 24,
            "peach_fuzz_body": 15,
            "stubble_legs": 20,
            "unknown_x": 1,
        }
    )
    checks = [
        len(IMPURITIES) >= 20,
        len(BODY_HAIR_ZONES) >= 19,
        "peach_fuzz" in HAIR_LEVELS,
        "stubble" in HAIR_LEVELS,
        len(p["sliders"]) == 4,
        p["unknown"] == ["unknown_x"],
        step(30) == 14,
        step(50, True) == 14,
        PRESETS["full_bush"] == 28,
        len(ACTIONS) == 3,
    ]
    assert all(checks), checks
    return f"self-test {sum(checks)}/{len(checks)} passed"


if __name__ == "__main__":
    import json
    import sys

    print(
        self_test()
        if len(sys.argv) > 1 and sys.argv[1] == "self-test"
        else json.dumps(
            plan({"acne_face": 12, "hair_pubic_top_mons": 22, "peach_fuzz_face": 14}),
            ensure_ascii=False,
            indent=2,
        )
    )
