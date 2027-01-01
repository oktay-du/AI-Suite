"""Prompt synonyms expanded: huge synonym pools for every category/slider.

English source language. Static planning module only: no GPU work, no
downloads, no deletion, no program start. Seed 42 default, Obsidian
mandatory. Expands prompt-synonym-reinforcement-2026-12-22.py.

Rule from user (2026-12-22): a category stated once at the start is
reinforced later at several places with SYNONYMS, derived from the
sliders, with much more words/synonyms than before. Never identical
copies, never generalizations/limits like "adult" that dilute the
feature. Youth synonyms never leak into MILF/older prompts and MILF
synonyms never into teen prompts; thick vs slim: stronger slider wins.

Every pool below is a rotation pool: variant=0/1/2... (or a different
seed) picks different wording for the same feature, so repeated
generations do not collapse into one fixed phrase. Tier, prompt
weight and number of repetition slots still come from the sliders.
"""

from __future__ import annotations

import argparse
import itertools
import json
import re

SEED_DEFAULT = 42
MIN_AGE_YEARS = 18

CATEGORY_TOKENS = {
    "teen_18": {"age_years": 18, "token": "18-year-old teen", "family": "youth"},
    "college_teen": {
        "age_years": 20,
        "token": "18-to-22-year-old college teen",
        "family": "youth",
    },
    "young_25": {
        "age_years": 25,
        "token": "25-year-old young woman",
        "family": "youth",
    },
    "woman_30": {"age_years": 30, "token": "30-year-old woman", "family": None},
    "milf_35": {"age_years": 35, "token": "35-year-old MILF", "family": "milf"},
    "milf_40": {"age_years": 40, "token": "40-year-old MILF", "family": "milf"},
    "granny_50": {"age_years": 50, "token": "50-year-old granny", "family": "mature"},
    "granny_65": {"age_years": 65, "token": "65-year-old granny", "family": "mature"},
}

# Diluting generalizations/limits: removed, never written.
DILUTERS = (
    "adult",
    "beautiful body",
    "nice figure",
    "attractive",
    "sexy body",
    "gorgeous body",
    "perfect body",
    "nice body",
    "good figure",
    "beautiful woman",
    "pretty woman",
    "normal body",
    "average body",
    "lovely figure",
    "stunning body",
    "amazing body",
    "great body",
    "hot body",
    "sexy woman",
    "beautiful face",
    "pretty face",
    "nice looking",
    "good looking",
    "well built",
    "regular body",
    "ordinary body",
    "typical body",
    "standard body",
    "plain body",
    "generic woman",
    "random woman",
    "some woman",
    "a woman",
)

# ---------------------------------------------------------------- words
# Raw word pools. Phrases are built from these, so the vocabulary is
# far larger than any single fixed phrase list.
SIZE_WORDS = {  # intensity tier -> size adjectives, small..gigantic
    0: [
        "tiny",
        "mini",
        "petite",
        "small",
        "little",
        "compact",
        "slight",
        "narrow",
        "slim",
        "lean",
        "flat",
        "barely there",
        "minimal",
        "delicate",
        "fine",
        "subtle",
        "modest",
        "understated",
    ],
    1: [
        "noticeable",
        "visible",
        "defined",
        "shapely",
        "curved",
        "rounded",
        "full",
        "plump",
        "soft",
        "smooth",
        "gentle",
        "moderate",
        "medium",
        "balanced",
        "natural",
        "realistic",
        "proportioned",
    ],
    2: [
        "big",
        "large",
        "heavy",
        "thick",
        "wide",
        "broad",
        "generous",
        "ample",
        "voluptuous",
        "curvy",
        "full-figured",
        "buxom",
        "busty",
        "substantial",
        "prominent",
        "pronounced",
        "striking",
        "bold",
    ],
    3: [
        "huge",
        "massive",
        "enormous",
        "gigantic",
        "colossal",
        "immense",
        "oversized",
        "extra-large",
        "mega",
        "ultra",
        "extreme",
        "vast",
        "tremendous",
        "monstrous",
        "whopping",
        "jumbo",
        "king-size",
        "supersized",
        "exaggerated",
        "unrealistically huge",
    ],
}
SOFT_WORDS = [
    "soft",
    "plush",
    "cushiony",
    "pillowy",
    "squishy",
    "velvety",
    "silky",
    "smooth",
    "tender",
    "supple",
    "yielding",
    "spongy",
    "doughy",
    "mellow",
    "buttery",
    "cloud-soft",
    "marshmallow-soft",
]
FIRM_WORDS = [
    "firm",
    "tight",
    "toned",
    "taut",
    "perky",
    "lifted",
    "springy",
    "elastic",
    "bouncy",
    "resilient",
    "sculpted",
    "defined",
    "hard",
    "solid",
    "athletic",
    "muscular",
    "ripped",
    "chiseled",
]
YOUTH_WORDS = [
    "young",
    "youthful",
    "fresh",
    "juvenile-looking",
    "girlish",
    "teen-like",
    "fresh-faced",
    "baby-faced",
    "dewy",
    "radiant",
    "glowing",
    "bright",
    "lively",
    "energetic",
    "innocent",
    "sweet",
    "cute",
    "adorable",
    "playful",
    "cheerful",
]
MATURE_WORDS = [
    "womanly",
    "mature",
    "feminine",
    "motherly",
    "experienced",
    "confident",
    "sophisticated",
    "elegant",
    "graceful",
    "voluptuous",
    "curvaceous",
    "full-bodied",
    "ripe",
    "lush",
    "sensual",
    "alluring",
    "seductive",
    "glamorous",
    "regal",
]
THICK_WORDS = [
    "thick",
    "curvy",
    "voluptuous",
    "plump",
    "chubby",
    "chunky",
    "hefty",
    "sturdy",
    "solid",
    "well-fed",
    "well-rounded",
    "full-figured",
    "zaftig",
    "rubenesque",
    "buxom",
    "heavyset",
    "stocky",
    "broad",
    "wide",
    "ample",
    "generous",
    "lush",
]
SLIM_WORDS = [
    "slim",
    "slender",
    "lean",
    "thin",
    "skinny",
    "petite",
    "willowy",
    "lithe",
    "svelte",
    "trim",
    "narrow",
    "fine-boned",
    "delicate",
    "graceful",
    "elegant",
    "light",
    "feather-light",
    "wiry",
    "lanky",
    "gaunt",
    "bony",
    "angular",
    "sharp",
]
SKIN_WORDS = [
    "glowing",
    "radiant",
    "dewy",
    "fresh",
    "smooth",
    "silky",
    "velvety",
    "flawless",
    "clear",
    "luminous",
    "porcelain",
    "satiny",
    "supple",
    "elastic",
    "firm",
    "soft",
    "tanned",
    "sun-kissed",
    "bronze",
    "golden",
    "pale",
    "fair",
    "dark",
    "deep",
    "rich",
    "warm",
    "cool",
    "olive",
    "ebony",
    "ivory",
]
HAIR_WORDS = [
    "glossy",
    "shiny",
    "silky",
    "thick",
    "voluminous",
    "flowing",
    "wavy",
    "curly",
    "straight",
    "sleek",
    "bouncy",
    "lush",
    "full",
    "heavy",
    "soft",
    "smooth",
    "wild",
    "messy",
    "tousled",
    "braided",
    "tied",
    "loose",
    "cascading",
    "tumbling",
]
EYE_WORDS = [
    "bright",
    "sparkling",
    "big",
    "round",
    "doe-like",
    "almond",
    "piercing",
    "deep",
    "expressive",
    "innocent",
    "seductive",
    "sleepy",
    "sharp",
    "soft",
    "glossy",
    "wet-look",
    "starry",
]
FACE_WORDS = [
    "soft",
    "round",
    "oval",
    "heart-shaped",
    "angular",
    "sharp",
    "delicate",
    "striking",
    "markant",
    "chiseled",
    "sculpted",
    "full",
    "chubby",
    "slim",
    "narrow",
    "broad",
    "symmetrical",
]


# ------------------------------------------------------- category pools
# Each family: driver slider + slot -> rotation pool of synonym phrases.
# Pools are long on purpose; variant rotation picks different wording.
def _pool(*groups):
    out = []
    for g in groups:
        out.extend(g)
    return out


