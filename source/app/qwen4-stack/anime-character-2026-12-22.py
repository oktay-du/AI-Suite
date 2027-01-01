"""Anime character editor: all real sliders plus anime-specific extremes.

English source language. Static module only, no GPU work.
Anime characters can use every real slider, including areola_size, mons,
labia, clit_size, wetness, body hair zones and all checkbox groups.
Anime-specific additions allow more extreme proportions, much smaller
body build and unrealistic limits beyond the real 0-30 range.
Preset axis is real vs animated. Adult hentai/BDSM is a category flag.
Seed 42 default. Obsidian mandatory.
"""

REAL_SLIDERS = (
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
    "areola_puffy",
    "nipple_size",
    "mons",
    "labia",
    "clit_size",
    "wetness",
    "skin_gloss",
    "freckles",
    "makeup",
    "shoulder_width",
    "neck_length",
    "leg_length",
    "arm_length",
    "hand_size",
    "foot_size",
    "head_size",
    "eye_size",
    "lip_size",
    "nose_size",
    "jaw_width",
    "cheek_fullness",
    "nail_length",
    "tattoo_coverage",
    "piercing_count",
)
ANIME_SLIDERS = (
    "proportion_extreme",
    "body_smallness",
    "chibi_amount",
    "head_to_body_ratio",
    "eye_extreme",
    "hair_volume_extreme",
    "breast_extreme",
    "butt_extreme",
    "waist_extreme",
    "hip_extreme",
    "thigh_extreme",
    "leg_extreme",
    "height_extreme",
    "unrealistic_limit",
)
ANIME_FUNCTIONS = {
    "cel_shading": "flat cel shading steps 1-4",
    "line_art": "line weight clean/sketchy",
    "eye_style": "eye size iris highlights",
    "hair_blocks": "solid color blocks gradient tips ahoge twintails",
    "outfit_canon": "canonical vs custom outfit",
    "expression_set": "smile wink blush angry",
    "background_style": "anime background speed lines screentone",
    "extreme_proportions": "proportions beyond real limits",
    "small_body": "much smaller body build, adult character stylized",
    "unrealistic_limits": "slider range extended beyond 0-30 for anime",
}
LIMITS = {
    "real": {"min": 0, "max": 30, "steps": 15},
    "animated": {
        "min": -10,
        "max": 50,
        "steps": 30,
        "note": "unrealistic limits allowed",
    },
}


def slider_range(kind="animated"):
    return LIMITS[kind]


def all_sliders():
    return REAL_SLIDERS + ANIME_SLIDERS


def plan(name="Misty", kind="animated"):
    return {
        "name": name,
        "kind": kind,
        "sliders": all_sliders(),
        "functions": ANIME_FUNCTIONS,
        "limits": slider_range(kind),
        "seed": 42,
        "obsidian_mandatory": True,
        "dry_run": True,
    }


def self_test():
    checks = [
        len(REAL_SLIDERS) > 20,
        "areola_size" in REAL_SLIDERS,
        "proportion_extreme" in ANIME_SLIDERS,
        slider_range("animated")["max"] > 30,
        plan()["seed"] == 42,
    ]
    assert all(checks)
    return {"passed": len(checks), "total": len(checks)}


if __name__ == "__main__":
    print(self_test())
