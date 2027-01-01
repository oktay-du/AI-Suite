"""Objects catalog: everything that is not location/person/artstyle/camera/pose/practice.

English source language. Static planning/registry module only:
no GPU work, no downloads, no deletion, no program start, no web fetch.
Runtime image analysis, cutout, composite and generation stay confirmed
Suite actions behind the GPU lock.

Scope requested by user: examples of objects/things that can be added by
image import, name search or tag search and must then appear in the image
as exactly as possible, in the interaction the context says. This catalog
is deliberately separate from the independent modules location/scene,
person/character, artstyle/quality/camera orientation, pose and practice.
A person, pose, location or artstyle visible in an object source image
never leaks into those modules, and object details never leak into
character sliders/tags.

Categories: vehicles, furniture, clothing, accessories, toys, food,
animals, household objects, tools, electronics, sports, musical
instruments, plants, documents/books, weapons/props (fictional/stage),
jewellery, bags/luggage, kitchenware, bathroom objects, medical/office
props, party/decoration, weather/nature props, and generic props.
Each object gets an exact description (type, brand/model, color,
material, shape, size, markings/logo/text, pattern, hardware, condition,
must-not-change) plus category fields, and a context interaction such as
display, beside, held, worn, sitting_in, leaning_on, sitting_on, riding,
eating, drinking, playing, oral, vaginal, anal, rubbing, background.
Insertion tiers: 1) direct original-pixel composite (SAM3/Grounding
cutout, alpha matting, perspective/pose warp, scale anchor, light/color/
grain harmonization, contact shadow, occlusion, seam inpaint only),
2) reference-guided inpaint in the target mask, 3) exact prompt
description fallback. Verify against the original and retry on drift.
Seed 42 is the default, Obsidian QwenArchiv is mandatory, object presets
are versioned and never deleted.
"""

from __future__ import annotations

import argparse
import json
from dataclasses import asdict, dataclass, field

SEED_DEFAULT = 42
OBSIDIAN_MANDATORY = True
PAID_CIVITAI_EXCLUDED = (118111, 897413, 2257360, 720280, 3081585)

# Modules this catalog is NOT: isolation is enforced both ways.
NOT_THIS_MODULE = (
    "location_scene",
    "person_character",
    "artstyle_quality",
    "camera_orientation",
    "pose",
    "practice",
)

EXACT_DESCRIPTION_FIELDS = (
    "type",
    "brand_model",
    "color",
    "material",
    "shape",
    "size",
    "markings_logo_text",
    "pattern",
    "hardware",
    "condition",
    "must_not_change",
)

INTERACTIONS = (
    "display",
    "beside",
    "held",
    "worn",
    "sitting_in",
    "sitting_on",
    "leaning_on",
    "riding",
    "eating",
    "drinking",
    "playing",
    "oral",
    "vaginal",
    "anal",
    "rubbing",
    "background",
    "carried",
    "opened",
    "closed",
    "lit",
    "pouring",
    "spilled",
)

INSERTION_TIERS = (
    "direct_original_pixel_composite",
    "reference_guided_inpaint",
    "exact_prompt_description",
)

VERIFY_FIELDS = (
    "color",
    "shape",
    "logo_text",
    "hardware",
    "scale",
    "placement",
    "contact_point",
    "light",
    "pattern",
    "condition",
)


@dataclass(frozen=True)
class ObjectCategory:
    key: str
    label_de: str
    label_en: str
    examples: tuple[str, ...]
    extra_fields: tuple[str, ...]
    typical_interactions: tuple[str, ...]
    scale_anchor: str
    notes: str = ""