SYNONYM_FAMILIES = {
    "youth": {
        "driver_slider": "youth_imprint",
        "slots": {
            "face": _pool(
                [
                    "young face",
                    "youthful face",
                    "fresh young face",
                    "girlish face",
                    "teen face",
                    "baby face",
                    "fresh-faced look",
                    "dewy young face",
                    "soft youthful cheeks",
                    "round young cheeks",
                    "innocent young face",
                    "sweet girlish face",
                    "cute young face",
                    "bright youthful face",
                    "very young face",
                    "extremely youthful face",
                    "youthful soft face",
                    "young glowing face",
                    "fresh teen face",
                    "youthful round face",
                ]
            ),
            "body": _pool(
                [
                    "youthful body",
                    "young firm body",
                    "teen body",
                    "girlish figure",
                    "young tight body",
                    "fresh youthful figure",
                    "slim young body",
                    "youthful slender body",
                    "young elastic body",
                    "teen-like figure",
                    "very youthful body",
                    "young supple body",
                    "youthful toned body",
                    "fresh young figure",
                    "young smooth body",
                    "girlish slender figure",
                ]
            ),
            "breasts": [
                "young perky breasts",
                "youthful firm breasts",
                "teen perky boobs",
                "young round breasts",
                "fresh youthful bust",
                "firm young breasts",
                "perky youthful chest",
                "young lifted breasts",
            ],
            "butt": _pool(
                [
                    "youthful butt",
                    "young firm butt",
                    "teen butt",
                    "girlish butt",
                    "young round butt",
                    "firm youthful ass",
                    "perky young butt",
                    "youthful tight butt",
                    "young lifted butt",
                    "fresh youthful butt",
                    "very youthful butt",
                    "young elastic butt",
                    "teen round ass",
                ]
            ),
            "skin": _pool(
                [
                    "fresh skin",
                    "youthful glowing skin",
                    "dewy young skin",
                    "fresh elastic skin",
                    "smooth youthful skin",
                    "radiant young skin",
                    "glowing teen skin",
                    "soft fresh skin",
                    "firm youthful skin",
                    "luminous young skin",
                    "silky youthful skin",
                    "very fresh skin",
                ]
            ),
            "hair": _pool(
                [
                    "glossy young hair",
                    "thick youthful hair",
                    "shiny teen hair",
                    "fresh glossy hair",
                    "voluminous young hair",
                    "silky youthful hair",
                    "bouncy young hair",
                    "lush teen hair",
                    "very glossy hair",
                    "thick shiny young hair",
                    "flowing youthful hair",
                ]
            ),
            "eyes": [
                "bright young eyes",
                "sparkling youthful eyes",
                "big innocent eyes",
                "fresh bright eyes",
                "glowing young eyes",
                "wide youthful eyes",
            ],
            "styling": [
                "youthful styling",
                "teen fashion",
                "fresh young outfit",
                "girlish styling",
                "playful young look",
                "cute teen styling",
                "college girl styling",
                "fresh casual young style",
            ],
        },
    },
    "milf": {
        "driver_slider": "milf_imprint",
        "slots": {
            "face": _pool(
                [
                    "womanly face",
                    "mature feminine face",
                    "confident womanly face",
                    "sophisticated mature face",
                    "elegant womanly face",
                    "experienced feminine face",
                    "glamorous mature face",
                    "sensual womanly face",
                    "very womanly face",
                    "ripe feminine face",
                    "alluring mature face",
                    "regal womanly face",
                ]
            ),
            "body": _pool(
                [
                    "womanly curves",
                    "mature voluptuous body",
                    "full womanly body",
                    "curvaceous mature figure",
                    "lush womanly figure",
                    "ripe voluptuous body",
                    "motherly curves",
                    "full-bodied womanly figure",
                    "very womanly body",
                    "mature hourglass body",
                    "sensual mature curves",
                    "generous womanly figure",
                    "soft mature body",
                    "plush womanly body",
                ]
            ),
            "breasts": _pool(
                [
                    "full mature breasts",
                    "heavy womanly breasts",
                    "large motherly breasts",
                    "voluptuous mature bust",
                    "full heavy bust",
                    "ripe womanly breasts",
                    "generous mature breasts",
                    "soft heavy breasts",
                    "lush womanly bust",
                    "very full breasts",
                    "mature sagging-soft breasts",
                    "ample womanly chest",
                ]
            ),
            "butt": _pool(
                [
                    "full womanly butt",
                    "mature wide butt",
                    "motherly wide hips and butt",
                    "voluptuous mature ass",
                    "ripe womanly butt",
                    "soft mature butt",
                    "generous womanly ass",
                    "lush mature butt",
                    "very full butt",
                    "wide motherly butt",
                    "plush womanly ass",
                    "heavy mature butt",
                ]
            ),
            "skin": [
                "mature glowing skin",
                "womanly soft skin",
                "sensual mature skin",
                "warm womanly skin",
                "smooth mature skin",
                "lush feminine skin",
            ],
            "hair": [
                "elegant mature hair",
                "womanly styled hair",
                "glamorous mature hair",
                "sophisticated hairstyle",
                "lush womanly hair",
                "styled mature waves",
            ],
            "styling": [
                "elegant womanly styling",
                "glamorous mature outfit",
                "sophisticated feminine style",
                "confident mature fashion",
                "sensual womanly dress",
                "classy mature look",
            ],
        },
    },
    "mature": {
        "driver_slider": "milf_imprint",
        "slots": {
            "face": [
                "mature face",
                "aged elegant face",
                "experienced mature face",
                "graceful older face",
                "sophisticated aged face",
                "womanly older face",
                "refined mature face",
            ],
            "body": [
                "mature full body",
                "older voluptuous body",
                "soft mature figure",
                "full older body",
                "generous mature figure",
                "plush older body",
            ],
            "breasts": [
                "mature heavy breasts",
                "older full breasts",
                "soft mature bust",
                "heavy aged breasts",
                "generous older bust",
            ],
            "butt": [
                "mature wide butt",
                "older full butt",
                "soft mature ass",
                "wide older butt",
                "plush mature butt",
            ],
            "skin": [
                "mature skin texture",
                "aged soft skin",
                "older glowing skin",
                "mature skin with fine lines",
            ],
            "hair": [
                "mature styled hair",
                "elegant older hair",
                "silver-streaked hair",
                "graceful mature hairstyle",
            ],
        },
    },
    "thick": {
        "driver_slider": "thick_weighting",
        "slots": {
            "body": _pool(
                [
                    "thick body",
                    "curvy thick figure",
                    "voluptuous thick body",
                    "plump thick figure",
                    "chunky curvy body",
                    "hefty thick figure",
                    "zaftig body",
                    "rubenesque figure",
                    "well-rounded thick body",
                    "full-figured thick body",
                    "stocky curvy figure",
                    "lush thick body",
                    "very thick body",
                    "extremely thick voluptuous body",
                    "thick hourglass figure",
                    "soft thick body",
                    "solid thick figure",
                ]
            ),
            "hips": _pool(
                [
                    "wide hips",
                    "very wide hips",
                    "broad thick hips",
                    "enormous hips",
                    "huge wide hips",
                    "massive hips",
                    "thick wide hips",
                    "generous hips",
                    "ample wide hips",
                    "child-bearing hips",
                    "curvy wide hips",
                    "plump wide hips",
                    "extremely wide hips",
                ]
            ),
            "thighs": _pool(
                [
                    "thick thighs",
                    "very thick thighs",
                    "plump thick thighs",
                    "enormous thighs",
                    "huge thick thighs",
                    "massive thighs",
                    "chunky thighs",
                    "soft thick thighs",
                    "wide thick thighs",
                    "thunder thighs",
                    "lush thick thighs",
                    "extremely thick thighs",
                ]
            ),
            "belly": _pool(
                [
                    "soft thick belly",
                    "plump soft belly",
                    "round thick belly",
                    "full soft belly",
                    "chubby belly",
                    "soft round tummy",
                    "plush belly",
                    "generous soft belly",
                    "thick soft midriff",
                    "very soft belly",
                    "big soft belly",
                    "huge plump belly",
                ]
            ),
            "breasts": [
                "thick big breasts",
                "voluptuous heavy breasts",
                "plump full breasts",
                "chunky big bust",
                "lush thick breasts",
                "generous thick bust",
                "soft heavy thick breasts",
            ],
            "butt": [
                "thick big butt",
                "voluptuous thick ass",
                "plump wide butt",
                "chunky thick butt",
                "lush thick ass",
                "soft thick butt",
                "generous thick butt",
                "massive thick ass",
            ],
            "arms": [
                "thick arms",
                "plump soft arms",
                "chunky arms",
                "soft thick arms",
                "full rounded arms",
                "heavy thick arms",
            ],
            "face": [
                "soft thick cheeks",
                "plump round face",
                "full chubby cheeks",
                "soft rounded face",
                "chubby cute face",
            ],
        },
    },
    "slim": {
        "driver_slider": "slim_weighting",
        "slots": {
            "body": _pool(
                [
                    "slim body",
                    "slender slim figure",
                    "petite slim body",
                    "willowy figure",
                    "lithe slim body",
                    "svelte figure",
                    "lean slender body",
                    "thin slim figure",
                    "fine-boned slim body",
                    "delicate slim figure",
                    "very slim body",
                    "extremely slim petite body",
                    "graceful slender figure",
                    "light slim body",
                    "wiry slim figure",
                ]
            ),
            "waist": _pool(
                [
                    "narrow waist",
                    "very narrow waist",
                    "tiny waist",
                    "slim waist",
                    "pinched waist",
                    "wasp waist",
                    "small narrow midriff",
                    "delicate slim waist",
                    "extremely narrow waist",
                    "mini waist",
                ]
            ),
            "belly": [
                "flat belly",
                "flat toned belly",
                "slim flat stomach",
                "tight flat belly",
                "lean flat midriff",
                "very flat belly",
                "smooth flat tummy",
                "concave slim belly",
            ],
            "legs": _pool(
                [
                    "slim legs",
                    "long slender legs",
                    "thin slim legs",
                    "lean long legs",
                    "willowy legs",
                    "delicate slim legs",
                    "very slim legs",
                    "lanky long legs",
                    "fine slim legs",
                    "elegant slender legs",
                ]
            ),
            "hips": [
                "narrow hips",
                "slim narrow hips",
                "small slim hips",
                "delicate narrow hips",
                "lean hips",
            ],
            "face": [
                "slim face",
                "narrow slender face",
                "delicate slim face",
                "fine-boned face",
                "lean angular face",
                "slim oval face",
            ],
            "arms": [
                "slim arms",
                "thin slender arms",
                "delicate slim arms",
                "lean narrow arms",
                "fine slim arms",
            ],
        },
    },
    "petite": {
        "driver_slider": "slim_weighting",
        "slots": {
            "body": [
                "petite body",
                "small petite figure",
                "tiny petite body",
                "compact petite figure",
                "short petite body",
                "mini figure",
                "delicate petite body",
                "very petite figure",
            ],
            "face": [
                "petite cute face",
                "small delicate face",
                "tiny cute face",
                "petite round face",
            ],
            "legs": ["short petite legs", "small slim legs", "petite short legs"],
            "breasts": [
                "petite small breasts",
                "small perky breasts",
                "tiny bust",
                "petite flat chest",
                "small delicate breasts",
            ],
            "butt": [
                "petite small butt",
                "tiny round butt",
                "small petite ass",
                "compact petite butt",
            ],
        },
    },
    "curvy": {
        "driver_slider": "thick_weighting",
        "slots": {
            "body": [
                "curvy body",
                "hourglass curves",
                "voluptuous curvy figure",
                "curvaceous body",
                "lush curves",
                "dramatic hourglass figure",
                "very curvy body",
                "extreme hourglass curves",
                "soft curvy figure",
            ],
            "waist": [
                "curvy narrow waist",
                "hourglass waist",
                "pinched curvy waist",
                "small waist with big curves",
            ],
            "hips": [
                "curvy wide hips",
                "hourglass hips",
                "dramatic curvy hips",
                "lush wide hips",
            ],
            "breasts": [
                "curvy big breasts",
                "hourglass bust",
                "voluptuous curvy breasts",
            ],
            "butt": ["curvy big butt", "hourglass butt", "voluptuous curvy ass"],
        },
    },
    "bbw": {
        "driver_slider": "bbw_weighting",
        "slots": {
            "body": _pool(
                [
                    "BBW body",
                    "plump BBW figure",
                    "fat BBW body",
                    "very fat body",
                    "obese BBW figure",
                    "huge fat body",
                    "massive BBW figure",
                    "SSBBW body",
                    "extremely fat body",
                    "enormous plump body",
                    "soft fat figure",
                    "heavyset BBW body",
                    "gigantic fat body",
                ]
            ),
            "belly": _pool(
                [
                    "big soft belly",
                    "huge plump belly",
                    "enormous soft belly",
                    "massive fat belly",
                    "gigantic round belly",
                    "hanging fat belly",
                    "very big belly",
                    "plush huge tummy",
                    "fat belly rolls",
                    "soft belly folds",
                    "enormous belly apron",
                ]
            ),
            "butt": [
                "huge BBW butt",
                "enormous fat butt",
                "gigantic BBW butt",
                "massive fat ass",
                "huge plump butt",
                "extremely wide fat butt",
            ],
            "breasts": [
                "huge BBW breasts",
                "enormous heavy breasts",
                "gigantic BBW breasts",
                "massive fat breasts",
                "huge soft bust",
                "enormous plump breasts",
            ],
            "thighs": [
                "huge fat thighs",
                "enormous plump thighs",
                "massive BBW thighs",
                "very thick fat thighs",
            ],
            "face": [
                "fat round face",
                "chubby BBW face",
                "full fat cheeks",
                "double chin fat face",
                "soft plump face",
            ],
            "arms": [
                "fat soft arms",
                "huge plump arms",
                "massive fat arms",
                "soft BBW arms",
            ],
        },
    },
    "athletic": {
        "driver_slider": "muscle",
        "slots": {
            "body": _pool(
                [
                    "athletic body",
                    "toned athletic figure",
                    "muscular athletic body",
                    "fit toned body",
                    "sporty muscular figure",
                    "lean athletic body",
                    "very athletic body",
                    "ripped athletic figure",
                    "strong fit body",
                    "sculpted athletic body",
                    "gym-toned figure",
                    "powerful athletic body",
                ]
            ),
            "belly": [
                "toned belly",
                "defined sixpack abs",
                "ripped sixpack",
                "visible abdominal muscles",
                "chiseled abs",
                "hard flat abs",
                "deep sixpack definition",
                "athletic toned stomach",
            ],
            "arms": [
                "toned arms",
                "defined arm muscles",
                "muscular arms",
                "biceps definition",
                "strong athletic arms",
                "ripped arms",
                "veiny muscular arms",
                "sculpted shoulders and arms",
            ],
            "butt": [
                "firm athletic butt",
                "muscular round butt",
                "toned lifted butt",
                "hard athletic ass",
                "squat-built butt",
                "perky muscular butt",
            ],
            "legs": [
                "muscular legs",
                "toned athletic thighs",
                "strong quad muscles",
                "defined leg muscles",
                "powerful athletic legs",
            ],
            "back": [
                "defined back muscles",
                "athletic V-shaped back",
                "muscular shoulder blades",
                "toned upper back",
            ],
        },
    },
    "muscular": {
        "driver_slider": "muscle",
        "slots": {
            "body": [
                "muscular body",
                "very muscular figure",
                "bodybuilder body",
                "huge muscle mass",
                "extremely muscular body",
                "powerful physique",
                "massive muscular figure",
                "ripped bodybuilder physique",
            ],
            "arms": [
                "huge biceps",
                "massive muscular arms",
                "veiny bodybuilder arms",
                "enormous arm muscles",
            ],
            "belly": [
                "ripped eightpack abs",
                "extremely defined abs",
                "hard chiseled core",
            ],
            "legs": [
                "huge muscular thighs",
                "massive quad muscles",
                "bodybuilder legs",
            ],
            "butt": ["hard muscular butt", "massive glute muscles", "bodybuilder butt"],
        },
    },
    "hourglass": {
        "driver_slider": "thick_weighting",
        "slots": {
            "body": [
                "hourglass figure",
                "dramatic hourglass body",
                "classic hourglass curves",
                "extreme hourglass figure",
                "perfect hourglass proportions",
            ],
            "waist": [
                "tiny hourglass waist",
                "pinched wasp waist",
                "very narrow waist",
            ],
            "breasts": ["hourglass big breasts", "full hourglass bust"],
            "hips": ["hourglass wide hips", "dramatic wide hips"],
            "butt": ["hourglass big butt", "round hourglass ass"],
        },
    },
    "tall": {
        "driver_slider": "height",
        "slots": {
            "body": [
                "tall body",
                "very tall figure",
                "towering tall body",
                "long tall proportions",
                "amazon tall figure",
                "giantess tall body",
            ],
            "legs": [
                "very long legs",
                "extremely long legs",
                "towering long legs",
                "endless long legs",
            ],
            "face": ["tall elegant face", "long elegant face"],
        },
    },
    "short": {
        "driver_slider": "height",
        "slots": {
            "body": [
                "short body",
                "very short figure",
                "compact short body",
                "petite short figure",
                "tiny short body",
            ],
            "legs": ["short legs", "very short legs", "compact short legs"],
            "face": ["cute short-girl face", "petite cute face"],
        },
    },
    "soft": {
        "driver_slider": "belly",
        "slots": {
            "body": [
                "soft body",
                "plush soft figure",
                "cushiony soft body",
                "pillowy soft figure",
                "squishy soft body",
                "velvety soft body",
            ],
            "belly": ["soft squishy belly", "plush soft tummy", "pillowy belly"],
            "breasts": [
                "soft pillowy breasts",
                "squishy soft breasts",
                "plush soft bust",
            ],
            "butt": ["soft pillowy butt", "squishy soft ass", "plush soft butt"],
            "skin": ["soft velvety skin", "silky soft skin", "smooth soft skin"],
        },
    },
}

