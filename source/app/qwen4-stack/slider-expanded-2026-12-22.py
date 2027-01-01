"""Expanded Slider Character Editor definitions.

English source language. Static definitions only: no GPU, no downloads,
no deletion. Presets are sorted REAL vs ANIMATED, not adult/non-adult.
Adult (hentai, BDSM) is a category flag inside a preset.
Every character is an adult 18-99; animated characters are adult versions.
Seed 42 default. Obsidian QwenArchiv is mandatory.
"""

SLIDERS = (
    # body proportions
    "breast_size",
    "butt_size",
    "height",
    "weight",
    "waist",
    "hips",
    "thighs",
    "belly",
    "muscle",
    "shoulder_width",
    "neck_length",
    "age_look",
    "posture",
    # skin / surface
    "skin_tone",
    "skin_gloss",
    "wetness",
    "freckles",
    "makeup",
    "tan_lines",
    "moles",
    "scars",
    "acne_clear_skin",
    # hair / face
    "hair_length",
    "hair_volume",
    "eyebrow_thickness",
    "lip_fullness",
    "nose_size",
    "eye_size",
    "jaw_width",
    "cheek_fullness",
    # intimate anatomy (adult presets)
    "areola_size",
    "nipple_puffiness",
    "mons",
    "labia",
    "clit_size",
    "tightness",
    # nails / detail
    "nail_length",
)
# Slider semantics: 0-30 mapped to 15 prompt/config steps.
SLIDER_RANGE = (0, 30)
SLIDER_STEPS = 15
SLIDER_NOTES = {
    "breast_size": "0 flat with small/flat LoRA support, 30 gigantic",
    "age_look": "adult 18-99 only",
    "labia": "innie to outie / meaty axis",
    "tightness": "tight to loose axis",
}

BODY_HAIR_ZONES = (
    "pubic_top_mons",
    "around_vagina",
    "around_anus",
    "armpits",
    "arms",
    "belly_trail",
    "lower_butt_fuzz_crease",
    "legs_isolated_stubble",
    "back",
    "chest",
    "facial_fuzz",
)
BODY_HAIR_LEVELS = ("smooth", "stubble", "natural", "full_bush_unshaved")
BODY_HAIR_PRESETS = {
    "amateur_hair": "natural zones, unshaved",
    "smooth": "all zones smooth",
    "full_bush": "all zones full bush / unshaved",
}

CHECKBOX_GROUPS = (
    "person_character",
    "archetype",
    "country_ethnicity",
    "age_expansion",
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
    "hair",
    "face",
    "grooming",
    "accessory",
    "skin_quality",
    "location",
    "lighting_camera",
    "framing",
    "bdsm",
)

ARCHETYPES = (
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
)
BODY_TAGS = (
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
    "short",
)
HAIR_TAGS = (
    "pigtails",
    "twintails",
    "ponytail",
    "braids",
    "long hair",
    "short hair",
    "bob",
    "curly",
    "straight",
    "wavy",
    "two-tone colored hair",
    "Harley-Quinn-style hair",
    "redhead",
    "brunette",
    "blonde",
    "black hair",
)
FACE_TAGS = (
    "beautiful face",
    "cute face",
    "sexy face",
    "ugly face",
    "messy",
    "clean",
    "spotless",
    "acne",
    "clear skin",
    "makeup levels",
    "dental braces",
    "metal braces",
    "colored braces",
    "nose piercing",
    "freckles",
    "glasses",
)
ACCESSORIES = (
    "anklet",
    "necklace",
    "choker",
    "earrings",
    "glasses",
    "watch",
    "ring",
    "piercings",
    "tattoos",
)
FETISH_TAGS = (
    "foot",
    "latex",
    "leather",
    "nylon",
    "pantyhose",
    "fishnet",
    "heels",
    "corset",
    "oiled",
    "hairy bush",
    "shaved",
    "big clit",
    "puffy nipples",
)

SOLO_POSITIONS = (
    "doggy",
    "bend over",
    "kneeling",
    "standing",
    "POV",
    "facesitting",
    "voyeur",
    "lying",
    "sitting",
    "squatting",
    "on back",
    "on side",
)
SOLO_PRACTICES = ("fingering", "rubbing", "fisting", "spreading", "gaping")
TOYS = ("dildo", "vibrator", "butt plug", "speculum", "pumps")
OBJECTS = (
    "hairbrush",
    "electric toothbrush",
    "deodorant",
    "bottles",
    "showerhead",
    "pillow",
)
FOOD = (
    "cucumber",
    "banana",
    "carrot",
    "zucchini",
    "eggplant",
    "corn",
    "sausage",
    "pickle",
    "melon",
)