CATEGORIES: tuple[ObjectCategory, ...] = (
    ObjectCategory(
        "vehicles",
        "Fahrzeuge",
        "Vehicles",
        (
            "Porsche sports car",
            "classic muscle car",
            "motorcycle",
            "scooter / Vespa",
            "bicycle",
            "pickup truck",
            "convertible",
            "limousine",
            "camper van",
            "boat / yacht",
            "jet ski",
            "horse carriage",
            "skateboard",
            "roller skates",
        ),
        (
            "body_style",
            "paint_finish",
            "wheels_rims",
            "lights",
            "badges",
            "interior_visible",
            "license_plate_blank",
        ),
        ("beside", "leaning_on", "sitting_in", "riding", "background"),
        "wheel diameter / door height",
        "Exact model, paint, rims and badges must survive; plate blank.",
    ),
    ObjectCategory(
        "furniture",
        "Möbel",
        "Furniture",
        (
            "leather sofa",
            "armchair",
            "bed with headboard",
            "dining table",
            "office chair",
            "bar stool",
            "wardrobe",
            "bookshelf",
            "coffee table",
            "bathtub",
            "shower cabin",
            "desk",
            "vanity table with mirror",
            "hammock",
            "bean bag",
        ),
        ("upholstery", "wood_finish", "legs", "cushions", "wear_marks"),
        ("sitting_on", "leaning_on", "beside", "background", "display"),
        "seat height / table height",
    ),
    ObjectCategory(
        "clothing",
        "Kleidung",
        "Clothing",
        (
            "dress",
            "evening gown",
            "bikini",
            "lingerie set",
            "corset",
            "leather jacket",
            "hoodie",
            "jeans",
            "mini skirt",
            "stockings",
            "pantyhose",
            "high heels",
            "sneakers",
            "boots",
            "uniform",
            "maid outfit",
            "nurse outfit",
            "cheerleader outfit",
            "wedding dress",
            "fur coat",
            "latex outfit",
            "sports outfit",
            "swimsuit",
            "robe",
            "t-shirt with print",
        ),
        (
            "neckline",
            "straps_sleeves",
            "waist_fit",
            "hem_length",
            "fabric_drape",
            "seams_zipper",
            "print_placement",
        ),
        ("worn", "held", "display", "beside"),
        "shoulder width / hem at body point",
        "Garment follows target pose; composite only same pose, else "
        "virtual try-on reference inpaint.",
    ),
    ObjectCategory(
        "accessories",
        "Accessoires",
        "Accessories",
        (
            "collar / choker",
            "necklace",
            "earrings",
            "bracelet",
            "anklet",
            "ring",
            "watch",
            "sunglasses",
            "glasses",
            "hat",
            "cap",
            "scarf",
            "gloves",
            "belt",
            "handbag",
            "backpack",
            "hair bow",
            "hair clip",
            "piercing jewellery",
            "tie",
            "umbrella",
            "fan",
        ),
        (
            "strap_width",
            "buckle_clasp",
            "holes_stitching",
            "pendant",
            "fit_on_body",
            "gemstones",
        ),
        ("worn", "held", "carried", "display"),
        "neck circumference / wrist width",
        "Collar follows neck curvature in 3D, ring front center, hair "
        "falls over strap, neck anatomy unchanged.",
    ),
    ObjectCategory(
        "toys",
        "Toys",
        "Toys",
        (
            "dildo",
            "vibrator",
            "wand massager",
            "butt plug",
            "speculum",
            "pump",
            "handcuffs",
            "rope / shibari rope",
            "blindfold",
            "gag",
            "flogger / whip",
            "paddle",
            "leash",
            "strap-on harness",
            "love egg",
            "fleshlight-style sleeve",
        ),
        (
            "silicone_finish",
            "veining_texture",
            "base_flare",
            "control_buttons",
            "cable_or_wireless",
            "size_vs_hand",
        ),
        ("held", "oral", "vaginal", "anal", "rubbing", "display", "worn"),
        "hand width / finger length",
        "Context decides use; exact color, shape and size vs hand.",
    ),
    ObjectCategory(
        "food",
        "Essen und Getränke",
        "Food and drink",
        (
            "banana",
            "cucumber",
            "carrot",
            "zucchini",
            "eggplant",
            "corn cob",
            "sausage",
            "pickle",
            "melon",
            "strawberries",
            "cherries",
            "whipped cream",
            "chocolate",
            "ice cream cone",
            "lollipop",
            "wine glass",
            "champagne bottle",
            "beer mug",
            "cocktail",
            "coffee cup",
            "cake",
            "pizza slice",
            "sushi",
        ),
        (
            "ripeness",
            "spots_texture",
            "curvature_length",
            "liquid_level",
            "glass_shape",
            "steam_condensation",
        ),
        (
            "held",
            "eating",
            "drinking",
            "oral",
            "vaginal",
            "anal",
            "rubbing",
            "display",
            "pouring",
            "spilled",
        ),
        "hand width / mouth size",
        "Banana etc.: ripeness, spots, curvature, length; context "
        "decides held, oral or vaginal use.",
    ),
    ObjectCategory(
        "animals",
        "Tiere",
        "Animals",
        (
            "cat",
            "dog",
            "horse",
            "rabbit",
            "parrot",
            "snake (prop/pet)",
            "goldfish bowl",
            "butterfly",
            "teddy bear (plush)",
            "plush bunny",
            "stuffed animal",
        ),
        (
            "species_breed",
            "fur_pattern",
            "eye_color",
            "collar_tag",
            "size_vs_person",
            "expression",
        ),
        ("held", "beside", "sitting_on", "riding", "background", "display"),
        "person knee height / hand size",
        "Pet/companion only, beside or held; exact fur pattern and "
        "collar preserved. No sexual interaction with animals, ever.",
    ),
    ObjectCategory(
        "household",
        "Haushaltsgegenstände",
        "Household objects",
        (
            "hairbrush",
            "electric toothbrush",
            "deodorant bottle",
            "shampoo bottle",
            "perfume bottle",
            "shower head",
            "pillow",
            "blanket",
            "towel",
            "mirror",
            "candle",
            "lamp",
            "vase with flowers",
            "picture frame",
            "alarm clock",
            "broom",
            "mop",
            "laundry basket",
            "iron",
            "hair dryer",
            "makeup brush set",
            "lipstick tube",
            "nail polish bottle",
        ),
        ("label_text", "cap_pump", "liquid_color", "wear_marks"),
        ("held", "oral", "vaginal", "rubbing", "display", "beside", "lit"),
        "hand width",
    ),
    ObjectCategory(
        "tools",
        "Werkzeuge",
        "Tools",
        (
            "wrench",
            "screwdriver",
            "hammer",
            "drill",
            "toolbox",
            "tape measure",
            "paint brush",
            "paint roller",
            "ladder",
            "garden hose",
            "watering can",
            "shovel",
        ),
        ("grip_color", "metal_finish", "brand_marking", "wear"),
        ("held", "beside", "background", "display"),
        "hand width",
    ),
    ObjectCategory(
        "electronics",
        "Elektronik",
        "Electronics",
        (
            "smartphone",
            "laptop",
            "tablet",
            "game controller",
            "headphones",
            "VR headset",
            "camera (as prop)",
            "microphone",
            "electric guitar amp",
            "TV remote",
            "smartwatch",
            "ring light (as prop)",
            "drone",
        ),
        ("screen_content", "case_color", "buttons_ports", "logo"),
        ("held", "worn", "beside", "display", "background"),
        "hand width",
        "Camera as visible prop only; camera orientation/artstyle "
        "belongs to the artstyle module.",
    ),
    ObjectCategory(
        "sports",
        "Sportgeräte",
        "Sports equipment",
        (
            "dumbbells",
            "kettlebell",
            "yoga mat",
            "exercise ball",
            "tennis racket",
            "golf club",
            "boxing gloves",
            "skis",
            "surfboard",
            "basketball",
            "soccer ball",
            "hula hoop",
            "jump rope",
            "treadmill",
        ),
        ("weight_marking", "grip_tape", "brand_marking", "scuffs"),
        ("held", "sitting_on", "beside", "background", "display"),
        "hand width / knee height",
    ),
    ObjectCategory(
        "instruments",
        "Musikinstrumente",
        "Musical instruments",
        (
            "electric guitar",
            "acoustic guitar",
            "violin",
            "piano",
            "grand piano",
            "saxophone",
            "trumpet",
            "drum kit",
            "microphone stand",
            "DJ turntables",
            "accordion",
        ),
        ("wood_finish", "strings_keys", "brand_marking", "strap"),
        ("held", "playing", "beside", "background", "display"),
        "torso width",
    ),
    ObjectCategory(
        "plants_nature",
        "Pflanzen und Natur",
        "Plants and nature",
        (
            "rose bouquet",
            "sunflowers",
            "potted plant",
            "bonsai",
            "christmas tree",
            "palm leaf",
            "seashell",
            "feather",
            "snowball",
            "ice cubes",
            "soap bubbles",
            "rose petals",
        ),
        ("petal_color", "leaf_shape", "pot_style", "freshness"),
        ("held", "beside", "background", "display", "spilled"),
        "hand width",
    ),
    ObjectCategory(
        "documents_books",
        "Dokumente und Bücher",
        "Documents and books",
        (
            "open book",
            "magazine",
            "newspaper",
            "letter / envelope",
            "diary with lock",
            "comic book",
            "manga volume",
            "poster",
            "photo print",
            "money bills (prop)",
            "credit card (prop)",
            "passport (prop, blank data)",
        ),
        ("cover_art", "title_text", "page_state", "fold_marks"),
        ("held", "display", "beside", "opened", "closed"),
        "hand width",
        "Text/logo exact or blank; no real personal data on props.",
    ),
    ObjectCategory(
        "jewellery_bags",
        "Schmuck und Taschen",
        "Jewellery and bags",
        (
            "diamond necklace",
            "gold chain",
            "pearl earrings",
            "designer handbag",
            "suitcase",
            "gym bag",
            "shopping bags",
            "gift box with ribbon",
            "jewellery box",
        ),
        ("metal_finish", "gemstone_cut", "logo_hardware", "strap"),
        ("worn", "carried", "held", "display", "opened"),
        "neck / hand width",
    ),
    ObjectCategory(
        "kitchen_bath",
        "Küche und Bad",
        "Kitchen and bathroom",
        (
            "frying pan",
            "chef knife (prop)",
            "cutting board",
            "wine opener",
            "cocktail shaker",
            "bathtub tray",
            "rubber duck",
            "loofah sponge",
            "bubble bath foam",
            "toothpaste tube",
            "razor",
            "scale",
        ),
        ("label_text", "finish", "liquid_foam_state"),
        ("held", "display", "beside", "pouring", "spilled"),
        "hand width",
    ),
    ObjectCategory(
        "office_medical_props",
        "Büro- und Medizin-Requisiten",
        "Office and medical props",
        (
            "stethoscope",
            "syringe (prop, capped)",
            "clipboard",
            "office phone",
            "desk lamp",
            "whiteboard marker",
            "name badge (blank)",
            "glasses on chain",
            "thermometer",
        ),
        ("label_text", "finish", "cable_tube"),
        ("held", "worn", "beside", "display"),
        "hand width",
    ),
    ObjectCategory(
        "party_decoration",
        "Party und Deko",
        "Party and decoration",
        (
            "balloons",
            "confetti",
            "birthday cake with candles",
            "party hat",
            "garland",
            "disco ball",
            "neon sign (prop text)",
            "fairy lights",
            "fireworks sparkler",
            "champagne tower",
        ),
        ("text_on_sign", "light_color", "count_density"),
        ("held", "background", "display", "lit", "spilled"),
        "hand width / head size",
    ),
    ObjectCategory(
        "stage_props",
        "Bühnen-Requisiten",
        "Stage and costume props",
        (
            "toy sword",
            "prop gun (clearly fake)",
            "magic wand",
            "witch hat",
            "cat ears headband",
            "bunny ears",
            "tail plug costume tail",
            "angel wings",
            "devil horns",
            "crown",
            "tiara",
            "mask",
            "cape",
            "lightsaber-style prop",
        ),
        ("material_finish", "attachment", "glow_color"),
        ("worn", "held", "display"),
        "head size / hand width",
        "Fictional/stage props only, clearly fake where weapon-like.",
    ),
    ObjectCategory(
        "generic_props",
        "Sonstige Gegenstände",
        "Generic props",
        (
            "cardboard box",
            "wooden crate",
            "metal chain",
            "padlock",
            "key",
            "rope coil",
            "duct tape roll",
            "plastic bottle",
            "glass bottle",
            "jar",
            "bucket",
            "basket",
            "tray",
            "stool",
            "step ladder",
            "rug",
            "curtain fabric",
        ),
        ("label_text", "wear_marks", "fill_state"),
        ("held", "beside", "background", "display", "opened", "closed"),
        "hand width / knee height",
    ),
)