# --------------------------------------------------------- archetypes
ARCHETYPE_SYNONYMS = {
    "bimbo": [
        "bimbo look",
        "bimbo makeup",
        "bimbo lips",
        "bimbo blonde hair",
        "bimbo styling",
        "glam bimbo look",
        "bimbo pink outfit",
        "overdone bimbo makeup",
        "bimbo doll face",
    ],
    "goth": [
        "goth look",
        "dark goth makeup",
        "black goth outfit",
        "goth pale skin",
        "goth choker",
        "dark romantic goth style",
        "goth black lipstick",
        "goth fishnet styling",
    ],
    "emo": [
        "emo look",
        "emo hairstyle",
        "emo side-swept bangs",
        "emo dark makeup",
        "emo black eyeliner",
        "emo scene style",
        "emo striped outfit",
    ],
    "nerd": [
        "nerd look",
        "nerdy glasses",
        "geeky cute look",
        "nerd girl styling",
        "bookish nerd look",
        "cute geek face",
        "nerdy freckles and glasses",
    ],
    "tomboy": [
        "tomboy look",
        "tomboy short hair",
        "tomboy sporty outfit",
        "boyish cute look",
        "tomboy cap and hoodie",
        "androgynous tomboy style",
    ],
    "cheerleader": [
        "cheerleader outfit",
        "cheerleader ponytail",
        "cheer uniform",
        "sporty cheerleader look",
        "cheerleader skirt",
        "pom-pom cheer style",
    ],
    "maid": [
        "maid outfit",
        "french maid dress",
        "maid headband",
        "maid apron",
        "cute maid look",
        "maid stockings",
        "classic maid uniform",
    ],
    "nurse": [
        "nurse outfit",
        "nurse uniform",
        "nurse cap",
        "sexy nurse look",
        "white nurse dress",
        "medical nurse styling",
    ],
    "teacher": [
        "teacher look",
        "strict teacher outfit",
        "teacher glasses and bun",
        "classroom teacher styling",
        "elegant teacher dress",
    ],
    "secretary": [
        "secretary look",
        "office secretary outfit",
        "secretary glasses",
        "tight office dress",
        "professional secretary styling",
    ],
    "businesswoman": [
        "businesswoman suit",
        "power suit look",
        "corporate elegant outfit",
        "boss lady styling",
        "tailored business dress",
    ],
    "stripper": [
        "stripper look",
        "stripper heels",
        "pole dancer outfit",
        "glam stripper makeup",
        "strip club styling",
        "exotic dancer look",
    ],
    "escort": [
        "high class escort look",
        "elegant escort dress",
        "luxury escort styling",
        "glamorous escort makeup",
        "expensive escort outfit",
    ],
    "gamer_egirl": [
        "e-girl look",
        "gamer girl headset",
        "e-girl makeup",
        "gaming room streamer look",
        "cat-ear headphones",
        "e-girl blush makeup",
        "streamer girl styling",
    ],
    "alt": [
        "alt girl look",
        "alternative fashion",
        "alt colored hair",
        "alt piercings and tattoos",
        "alternative makeup",
        "alt street style",
    ],
    "punk": [
        "punk look",
        "punk mohawk hair",
        "punk leather jacket",
        "punk studded outfit",
        "rebel punk style",
        "punk ripped fishnets",
    ],
    "biker": [
        "biker look",
        "leather biker jacket",
        "biker boots",
        "motorcycle girl style",
        "biker tattoos",
        "tough biker look",
    ],
    "cowgirl": [
        "cowgirl outfit",
        "cowboy hat",
        "western cowgirl boots",
        "cowgirl denim shorts",
        "country girl look",
        "rodeo cowgirl style",
    ],
    "princess": [
        "princess dress",
        "royal princess look",
        "princess tiara",
        "elegant princess gown",
        "fairytale princess styling",
    ],
    "queen": [
        "queen look",
        "royal queen crown",
        "regal queen dress",
        "majestic queen styling",
        "dominant queen aura",
    ],
    "witch": [
        "witch look",
        "witch hat",
        "dark witch dress",
        "gothic witch style",
        "magical witch outfit",
        "witchy makeup",
    ],
    "vampire": [
        "vampire look",
        "vampire fangs",
        "gothic vampire dress",
        "pale vampire skin",
        "dark vampire makeup",
        "vampire queen look",
    ],
    "angel": [
        "angel look",
        "angel wings",
        "white angel dress",
        "halo angel styling",
        "pure angel face",
        "heavenly angel outfit",
    ],
    "demon": [
        "demon look",
        "demon horns",
        "dark demon outfit",
        "succubus look",
        "demon wings and tail",
        "hellish demon styling",
    ],
    "catgirl": [
        "catgirl ears",
        "catgirl tail",
        "neko catgirl look",
        "cat paw gloves",
        "cute catgirl outfit",
        "catgirl maid style",
    ],
    "bunny": [
        "bunny girl outfit",
        "bunny ears",
        "playboy bunny look",
        "bunny tail costume",
        "bunny girl stockings",
    ],
    "housewife": [
        "housewife look",
        "retro housewife dress",
        "domestic housewife styling",
        "classic housewife apron",
        "elegant housewife hair",
    ],
    "librarian": [
        "librarian look",
        "librarian glasses",
        "bookish librarian outfit",
        "quiet librarian styling",
        "library girl look",
    ],
    "waitress": [
        "waitress uniform",
        "retro waitress outfit",
        "diner waitress look",
        "waitress apron and skirt",
    ],
    "bartender": ["bartender look", "bar girl outfit", "cocktail bartender styling"],
    "influencer": [
        "influencer look",
        "instagram model styling",
        "social media glam look",
        "influencer makeup",
        "trendy influencer outfit",
    ],
    "model": [
        "fashion model look",
        "runway model styling",
        "editorial model face",
        "supermodel proportions",
        "high fashion model outfit",
    ],
    "athlete": [
        "athlete look",
        "sporty athlete outfit",
        "gym girl look",
        "fitness model styling",
        "athletic sportswear",
    ],
    "hijabi": [
        "hijabi look",
        "elegant hijab styling",
        "modest hijabi outfit",
        "beautiful hijab wrap",
        "hijabi makeup look",
    ],
    "nun": [
        "nun outfit",
        "nun habit",
        "dark nun look",
        "gothic nun styling",
        "classic nun dress",
    ],
    "dominatrix": [
        "dominatrix look",
        "latex dominatrix outfit",
        "femdom styling",
        "dominant leather outfit",
        "mistress look",
        "dominatrix heels",
    ],
    "girl_next_door": [
        "girl next door look",
        "natural cute neighbor look",
        "sweet casual girl-next-door styling",
        "fresh natural makeup",
    ],
    "shy": [
        "shy expression",
        "shy blushing face",
        "timid cute look",
        "bashful shy smile",
        "shy downcast eyes",
    ],
    "nympho": [
        "nympho expression",
        "lustful eager look",
        "desperate horny expression",
        "nymphomaniac styling",
        "insatiable look",
    ],
}