LOCATIONS = (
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
)  # 24
LIGHTING = (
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
    "TV light",
    "fire",
    "underwater",
    "spot light",
    "laser",
)  # 20

BDSM = {
    "toggle": "BDSM roleplay",
    "intensity": "slider 0-30",
    "tags": (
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
    ),
    "support": "bruises LoRA support",
}

COUNTRIES = (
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
)
BROAD_ETHNICITIES = (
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
)
COUNTRY_MODULES = {
    "Turkey": ("TurkeyK2T.safetensors", "veyaYasminSunlitTurkish_ver2Sfw.safetensors"),
    "Iran": ("IranK2T.safetensors",),
    "Japan": ("JapanK2T.safetensors",),
}
# Missing exact country: prompt + similar-region support,
# e.g. Turkish from Arab + Kazakhstan/Mongolia.

AGE_EXPANSIONS = {
    "teen": "18-year-old adult, young, innocent, petite, youthful adult, "
    "teen LoRAs, frequently dental braces",
    "college teen": "18-to-22-year-old adult college girl, young adult, "
    "youthful, petite, frequently colored two-tone "
    "Harley-Quinn-style hair plus nose piercing",
    "MILF": "35-year-old, middle-aged, well-rounded",
    "granny": "50-year-old, mature, well-rounded",
}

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
    "manga_panel": "manga panel layout, screentone, speech-free",
    "color_palette": "anime palette, pastel/vivid/dark",
    "proportion_style": "anime proportions, head-to-body ratio",
    "accessory_canon": "canonical accessories, ribbons, hair ornaments",
}
REAL_FUNCTIONS = {
    "skin_detail": "pores, freckles, moles, tan lines, skin gloss",
    "body_hair_zones": "11 separate zones smooth to full bush",
    "photo_lighting": "studio, flash, sunlight, neon, rim light",
    "camera": "lens, depth of field, POV, framing",
    "realism_detail": "skin texture, imperfections, natural asymmetry",
    "makeup_detail": "makeup levels, smeared makeup, dental braces",
    "location_lighting_presets": "24 locations, 20 lighting presets",
    "character_modules": "country/character LoRAs checked on the right",
}

# Visual Studio Installer style: left tags, right included/optional modules.
# Anatomy, clothing state, pose/action, genital state, scene, lighting,
# framing, quality are separate dimensions; only same-dimension conflicts
# auto-uncheck the weaker module with popup + override.
TAG_DIMENSIONS = (
    "anatomy",
    "clothing_state",
    "pose_action",
    "genital_state",
    "scene",
    "lighting",
    "framing",
    "quality",
)

ACTIONS = tuple(
    {
        "id": f"slider.{name}",
        "ui": True,
        "cli": True,
        "mcp": True,
        "api": True,
        "safety": "read",
    }
    for name in ("expanded_read", "prefill", "save_preset", "tag_search")
)


def summary() -> dict:
    return {
        "sliders": len(SLIDERS),
        "checkbox_groups": len(CHECKBOX_GROUPS),
        "body_hair_zones": len(BODY_HAIR_ZONES),
        "locations": len(LOCATIONS),
        "lighting": len(LIGHTING),
        "countries": len(COUNTRIES),
        "archetypes": len(ARCHETYPES),
        "anime_functions": len(ANIME_FUNCTIONS),
        "real_functions": len(REAL_FUNCTIONS),
        "seed": 42,
        "obsidian_mandatory": True,
        "preset_axis": "real_vs_animated",
    }


def self_test() -> dict:
    checks = {
        "locations_24": len(LOCATIONS) == 24,
        "lighting_20": len(LIGHTING) == 20,
        "body_hair_11": len(BODY_HAIR_ZONES) == 11,
        "sliders_expanded": len(SLIDERS) > 21,
        "groups_expanded": len(CHECKBOX_GROUPS) > 12,
        "solo_toys_food": bool(SOLO_POSITIONS and TOYS and FOOD),
        "bdsm": BDSM["toggle"] == "BDSM roleplay",
        "age_expansions": "teen" in AGE_EXPANSIONS,
        "countries": "Turkey" in COUNTRIES,
        "anime_real": bool(ANIME_FUNCTIONS and REAL_FUNCTIONS),
        "parity": all(a["ui"] and a["cli"] and a["mcp"] and a["api"] for a in ACTIONS),
    }
    return {
        "checks": checks,
        "passed": sum(checks.values()),
        "total": len(checks),
        "ok": all(checks.values()),
    }


if __name__ == "__main__":
    import json
    import sys

    print(json.dumps(self_test() if "self-test" in sys.argv else summary(), indent=2))