CATEGORY_BY_KEY = {c.key: c for c in CATEGORIES}

# Context words -> interaction, so "banana" alone is display/held and
# only the stated context makes it oral/vaginal/etc.
CONTEXT_INTERACTION_WORDS = {
    "oral": ("oral", "mouth", "sucking", "licking", "blowjob"),
    "vaginal": ("vaginal", "inside her", "inserted", "penetration"),
    "anal": ("anal", "in her ass", "butt plug in"),
    "rubbing": ("rubbing", "against her", "grinding on"),
    "worn": ("wearing", "worn", "around her neck", "on her body"),
    "held": ("holding", "in her hand", "gripping"),
    "sitting_on": ("sitting on", "seated on"),
    "sitting_in": ("sitting in", "inside the car", "in the driver seat"),
    "leaning_on": ("leaning on", "leaning against"),
    "riding": ("riding", "on the motorcycle", "on horseback"),
    "eating": ("eating", "biting"),
    "drinking": ("drinking", "sipping"),
    "playing": ("playing", "strumming"),
    "carried": ("carrying", "over her shoulder"),
    "background": ("in the background", "parked behind"),
    "lit": ("lit candle", "burning", "glowing"),
    "pouring": ("pouring", "being poured"),
    "spilled": ("spilled", "scattered", "petals on"),
}