# ----------------------------------------------------------- metaphors
# Paraphrases and metaphors (user 2026-12-22): "like an hourglass",
# "like a fridge", truck allusions for overweight models / ass.
# Metaphors reinforce a feature at another prompt place with a picture
# instead of a plain adjective; they never replace the concrete slider
# synonym and never appear for slim/petite selections.
METAPHOR_POOLS = {
    "hourglass": {
        "families": ("hourglass", "curvy", "thick", "milf"),
        "slots": {
            "body": [
                "figure like an hourglass",
                "body shaped like an hourglass",
                "classic hourglass silhouette",
                "waist pinched like an hourglass",
                "curves like an hourglass",
                "hourglass proportions",
                "body like a vintage pin-up hourglass",
                "silhouette like an hourglass timer",
            ],
            "waist": [
                "waist narrow like the middle of an hourglass",
                "midriff pinched like an hourglass neck",
            ],
            "hips": [
                "hips flaring out like the base of an hourglass",
                "wide hips like an hourglass bottom",
            ],
            "breasts": ["bust full like the top of an hourglass"],
        },
    },
    "fridge": {
        "families": ("bbw", "thick"),
        "slots": {
            "body": [
                "built like a fridge",
                "body like a fridge",
                "fridge-shaped body",
                "wide like a fridge door",
                "built like a double-door fridge",
                "body broad like a refrigerator",
                "fridge-built figure",
                "solid like a fridge",
                "wide and boxy like a fridge",
                "built like a commercial fridge",
            ],
            "butt": [
                "ass wide like a fridge door",
                "butt broad like the back of a fridge",
                "rear end like a fridge",
            ],
            "belly": [
                "belly round like a fridge door bulging open",
                "stomach full like a stocked fridge",
            ],
            "hips": ["hips wide like a fridge", "hip width like a fridge door"],
        },
    },
    "truck": {
        "families": ("bbw", "thick"),
        "slots": {
            "butt": [
                "ass like a dump truck",
                "dump truck ass",
                "backed up like a truck",
                "butt wide like a truck bed",
                "ass like the back of a truck",
                "truck-sized ass",
                "rear end like a wide-load truck",
                "ass built like a dump truck bed",
                "booty like a truckload",
                "wide-load ass",
                "ass with its own zip code like a truck route",
                "butt like a semi truck trailer",
            ],
            "body": [
                "built like a truck",
                "body like a dump truck",
                "wide-load figure",
                "double-wide body",
                "built like a semi truck",
                "truck-built figure",
                "body wide like a truck cab",
                "heavy like a loaded truck",
            ],
            "hips": [
                "hips wide like a truck axle",
                "wide-load hips",
                "hips like a truck bed",
            ],
            "thighs": ["thighs thick like truck tires", "legs sturdy like truck axles"],
            "breasts": [
                "breasts heavy like a truckload",
                "bust loaded like a truck bed",
            ],
        },
    },
    "overweight_general": {
        "families": ("bbw", "thick"),
        "slots": {
            "body": [
                "built like a brick house",
                "body like a waterbed",
                "figure like a beanbag chair",
                "soft like a marshmallow",
                "body like a beach ball",
                "round like a bowling ball",
                "built like a tank",
                "solid like a boulder",
                "body like a sack of potatoes",
                "plush like a teddy bear",
                "figure like a pear",
                "apple-shaped body",
                "body like a snowman",
                "soft like a pillow fort",
            ],
            "belly": [
                "belly like a beach ball",
                "stomach round like a globe",
                "belly like a waterbed",
                "tummy soft like dough",
                "belly like a full shopping bag",
                "round like a pumpkin belly",
            ],
            "butt": [
                "ass like two beach balls",
                "butt like two watermelons",
                "cheeks like two basketballs",
                "ass like a shelf",
                "butt you could set a drink on",
                "shelf booty",
                "ass like a beanbag",
                "cheeks like two pillows",
                "butt like a wide sofa cushion",
            ],
            "breasts": [
                "breasts like two melons",
                "boobs like watermelons",
                "bust like two beach balls",
                "breasts like heavy sacks",
                "chest like a shelf",
            ],
            "thighs": [
                "thighs like tree trunks",
                "legs thick like pillars",
                "thighs like two hams",
                "legs like sturdy columns",
            ],
            "face": [
                "cheeks like a chipmunk",
                "face round like the moon",
                "cheeks soft like dumplings",
            ],
        },
    },
    "slim_metaphors": {
        "families": ("slim", "petite"),
        "slots": {
            "body": [
                "figure like a willow branch",
                "body like a ballerina",
                "slim like a runway model",
                "figure like a reed",
                "body like a gymnast",
                "light like a feather",
            ],
            "waist": ["waist like a wasp", "midriff narrow like a ribbon"],
            "legs": ["legs like a gazelle", "legs long like a dancer"],
        },
    },
    "athletic_metaphors": {
        "families": ("athletic", "muscular"),
        "slots": {
            "body": [
                "built like an athlete",
                "body like a sprinter",
                "figure like a gymnast",
                "built like a racehorse",
                "body sculpted like a statue",
            ],
            "butt": [
                "ass firm like a sprinter",
                "butt built by squats like an athlete",
            ],
            "belly": ["abs hard like a washboard", "stomach flat like a board"],
        },
    },
    "youth_metaphors": {
        "families": ("youth",),
        "slots": {
            "face": [
                "face fresh like morning dew",
                "skin glowing like sunrise",
                "look fresh like spring",
            ],
            "body": [
                "body light and fresh like spring",
                "figure fresh and youthful like a college girl",
            ],
        },
    },
    "milf_metaphors": {
        "families": ("milf", "mature"),
        "slots": {
            "body": [
                "curves like a vintage pin-up",
                "body ripe like a peach",
                "figure like a classic movie star",
                "curves like a wine glass",
            ],
            "breasts": ["breasts full and ripe like melons"],
            "butt": ["ass round and ripe like a peach"],
        },
    },
}


# ------------------------------------------------------------ sliders
# Slider -> (slot, tier thresholds with synonym phrase pools).
# Phrases are generated from noun synonyms x tier adjectives, so each
# slider carries dozens of wordings per tier instead of one phrase.
def _tiers(nouns, tier_adjs):
    """tier_adjs: list of (threshold, [adjectives]) -> phrase pools."""
    return [(thr, [f"{a} {n}" for a in adjs for n in nouns]) for thr, adjs in tier_adjs]


_STD = [
    (8, ["noticeable", "visible", "defined", "shapely"]),
    (14, ["big", "large", "full", "prominent", "pronounced"]),
    (20, ["huge", "massive", "very big", "heavy", "thick"]),
    (26, ["enormous", "gigantic", "colossal", "extremely huge"]),
    (30, ["unrealistically gigantic", "mega", "supersized", "king-size"]),
]
_SOFT_T = [
    (8, ["soft", "smooth", "gentle"]),
    (14, ["very soft", "plush", "pillowy"]),
    (20, ["extremely soft", "squishy", "cushiony"]),
    (26, ["marshmallow-soft", "cloud-soft", "ultra-soft"]),
]

SLIDER_SYNONYMS = {
    "breast_size": (
        "breasts",
        _tiers(["breasts", "boobs", "bust", "chest", "tits", "breast volume"], _STD),
    ),
    "butt_size": (
        "butt",
        _tiers(["butt", "ass", "booty", "rear", "buttocks", "backside"], _STD),
    ),
    "hips": ("hips", _tiers(["hips", "hip width", "pelvis", "hip curves"], _STD)),
    "thighs": ("thighs", _tiers(["thighs", "thigh volume", "upper legs"], _STD)),
    "belly": (
        "belly",
        _tiers(
            ["belly", "tummy", "stomach", "midriff", "abdomen"],
            _SOFT_T + [(28, ["huge plump", "enormous soft"])],
        ),
    ),
    "waist": (
        "waist",
        [
            (
                0,
                [
                    "tiny waist",
                    "mini waist",
                    "extremely narrow waist",
                    "wasp waist",
                    "pinched waist",
                ],
            ),
            (6, ["very narrow waist", "slim narrow waist", "small waist"]),
            (12, ["narrow waist", "slim waist", "defined waist"]),
        ],
    ),
    "height": (
        "body",
        _tiers(
            ["height", "tall stature", "tall proportions"],
            [
                (16, ["tall", "long"]),
                (24, ["very tall", "towering"]),
                (29, ["giantess", "extremely tall"]),
            ],
        ),
    ),
    "weight": (
        "body",
        _tiers(
            ["body weight", "heavyset build", "heavy figure"],
            [
                (16, ["heavy", "hefty", "solid"]),
                (24, ["very heavy", "massive", "huge"]),
                (29, ["extremely heavy", "gigantic"]),
            ],
        ),
    ),
    "muscle": (
        "body",
        _tiers(
            ["muscles", "muscle definition", "muscle mass"],
            [
                (12, ["toned", "defined", "athletic"]),
                (20, ["muscular", "ripped", "sculpted"]),
                (27, ["huge", "bodybuilder", "extremely muscular"]),
            ],
        ),
    ),
    "shoulder_width": (
        "body",
        _tiers(
            ["shoulders", "shoulder width"],
            [(16, ["broad", "wide"]), (24, ["very broad", "massive"])],
        ),
    ),
    "arm_size": ("arms", _tiers(["arms", "upper arms", "biceps"], _STD)),
    "leg_size": ("legs", _tiers(["legs", "calves", "lower legs"], _STD)),
    "neck_length": (
        "face",
        _tiers(
            ["neck", "long neck"],
            [(16, ["long", "elegant"]), (24, ["very long", "swan-like"])],
        ),
    ),
    "hair_length": (
        "hair",
        _tiers(
            ["hair", "long hair", "hair length"],
            [
                (12, ["long", "flowing"]),
                (20, ["very long", "waist-length"]),
                (26, ["extremely long", "hip-length", "floor-length"]),
            ],
        ),
    ),
    "hair_volume": (
        "hair",
        _tiers(
            ["hair volume", "thick hair", "full hair"],
            [
                (14, ["voluminous", "thick", "full"]),
                (24, ["extremely voluminous", "huge", "wild"]),
            ],
        ),
    ),
    "skin_gloss": (
        "skin",
        _tiers(
            ["glossy skin", "shiny skin", "oiled skin", "wet-look skin"],
            [
                (12, ["glossy", "shiny"]),
                (20, ["very glossy", "oiled", "wet"]),
                (27, ["extremely glossy", "dripping wet-look", "mirror-shiny"]),
            ],
        ),
    ),
    "freckles": (
        "skin",
        _tiers(
            ["freckles", "freckled skin", "freckle pattern"],
            [
                (10, ["light", "subtle"]),
                (18, ["visible", "dense"]),
                (26, ["heavy", "full-face", "extremely dense"]),
            ],
        ),
    ),
    "makeup": (
        "face",
        _tiers(
            ["makeup", "glam makeup", "makeup look"],
            [
                (10, ["light", "natural"]),
                (18, ["glam", "heavy", "bold"]),
                (26, ["extreme glam", "overdone", "dramatic"]),
            ],
        ),
    ),
    "areola_size": (
        "breasts",
        _tiers(
            ["areolas", "areola diameter"],
            [
                (12, ["big", "large", "wide"]),
                (20, ["huge", "very large"]),
                (27, ["enormous", "gigantic", "plate-sized"]),
            ],
        ),
    ),
    "areola_puffiness": (
        "breasts",
        _tiers(
            ["puffy areolas", "raised areolas"],
            [(12, ["puffy", "raised"]), (22, ["very puffy", "swollen"])],
        ),
    ),
    "nipple_size": (
        "breasts",
        _tiers(
            ["nipples", "nipple size"],
            [
                (12, ["big", "large"]),
                (20, ["huge", "thick"]),
                (27, ["enormous", "gigantic"]),
            ],
        ),
    ),
    "nipple_protrusion": (
        "breasts",
        _tiers(
            ["erect nipples", "protruding nipples", "hard nipples"],
            [(12, ["erect", "pointy"]), (22, ["very erect", "extremely protruding"])],
        ),
    ),
    "breast_sag": (
        "breasts",
        _tiers(
            ["saggy breasts", "hanging breasts", "drooping bust"],
            [
                (12, ["slightly saggy", "soft hanging"]),
                (20, ["saggy", "heavy hanging"]),
                (27, ["very saggy", "extremely drooping"]),
            ],
        ),
    ),
    "breast_perkiness": (
        "breasts",
        _tiers(
            ["perky breasts", "lifted breasts", "firm upright bust"],
            [(12, ["perky", "lifted"]), (22, ["very perky", "extremely firm"])],
        ),
    ),
    "butt_sag": (
        "butt",
        _tiers(
            ["saggy butt", "hanging butt", "drooping ass"],
            [
                (12, ["slightly saggy", "soft hanging"]),
                (22, ["very saggy", "heavy hanging"]),
            ],
        ),
    ),
    "butt_perkiness": (
        "butt",
        _tiers(
            ["perky butt", "lifted butt", "high round ass"],
            [
                (12, ["perky", "lifted", "high"]),
                (22, ["very perky", "extremely lifted"]),
            ],
        ),
    ),
    "mons_pubis_size": (
        "anatomy",
        _tiers(
            ["mons pubis", "pubic mound", "liebeshügel", "puffy mound"],
            [
                (12, ["prominent", "puffy", "full"]),
                (20, ["big puffy", "large swollen", "very prominent"]),
                (27, ["enormous puffy", "gigantic swollen", "extremely prominent"]),
            ],
        ),
    ),
    "labia_majora_size": (
        "anatomy",
        _tiers(
            ["outer labia", "labia majora", "meaty lips"],
            [
                (12, ["meaty", "full", "puffy"]),
                (20, ["big meaty", "very full", "swollen"]),
                (27, ["enormous meaty", "gigantic puffy"]),
            ],
        ),
    ),
    "labia_minora_size": (
        "anatomy",
        _tiers(
            ["inner labia", "labia minora", "meat curtains"],
            [
                (12, ["visible", "long", "protruding"]),
                (20, ["very long", "hanging", "prominent"]),
                (27, ["extremely long", "huge hanging", "gigantic"]),
            ],
        ),
    ),
    "meat_curtains": (
        "anatomy",
        _tiers(
            ["meat curtains", "hanging inner labia", "long labia lips"],
            [
                (12, ["visible", "long"]),
                (20, ["very long", "prominent"]),
                (27, ["extremely long", "enormous"]),
            ],
        ),
    ),
    "innie_outie": (
        "anatomy",
        [
            (0, ["innie pussy", "closed innie lips", "tucked-in labia"]),
            (16, ["outie pussy", "protruding outie lips", "visible outie labia"]),
            (26, ["extreme outie", "very protruding outie lips"]),
        ],
    ),
    "vaginal_opening_size": (
        "anatomy",
        _tiers(
            ["vaginal opening", "pussy opening", "hole"],
            [
                (12, ["open", "visible"]),
                (20, ["wide open", "gaping"]),
                (27, ["extremely gaping", "huge open"]),
            ],
        ),
    ),
    "tight_loose": (
        "anatomy",
        [
            (0, ["very tight pussy", "extremely tight hole", "tiny tight opening"]),
            (8, ["tight pussy", "snug tight hole"]),
            (20, ["loose pussy", "relaxed loose hole"]),
            (27, ["very loose gaping pussy", "extremely loose hole"]),
        ],
    ),
    "gaping": (
        "anatomy",
        _tiers(
            ["gaping pussy", "gaping hole", "open gaping vagina"],
            [
                (12, ["gaping", "open"]),
                (20, ["wide gaping", "very open"]),
                (27, ["extremely gaping", "huge gaping"]),
            ],
        ),
    ),
    "clit_size": (
        "anatomy",
        _tiers(
            ["clit", "clitoris", "clit head"],
            [
                (12, ["big", "large", "swollen"]),
                (20, ["very big", "huge", "thick"]),
                (27, ["enormous", "gigantic", "penis-like"]),
            ],
        ),
    ),
    "clit_protrusion": (
        "anatomy",
        _tiers(
            ["protruding clit", "erect clitoris"],
            [
                (12, ["protruding", "erect"]),
                (22, ["very protruding", "extremely erect"]),
            ],
        ),
    ),
    "anus_size": (
        "anatomy",
        _tiers(
            ["anus", "asshole", "anal opening"],
            [
                (12, ["visible", "open"]),
                (20, ["gaping", "wide open"]),
                (27, ["extremely gaping", "huge open"]),
            ],
        ),
    ),
    "wetness": (
        "anatomy",
        _tiers(
            ["wet pussy", "dripping wetness", "glistening wet lips"],
            [
                (10, ["wet", "glistening"]),
                (18, ["very wet", "dripping"]),
                (26, ["extremely wet", "soaking dripping", "flooded"]),
            ],
        ),
    ),
    "cameltoe": (
        "clothing",
        _tiers(
            ["cameltoe", "camel toe outline", "pussy outline through clothes"],
            [
                (10, ["visible", "subtle"]),
                (18, ["clear", "pronounced", "defined"]),
                (26, ["extremely pronounced", "huge", "obvious"]),
            ],
        ),
    ),
    "eye_size": (
        "face",
        _tiers(
            ["eyes", "doe eyes", "round eyes"],
            [
                (12, ["big", "large", "round"]),
                (20, ["very big", "huge doe"]),
                (27, ["extremely big", "gigantic round", "anime-big"]),
            ],
        ),
    ),
    "eyelash_length": (
        "face",
        _tiers(
            ["eyelashes", "lashes"],
            [
                (12, ["long", "full"]),
                (20, ["very long", "thick"]),
                (27, ["extremely long", "dramatic false"]),
            ],
        ),
    ),
    "lip_fullness": (
        "face",
        _tiers(
            ["lips", "full lips", "plump lips"],
            [
                (12, ["full", "plump", "thick"]),
                (20, ["very full", "huge plump"]),
                (27, ["enormous", "gigantic filler"]),
            ],
        ),
    ),
    "lipstick_intensity": (
        "face",
        _tiers(
            ["lipstick", "lip color"],
            [
                (10, ["visible", "glossy"]),
                (18, ["bold", "strong"]),
                (26, ["extreme", "overdrawn dramatic"]),
            ],
        ),
    ),
    "double_chin": (
        "face",
        _tiers(
            ["double chin", "under-chin fat", "chin fold"],
            [
                (10, ["soft", "slight"]),
                (18, ["clear", "visible"]),
                (26, ["pronounced", "huge", "deep"]),
            ],
        ),
    ),
    "cheek_fullness": (
        "face",
        _tiers(
            ["cheeks", "full cheeks", "bäckchen", "apple cheeks"],
            [
                (10, ["full", "round", "soft"]),
                (18, ["very full", "chubby", "plump"]),
                (26, ["extremely chubby", "huge round"]),
            ],
        ),
    ),
    "blushed_cheeks": (
        "face",
        _tiers(
            ["blushed cheeks", "rosy cheeks", "red cheeks"],
            [
                (10, ["rosy", "lightly blushed"]),
                (18, ["blushed", "red"]),
                (26, ["strongly blushed", "deep red", "flushed"]),
            ],
        ),
    ),
    "dimples": (
        "face",
        _tiers(
            ["dimples", "cheek dimples", "smile dimples"],
            [(10, ["visible", "cute"]), (20, ["deep", "pronounced"])],
        ),
    ),
    "jawline_sharpness": (
        "face",
        _tiers(
            ["jawline", "jaw definition"],
            [
                (12, ["defined", "sharp"]),
                (20, ["very sharp", "chiseled"]),
                (27, ["extremely sharp", "razor-sharp"]),
            ],
        ),
    ),
    "face_angularity": (
        "face",
        _tiers(
            ["angular face", "kantiges gesicht", "sharp bone structure"],
            [
                (12, ["angular", "defined"]),
                (20, ["very angular", "striking"]),
                (27, ["extremely angular", "razor-sharp"]),
            ],
        ),
    ),
    "cheekbone_prominence": (
        "face",
        _tiers(
            ["cheekbones", "high cheekbones"],
            [(12, ["prominent", "high"]), (22, ["very prominent", "extremely high"])],
        ),
    ),
    "face_fat": (
        "face",
        _tiers(
            ["face fat", "chubby face", "round fat face"],
            [
                (10, ["soft", "round"]),
                (18, ["chubby", "full"]),
                (26, ["very fat", "extremely chubby"]),
            ],
        ),
    ),
    "cellulite": (
        "skin",
        _tiers(
            ["cellulite", "orange-peel skin", "dimpled skin"],
            [
                (10, ["light", "visible"]),
                (18, ["clear", "dimpled"]),
                (26, ["heavy", "deep", "extremely dimpled"]),
            ],
        ),
    ),
    "stretch_marks": (
        "skin",
        _tiers(
            ["stretch marks", "tiger stripes", "striae"],
            [
                (10, ["light", "faint"]),
                (18, ["visible", "clear"]),
                (26, ["heavy", "deep", "extremely visible"]),
            ],
        ),
    ),
    "acne": (
        "skin",
        _tiers(
            ["acne", "blemishes", "skin impurities", "pimples"],
            [
                (10, ["light", "visible"]),
                (18, ["clear", "many"]),
                (26, ["heavy", "severe", "extremely blemished"]),
            ],
        ),
    ),
    "body_hair": (
        "skin",
        [
            (
                0,
                [
                    "completely smooth skin",
                    "hairless smooth body",
                    "silky smooth hairless",
                ],
            ),
            (8, ["peach fuzz body hair", "fine light body hair", "soft peach fuzz"]),
            (16, ["visible body hair", "natural body hair", "light stubble"]),
            (22, ["thick body hair", "unshaved natural hair", "full body hair"]),
            (
                28,
                [
                    "extremely hairy body",
                    "full bush hair everywhere",
                    "very hairy unshaved",
                ],
            ),
        ],
    ),
    "pubic_hair": (
        "anatomy",
        [
            (
                0,
                [
                    "completely shaved pussy",
                    "smooth hairless mons",
                    "bald smooth pussy",
                ],
            ),
            (8, ["light stubble pubic hair", "trimmed pubic hair", "peach fuzz mons"]),
            (16, ["natural pubic hair", "visible bush", "trimmed bush"]),
            (22, ["full bush", "thick pubic hair", "unshaved bush"]),
            (28, ["extremely full bush", "huge wild bush", "very hairy full bush"]),
        ],
    ),
    "nail_length": (
        "hands",
        _tiers(
            ["nails", "long nails", "fingernails"],
            [(12, ["long", "manicured"]), (22, ["very long", "stiletto", "claw"])],
        ),
    ),
    "youth_imprint": (
        "face",
        _tiers(
            ["youthful look", "young look", "fresh look"],
            [
                (10, ["youthful", "fresh", "young"]),
                (18, ["very youthful", "very fresh", "girlish"]),
                (26, ["extremely youthful", "ultra-fresh", "very girlish"]),
            ],
        ),
    ),
    "milf_imprint": (
        "body",
        _tiers(
            ["womanly look", "mature look", "feminine maturity"],
            [
                (10, ["womanly", "mature"]),
                (18, ["very womanly", "ripe"]),
                (26, ["extremely womanly", "very ripe"]),
            ],
        ),
    ),
    "thick_weighting": (
        "body",
        _tiers(
            ["thick build", "thick figure"],
            [
                (12, ["thick", "curvy"]),
                (20, ["very thick", "voluptuous"]),
                (27, ["extremely thick", "mega-thick"]),
            ],
        ),
    ),
    "slim_weighting": (
        "body",
        _tiers(
            ["slim build", "slender figure"],
            [
                (12, ["slim", "slender"]),
                (20, ["very slim", "petite"]),
                (27, ["extremely slim", "ultra-petite"]),
            ],
        ),
    ),
    "bbw_weighting": (
        "body",
        _tiers(
            ["BBW build", "fat figure"],
            [
                (12, ["plump", "fat"]),
                (20, ["very fat", "huge"]),
                (27, ["extremely fat", "SSBBW"]),
            ],
        ),
    ),
}
LOW_VALUE_SLIDERS = {"waist", "tight_loose", "innie_outie", "body_hair", "pubic_hair"}