@dataclass
class ObjectPreset:
    name: str
    category: str
    description: dict = field(default_factory=dict)
    interaction: str = "display"
    source_images: tuple[str, ...] = ()
    kind: str = "real"  # real | animated, not adult/non-adult
    seed: int = SEED_DEFAULT
    version: int = 1

    def missing_fields(self) -> list[str]:
        cat = CATEGORY_BY_KEY.get(self.category)
        required = list(EXACT_DESCRIPTION_FIELDS)
        if cat:
            required += list(cat.extra_fields)
        return [f for f in required if not self.description.get(f)]


def detect_interaction(context_text: str, category_key: str) -> str:
    """Context decides use; default is the category's first interaction."""
    text = (context_text or "").lower()
    for interaction, words in CONTEXT_INTERACTION_WORDS.items():
        if any(w in text for w in words):
            return interaction
    cat = CATEGORY_BY_KEY.get(category_key)
    return cat.typical_interactions[0] if cat else "display"


def plan_object(
    preset: ObjectPreset,
    context_text: str = "",
    has_source_image: bool = True,
    pose_matches: bool = False,
) -> dict:
    cat = CATEGORY_BY_KEY.get(preset.category)
    interaction = (
        detect_interaction(context_text, preset.category)
        if context_text
        else preset.interaction
    )
    if preset.category == "animals" and interaction in (
        "oral",
        "vaginal",
        "anal",
        "rubbing",
    ):
        interaction = "beside"  # hard rule, never sexual with animals
    if not has_source_image:
        tier = "exact_prompt_description"
    elif preset.category == "clothing" and not pose_matches:
        tier = "reference_guided_inpaint"  # virtual try-on
    else:
        tier = "direct_original_pixel_composite"
    return {
        "name": preset.name,
        "category": preset.category,
        "label_de": cat.label_de if cat else preset.category,
        "interaction": interaction,
        "insertion_tier": tier,
        "fallback_tiers": [t for t in INSERTION_TIERS if t != tier],
        "missing_description_fields": preset.missing_fields(),
        "scale_anchor": cat.scale_anchor if cat else "hand width",
        "verify_against_original": list(VERIFY_FIELDS),
        "isolation": {
            "not_this_module": list(NOT_THIS_MODULE),
            "person_in_source_image_ignored": True,
            "pose_location_artstyle_ignored": True,
            "no_leak_into_character_sliders_or_tags": True,
        },
        "seed": preset.seed,
        "obsidian_mandatory": OBSIDIAN_MANDATORY,
        "preset_storage": f"object-presets/{preset.kind}/{preset.category}/",
        "never_delete_old_versions": True,
        "execution": "confirmed Suite action behind GPU lock only",
    }