# Natural colour scale per body part: black .. light pink .. almost white.
COLOR_SCALE = [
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
]
COLOR_PARTS = [
    "mons pubis",
    "outer labia",
    "inner labia",
    "meat curtain edges",
    "clitoris",
    "vaginal opening",
    "areolas",
    "nipples",
    "anus",
    "skin",
    "pubic hair",
    "lips",
    "cheeks",
    "hair",
    "eyes",
]
HAIR_COLORS = [
    "jet black",
    "black",
    "dark brown",
    "brown",
    "chestnut",
    "auburn",
    "red",
    "ginger",
    "strawberry blonde",
    "blonde",
    "platinum blonde",
    "ash blonde",
    "dirty blonde",
    "grey",
    "silver",
    "white",
    "pink",
    "blue",
    "purple",
    "green",
    "teal",
    "two-tone",
    "rainbow",
    "harley-quinn two-tone",
    "split-dyed",
    "pastel pink",
    "lavender",
]
EYE_COLORS = [
    "dark brown",
    "brown",
    "hazel",
    "amber",
    "green",
    "emerald green",
    "blue",
    "ice blue",
    "grey",
    "violet",
    "black",
    "heterochromia",
]
SKIN_TONES = [
    "porcelain white",
    "very pale",
    "pale",
    "fair",
    "light",
    "medium",
    "olive",
    "tan",
    "golden tan",
    "bronze",
    "brown",
    "dark brown",
    "deep ebony",
    "rich black",
    "warm caramel",
    "honey",
    "sand",
]

SLOT_ORDER = (
    "face",
    "eyes",
    "hair",
    "skin",
    "body",
    "breasts",
    "waist",
    "belly",
    "hips",
    "thighs",
    "legs",
    "arms",
    "hands",
    "back",
    "butt",
    "anatomy",
    "clothing",
    "styling",
)
CONFLICTS = (
    ("thick", "slim"),
    ("bbw", "slim"),
    ("petite", "bbw"),
    ("youth", "milf"),
    ("youth", "mature"),
    ("slim", "bbw"),
)


def synonym_count() -> dict:
    """Total vocabulary size across all pools (for reports/tests)."""
    fam = sum(len(p) for f in SYNONYM_FAMILIES.values() for p in f["slots"].values())
    arch = sum(len(v) for v in ARCHETYPE_SYNONYMS.values())
    slider = sum(
        len(pool) for _, tiers in SLIDER_SYNONYMS.values() for _, pool in tiers
    )
    words = sum(len(v) for v in SIZE_WORDS.values()) + len(
        SOFT_WORDS
        + FIRM_WORDS
        + YOUTH_WORDS
        + MATURE_WORDS
        + THICK_WORDS
        + SLIM_WORDS
        + SKIN_WORDS
        + HAIR_WORDS
        + EYE_WORDS
        + FACE_WORDS
    )
    colors = len(COLOR_SCALE) * len(COLOR_PARTS) + len(
        HAIR_COLORS + EYE_COLORS + SKIN_TONES
    )
    metaphors = sum(
        len(pool) for m in METAPHOR_POOLS.values() for pool in m["slots"].values()
    )
    return {
        "family_phrases": fam,
        "archetype_phrases": arch,
        "slider_phrases": slider,
        "word_pool": words,
        "color_phrases": colors,
        "metaphor_phrases": metaphors,
        "total": fam + arch + slider + words + colors + metaphors,
        "families": len(SYNONYM_FAMILIES),
        "archetypes": len(ARCHETYPE_SYNONYMS),
        "sliders": len(SLIDER_SYNONYMS),
    }


def _tier(value: float) -> int:
    return 3 if value >= 24 else 2 if value >= 16 else 1 if value >= 8 else 0


def _weight(value: float) -> float:
    return round(min(1.45, 1.0 + max(0.0, value - 8) * 0.02), 2)


def strip_diluters(text: str) -> tuple[str, list]:
    removed, out = [], text
    for d in sorted(DILUTERS, key=len, reverse=True):
        new = re.sub(r"\b" + re.escape(d) + r"\b", "", out, flags=re.I)
        if new != out:
            removed.append(d)
            out = new
    return re.sub(r"\s+", " ", out).strip(" ,"), removed


def slider_phrases(slider: str, value: float, variant: int = 0, count: int = 1) -> list:
    """Synonym phrases for one slider value, rotated by variant."""
    if slider not in SLIDER_SYNONYMS:
        return []
    slot, tiers = SLIDER_SYNONYMS[slider]
    chosen = None
    for threshold, pool in tiers:
        if value >= threshold:
            chosen = pool
    if chosen is None:
        return []
    if slider == "waist" and value >= 16:
        return []
    start = variant % len(chosen)
    rotated = chosen[start:] + chosen[:start]
    return [(slot, p) for p in rotated[:count]]


def slider_phrase(slider: str, value: float, variant: int = 0):
    got = slider_phrases(slider, value, variant, 1)
    return got[0] if got else None


def build_reinforced_prompt(
    age_preset: str = "teen_18",
    tags=(),
    sliders: dict | None = None,
    descriptors=(),
    archetypes=(),
    metaphors=None,
    variant: int = 0,
    seed: int = SEED_DEFAULT,
) -> dict:
    """Category once at start, huge synonym pools reinforcing it later.

    variant rotates every pool, so the same sliders can produce many
    different wordings. Stronger slider -> stronger tier, higher
    weight, more repetition slots and more synonyms per slot.
    """
    sliders = dict(sliders or {})
    preset = CATEGORY_TOKENS.get(age_preset, CATEGORY_TOKENS["teen_18"])
    families = [preset["family"]] if preset["family"] else []
    for t in tags or ():
        t = str(t).strip().lower().replace(" ", "_")
        if t in SYNONYM_FAMILIES and t not in families:
            families.append(t)

    suppressed = []
    for a, b in CONFLICTS:
        if a in families and b in families:
            if preset["family"] in (a, b):
                loser = b if preset["family"] == a else a
            else:
                va = sliders.get(SYNONYM_FAMILIES[a]["driver_slider"], 15)
                vb = sliders.get(SYNONYM_FAMILIES[b]["driver_slider"], 15)
                loser = b if va >= vb else a
            if loser in families:
                families.remove(loser)
                suppressed.append(
                    {
                        "family": loser,
                        "reason": "conflicts with stronger/selected category",
                    }
                )

    by_slot: dict[str, list] = {}
    used = set()

    def add(slot, phrase, value):
        if not phrase or phrase.lower() in used:
            return False
        words = set(phrase.lower().split()) - {"very", "extremely", "ultra"}
        for existing in by_slot.get(slot, []):
            clean = re.sub(r"^\((.+):[\d.]+\)$", r"\1", existing)
            if (
                len(
                    words
                    & (set(clean.lower().split()) - {"very", "extremely", "ultra"})
                )
                >= 3
            ):
                return False
        used.add(phrase.lower())
        w = _weight(value)
        by_slot.setdefault(slot, []).append(f"({phrase}:{w})" if w > 1.05 else phrase)
        return True

    # 1) Category families: rotate pool, tier decides slots + synonyms.
    for fi, fam in enumerate(families):
        spec = SYNONYM_FAMILIES[fam]
        value = float(sliders.get(spec["driver_slider"], 18))
        tier = _tier(value)
        if tier == 0:
            continue
        slots = list(spec["slots"].items())
        take = slots if tier >= 2 else slots[:3]
        per_slot = 2 if tier >= 3 else 1
        for si, (slot, pool) in enumerate(take):
            # Higher tier starts deeper in the pool (stronger wording).
            start = (variant + fi * 3 + si + (tier - 1) * 4) % len(pool)
            added = 0
            for k in range(len(pool)):
                if added >= per_slot:
                    break
                if add(slot, pool[(start + k) % len(pool)], value):
                    added += 1

    # 1b) Metaphors/Umschreibungen: hourglass, fridge, truck etc.
    # Auto-selected from the active families (thick/bbw -> fridge/truck,
    # curvy/hourglass -> hourglass) unless metaphors=() disables them
    # or an explicit tuple names the pools. Never for slim selections
    # unless the slim metaphor pool itself is selected.
    if metaphors is None:
        active_metaphors = [
            name
            for name, spec in METAPHOR_POOLS.items()
            if any(f in families for f in spec["families"])
        ]
    else:
        active_metaphors = [
            str(m).strip().lower()
            for m in metaphors
            if str(m).strip().lower() in METAPHOR_POOLS
        ]
    # Strong butt/belly sliders also pull in truck/fridge allusions.
    if metaphors is None and (
        float(sliders.get("butt_size", 0)) >= 24 or float(sliders.get("belly", 0)) >= 24
    ):
        for name in ("truck", "fridge", "overweight_general"):
            if (
                name not in active_metaphors
                and "slim" not in families
                and "petite" not in families
            ):
                active_metaphors.append(name)
    for mi, name in enumerate(active_metaphors):
        for slot, pool in METAPHOR_POOLS[name]["slots"].items():
            add(slot, pool[(variant + mi * 2) % len(pool)], 20)

    # 2) Archetype synonyms (bimbo, goth, maid, ...), rotated.
    for arch in archetypes or ():
        key = str(arch).strip().lower().replace(" ", "_").replace("-", "_")
        pool = ARCHETYPE_SYNONYMS.get(key)
        if pool:
            for k in range(min(3, len(pool))):
                add("styling", pool[(variant + k * 2) % len(pool)], 18)

    # 3) Concrete slider synonyms; strong sliders get two wordings.
    for slider, value in sliders.items():
        value = float(value)
        for slot, phrase in slider_phrases(
            slider, value, variant, count=2 if value >= 24 else 1
        ):
            add(slot, phrase, value)

    # 4) Free descriptors, diluters stripped.
    removed_diluters, extra = [], []
    for d in descriptors or ():
        cleaned, removed = strip_diluters(str(d))
        removed_diluters += removed
        if cleaned and cleaned.lower() not in used:
            used.add(cleaned.lower())
            extra.append(cleaned)

    subject = preset["token"]
    tag_tokens = [f for f in families if f != preset["family"]]
    if tag_tokens:
        subject += ", " + ", ".join(tag_tokens)
    ordered = list(
        itertools.chain.from_iterable(by_slot.get(s, []) for s in SLOT_ORDER)
    )
    return {
        "seed": seed,
        "variant": variant,
        "age_preset": age_preset,
        "age_years": max(MIN_AGE_YEARS, preset["age_years"]),
        "subject_token": subject,
        "families": families,
        "suppressed_families": suppressed,
        "metaphors": active_metaphors,
        "reinforcement_by_slot": by_slot,
        "removed_diluters": sorted(set(removed_diluters)),
        "positive": ", ".join([subject, *ordered, *extra]),
        "synonym_count": synonym_count(),
        "rules": [
            "category once at the start, reinforced later with synonyms",
            "huge rotation pools: variant changes wording, not meaning",
            "synonym tier/weight/repetitions derived from the sliders",
            "thick later becomes big butt / enormous breasts from sliders",
            "no generalizations or limits like adult that dilute features",
            "youth synonyms never in MILF prompts, MILF never in teen",
            "thick vs slim: stronger slider wins, weaker suppressed",
            "metaphors reinforce: hourglass, fridge, truck for overweight/ass",
        ],
    }