def search_examples(query: str) -> list[dict]:
    """Tag/name search over the catalog examples (local, static)."""
    q = (query or "").lower().strip()
    hits = []
    for cat in CATEGORIES:
        for example in cat.examples:
            if q and (
                q in example.lower()
                or q in cat.key
                or q in cat.label_de.lower()
                or q in cat.label_en.lower()
            ):
                hits.append(
                    {"category": cat.key, "example": example, "label_de": cat.label_de}
                )
    return hits


ACTIONS = tuple(
    {
        "id": f"objects.{name}",
        "ui": True,
        "cli": True,
        "mcp": True,
        "api": True,
        "safety": safety,
    }
    for name, safety in (
        ("catalog", "read"),
        ("search", "read"),
        ("plan", "read"),
        ("import_image", "confirm"),
        ("name_search", "confirm"),
        ("tag_search", "confirm"),
        ("prefill_from_prompt", "read"),
        ("save_preset", "confirm"),
        ("insert_composite", "confirm+gpu_lock"),
        ("verify_against_original", "confirm+gpu_lock"),
    )
)


def self_test() -> dict:
    checks = []

    def check(name: str, ok: bool) -> None:
        checks.append({"name": name, "ok": bool(ok)})

    keys = [c.key for c in CATEGORIES]
    check(
        "categories_cover_requested",
        {"vehicles", "furniture", "clothing", "accessories", "toys", "food", "animals"}
        <= set(keys),
    )
    check("many_categories", len(CATEGORIES) >= 18)
    check("many_examples", sum(len(c.examples) for c in CATEGORIES) >= 180)
    check("not_other_modules", not (set(keys) & set(NOT_THIS_MODULE)))
    check(
        "porsche_example",
        any("Porsche" in e for e in CATEGORY_BY_KEY["vehicles"].examples),
    )
    check(
        "banana_context_oral",
        detect_interaction("banana oral in her mouth", "food") == "oral",
    )
    check(
        "banana_context_vaginal",
        detect_interaction("banana vaginal inserted", "food") == "vaginal",
    )
    check(
        "banana_default_held_or_display",
        detect_interaction("", "food") in ("held", "display"),
    )
    check(
        "collar_worn",
        detect_interaction("collar around her neck", "accessories") == "worn",
    )
    check(
        "dress_new_pose_inpaint",
        plan_object(ObjectPreset("dress", "clothing"), pose_matches=False)[
            "insertion_tier"
        ]
        == "reference_guided_inpaint",
    )
    check(
        "dress_same_pose_composite",
        plan_object(ObjectPreset("dress", "clothing"), pose_matches=True)[
            "insertion_tier"
        ]
        == "direct_original_pixel_composite",
    )
    check(
        "no_image_prompt_fallback",
        plan_object(ObjectPreset("Porsche", "vehicles"), has_source_image=False)[
            "insertion_tier"
        ]
        == "exact_prompt_description",
    )
    check(
        "animal_never_sexual",
        plan_object(ObjectPreset("cat", "animals"), context_text="cat oral")[
            "interaction"
        ]
        == "beside",
    )
    check(
        "missing_fields_reported",
        "color" in ObjectPreset("x", "vehicles").missing_fields(),
    )
    check(
        "search_finds_banana",
        any(h["example"] == "banana" for h in search_examples("banana")),
    )
    check("search_german_category", bool(search_examples("fahrzeuge")))
    check("seed_42_and_obsidian", SEED_DEFAULT == 42 and OBSIDIAN_MANDATORY)
    check(
        "actions_parity",
        all(a["ui"] and a["cli"] and a["mcp"] and a["api"] for a in ACTIONS)
        and len(ACTIONS) == 10,
    )
    passed = sum(1 for c in checks if c["ok"])
    return {
        "passed": passed,
        "total": len(checks),
        "checks": checks,
        "categories": len(CATEGORIES),
        "examples": sum(len(c.examples) for c in CATEGORIES),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="cmd")
    sub.add_parser("self-test")
    sub.add_parser("catalog")
    p_search = sub.add_parser("search")
    p_search.add_argument("query")
    p_plan = sub.add_parser("plan")
    p_plan.add_argument("category")
    p_plan.add_argument("name")
    p_plan.add_argument("--context", default="")
    args = parser.parse_args()
    if args.cmd == "catalog":
        print(json.dumps([asdict(c) for c in CATEGORIES], indent=2, ensure_ascii=False))
    elif args.cmd == "search":
        print(json.dumps(search_examples(args.query), indent=2, ensure_ascii=False))
    elif args.cmd == "plan":
        print(
            json.dumps(
                plan_object(
                    ObjectPreset(args.name, args.category), context_text=args.context
                ),
                indent=2,
                ensure_ascii=False,
            )
        )
    else:
        result = self_test()
        print(json.dumps(result, indent=2, ensure_ascii=False))
        return 0 if result["passed"] == result["total"] else 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