ACTIONS = [
    {
        "id": "prompt.synonyms_expanded",
        "ui": True,
        "cli": True,
        "mcp": True,
        "api": True,
        "safety": "read",
    },
    {
        "id": "prompt.synonym_count",
        "ui": True,
        "cli": True,
        "mcp": True,
        "api": True,
        "safety": "read",
    },
    {
        "id": "prompt.strip_diluters",
        "ui": True,
        "cli": True,
        "mcp": True,
        "api": True,
        "safety": "read",
    },
]


def self_test() -> dict:
    checks = []

    def check(name, cond):
        checks.append({"name": name, "ok": bool(cond)})

    counts = synonym_count()
    check("huge total vocabulary >2000", counts["total"] > 2000)
    check("many families >=14", counts["families"] >= 14)
    check("many archetypes >=30", counts["archetypes"] >= 30)
    check("many sliders >=50", counts["sliders"] >= 50)
    check("slider phrases >1000", counts["slider_phrases"] > 1000)
    check("family phrases >300", counts["family_phrases"] > 300)

    r = build_reinforced_prompt(
        "teen_18",
        tags=["thick"],
        archetypes=["bimbo"],
        sliders={
            "youth_imprint": 26,
            "thick_weighting": 24,
            "breast_size": 28,
            "butt_size": 27,
            "hips": 24,
            "mons_pubis_size": 24,
            "cameltoe": 22,
        },
        descriptors=["very soft adult face", "beautiful body"],
    )
    p = r["positive"]
    check("teen token once at start", p.startswith("18-year-old teen, thick"))
    check("young/youthful synonym", "young" in p or "youthful" in p)
    check("enormous breasts synonym", "enormous breasts" in p or "gigantic" in p)
    check("big butt family synonym", "butt" in p)
    check("bimbo archetype synonym", "bimbo" in p)
    check("synonyms in many slots", len(r["reinforcement_by_slot"]) >= 6)
    check("no adult diluter", "adult" not in p.lower())
    check("seed 42", r["seed"] == 42)

    # Variant rotation changes wording for identical sliders.
    v1 = build_reinforced_prompt(
        "teen_18",
        tags=["thick"],
        variant=5,
        sliders={
            "youth_imprint": 26,
            "thick_weighting": 24,
            "breast_size": 28,
            "butt_size": 27,
        },
    )
    check(
        "variant rotates wording",
        v1["positive"]
        != build_reinforced_prompt(
            "teen_18",
            tags=["thick"],
            variant=0,
            sliders={
                "youth_imprint": 26,
                "thick_weighting": 24,
                "breast_size": 28,
                "butt_size": 27,
            },
        )["positive"],
    )

    m = build_reinforced_prompt(
        "milf_35",
        tags=["thick"],
        sliders={
            "milf_imprint": 24,
            "thick_weighting": 22,
            "breast_size": 24,
            "butt_size": 24,
        },
    )
    check("milf token", m["positive"].startswith("35-year-old MILF"))
    check("no youthful in milf", "youthful" not in m["positive"])
    check(
        "womanly synonym in milf",
        "womanly" in m["positive"] or "mature" in m["positive"],
    )

    c = build_reinforced_prompt(
        "woman_30",
        tags=["thick", "slim"],
        sliders={"thick_weighting": 26, "slim_weighting": 10},
    )
    check(
        "thick wins conflict", "thick" in c["families"] and "slim" not in c["families"]
    )
    check(
        "slim suppressed", any(s["family"] == "slim" for s in c["suppressed_families"])
    )

    check(
        "butt tier escalates",
        "big" in slider_phrase("butt_size", 14)[1]
        or "large" in slider_phrase("butt_size", 14)[1],
    )
    check(
        "breast gigantic tier",
        "gigantic" in slider_phrase("breast_size", 30)[1]
        or "mega" in slider_phrase("breast_size", 30)[1]
        or "supersized" in slider_phrase("breast_size", 30)[1],
    )
    check("small slider no phrase", slider_phrase("butt_size", 5) is None)
    check("narrow waist low slider", "waist" in slider_phrase("waist", 3)[1])
    check(
        "color scale black to almost white",
        COLOR_SCALE[0] == "black" and COLOR_SCALE[-1] == "almost white",
    )
    check("strip adult", strip_diluters("firm adult butt")[0] == "firm butt")
    check("metaphor phrases >80", counts["metaphor_phrases"] > 80)
    bbw = build_reinforced_prompt(
        "woman_30",
        tags=["bbw"],
        sliders={"bbw_weighting": 26, "butt_size": 28, "belly": 26},
    )
    check("fridge metaphor for bbw", "fridge" in bbw["positive"])
    check("truck metaphor for bbw ass", "truck" in bbw["positive"])
    hg = build_reinforced_prompt(
        "woman_30", tags=["hourglass"], sliders={"thick_weighting": 22}
    )
    check("hourglass metaphor", "hourglass" in hg["positive"])
    slim_p = build_reinforced_prompt(
        "woman_30", tags=["slim"], sliders={"slim_weighting": 24}
    )
    check(
        "no fridge/truck for slim",
        "fridge" not in slim_p["positive"] and "truck" not in slim_p["positive"],
    )
    check(
        "metaphors can be disabled",
        "fridge"
        not in build_reinforced_prompt(
            "woman_30", tags=["bbw"], metaphors=(), sliders={"bbw_weighting": 26}
        )["positive"],
    )
    check(
        "actions parity",
        all(a["ui"] and a["cli"] and a["mcp"] and a["api"] for a in ACTIONS),
    )
    return {
        "ok": all(c["ok"] for c in checks),
        "checks": checks,
        "passed": sum(c["ok"] for c in checks),
        "total": len(checks),
        "synonym_count": counts,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument(
        "command",
        nargs="?",
        default="self-test",
        choices=("self-test", "plan", "count"),
    )
    ap.add_argument("--age", default="teen_18", choices=tuple(CATEGORY_TOKENS))
    ap.add_argument("--tags", default="thick")
    ap.add_argument("--archetypes", default="")
    ap.add_argument("--metaphors", default="")
    ap.add_argument("--variant", type=int, default=0)
    ap.add_argument(
        "--sliders",
        default="youth_imprint=26,thick_weighting=24,"
        "breast_size=28,butt_size=27,hips=24",
    )
    args = ap.parse_args()
    if args.command == "count":
        print(json.dumps(synonym_count(), indent=2))
        return 0
    if args.command == "self-test":
        result = self_test()
        print(json.dumps(result, indent=2, ensure_ascii=False))
        return 0 if result["ok"] else 1
    sliders = {}
    for pair in args.sliders.split(","):
        if "=" in pair:
            k, v = pair.split("=", 1)
            sliders[k.strip()] = float(v)
    print(
        json.dumps(
            build_reinforced_prompt(
                args.age,
                tags=[t for t in args.tags.split(",") if t],
                archetypes=[a for a in args.archetypes.split(",") if a],
                metaphors=[m for m in args.metaphors.split(",") if m] or None,
                sliders=sliders,
                variant=args.variant,
            ),
            indent=2,
            ensure_ascii=False,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
