"""Objects / Toys / Accessories / Clothing prefill module.

English source language. Static planning/registry module only: no GPU work,
no downloads, no deletion, no program start, no web fetch. Runtime image
analysis, segmentation, inpainting, compositing and generation stay confirmed
Suite actions behind the GPU lock.

Requested flow (user, 2026-12-22):
1. Add one or more images of an object, toy, accessory or garment
   (examples: a Porsche car, a banana, a collar, a dress), type a name,
   click tags, search tags, or fill only a prompt and click "Prefill tags".
2. The AI describes the object exactly -- type, brand/model, colour,
   material, shape, size, markings/logo/text, condition, distinctive
   features -- so the generated image contains that same object, not a
   generic one. Context decides how it appears: a Porsche as the car in
   the scene, a banana held / oral / vaginal as the context says, a collar
   worn around the neck, a dress worn on the body, exactly as in the
   source image when possible.
3. Best case is direct insertion of the original pixels: cut out with
   SAM3/Grounding, warp to pose/perspective, harmonise light/shadow/
   colour/grain, inpaint only the seam and occlusion edges. If direct
   insertion cannot work (viewpoint, pose, drape), fall back to
   reference-guided inpainting, then to exact prompt description.
4. Same idea for the character: use original character images directly.
   That is harder (pose, lighting, body conforming), so the plan tiers
   are: person cutout composite -> reference-guided inpaint of the person
   region -> multi-reference / IP-Adapter style conditioning -> trained
   character LoRA (LU/Unsloth) for repeatable identity.
5. This module is independent from Character, Pose, Location, Practice
   and Artstyle prefill. A person visible in an object image contributes
   nothing to character sliders/tags; the object contributes nothing to
   identity, pose or location except its own placement/interaction.
"""

from __future__ import annotations

import argparse
import json
import re
from dataclasses import asdict, dataclass, field

SEED_DEFAULT = 42
OBSIDIAN_REQUIRED = True
PAID_CIVITAI_IDS_EXCLUDED = (118111, 897413, 2257360, 720280, 3081585)
VISION_MODELS = {
    "first": "qwen35-2b-vision-heretic (iGPU, fast object scan)",
    "hard": "qwen4-vision (CUDA, hard detail/logo/text grounding)",
    "segment": "SAM3 / GroundingDINO in ComfyUI (cutout masks)",
}
SEARCH_ORDER = (
    "obsidian_qwenarchiv_vault",
    "installed_object_presets",
    "mnemopi_memories",
    "internet_manufacturer_source_first",  # civitai.red for safetensors
    "example_images",
)
OBJECT_PRESET_DIR = "character-presets/objects"
NEW_DETAILS_FILE = "character-presets/learned-new-details.json"

# ---------------------------------------------------------------------------
# Categories and how each kind of object is inserted.
# ---------------------------------------------------------------------------
CATEGORIES = {
    "vehicle": {
        "label_de": "Fahrzeug",
        "examples": ("Porsche 911", "motorcycle", "bicycle", "truck"),
        "insertion": "scene-scale composite: ground contact, perspective, "
        "reflection, shadow; inpaint background around cutout",
        "scale_anchor": "wheel diameter / door height vs person height",
    },
    "toy": {
        "label_de": "Toy",
        "examples": ("dildo", "vibrator", "butt plug", "speculum", "pump"),
        "insertion": "hand/body interaction composite or reference inpaint "
        "in the interaction mask; finger occlusion preserved",
        "scale_anchor": "length/diameter vs hand width",
    },
    "accessory": {
        "label_de": "Accessoire",
        "examples": (
            "collar / Halsband",
            "necklace",
            "choker",
            "earrings",
            "glasses",
            "watch",
            "ring",
            "anklet",
            "handcuffs",
            "blindfold",
            "gag",
        ),
        "insertion": "worn: warp along body curvature (neck, wrist, ankle), "
        "contact shadow on skin, hair occlusion on top",
        "scale_anchor": "strap width / pendant size vs neck or wrist",
    },
    "clothing": {
        "label_de": "Kleidung",
        "examples": (
            "dress / Kleid",
            "lingerie set",
            "heels",
            "corset",
            "stockings",
            "uniform",
            "jacket",
        ),
        "insertion": "worn: virtual try-on / clothing-mask inpaint; composite "
        "only when pose matches, else reference-guided "
        "generation with exact fabric/pattern/seam description",
        "scale_anchor": "hem length / neckline vs body landmarks",
    },
    "food_object": {
        "label_de": "Essen / Haushaltsobjekt",
        "examples": (
            "banana",
            "cucumber",
            "carrot",
            "zucchini",
            "eggplant",
            "corn",
            "sausage",
            "pickle",
            "melon",
            "hairbrush",
            "electric toothbrush",
            "deodorant",
            "bottle",
            "showerhead",
            "pillow",
        ),
        "insertion": "interaction composite or reference inpaint; context "
        "decides held / oral / vaginal / beside / on table",
        "scale_anchor": "length/curvature vs hand and body",
    },
    "prop": {
        "label_de": "Requisite",
        "examples": ("chair", "mirror", "lamp", "phone", "camera", "book"),
        "insertion": "scene composite with contact shadow and occlusion",
        "scale_anchor": "size vs furniture and person",
    },
}

# Context decides HOW the object appears; the object itself stays identical.
INTERACTIONS = {
    "display": "object visible in scene, not touched (Porsche parked behind)",
    "beside": "object next to the person",
    "held": "held in hand, fingers wrap around it, grip occlusion",
    "worn": "worn on body (collar around neck, dress on body, heels on feet)",
    "sitting_in": "person sitting in/on it (in the Porsche, on the chair)",
    "leaning_on": "person leaning against it (against the Porsche fender)",
    "oral": "used orally, orientation and contact point from context",
    "vaginal": "used vaginally, orientation and contact point from context",
    "anal": "used anally, orientation and contact point from context",
    "rubbing": "rubbed against body, contact area and pressure from context",
    "background": "only background element, depth-of-field may soften it",
}

# Exact-description fields the vision scan must fill for every object.
DESCRIPTION_FIELDS = (
    "object_type",
    "brand_model",
    "colour",
    "secondary_colours",
    "material",
    "surface_finish",
    "shape_silhouette",
    "size_relative",
    "proportions",
    "markings_logo_text",
    "pattern",
    "parts_hardware",
    "condition_wear",
    "distinctive_features",
    "orientation_in_source",
    "must_not_change",
)

# Category-specific extra fields.
CATEGORY_FIELDS = {
    "vehicle": (
        "body_style",
        "paint_colour_code_look",
        "wheels_rims",
        "lights_shape",
        "windows_tint",
        "spoiler_aero",
        "badges",
        "license_plate_area",
        "interior_visible",
    ),
    "toy": (
        "length_diameter",
        "tip_shape",
        "base_flare",
        "texture_ribs",
        "controls_cable",
        "transparency",
    ),
    "accessory": (
        "strap_width",
        "buckle_type",
        "holes_stitching",
        "ring_pendant",
        "closure",
        "fit_tightness",
    ),
    "clothing": (
        "neckline",
        "sleeves_straps",
        "waist_fit",
        "hem_length",
        "fabric_drape",
        "seams_zipper_buttons",
        "pattern_repeat",
        "transparency_layers",
        "wrinkle_behaviour",
    ),
    "food_object": (
        "ripeness_colour_spots",
        "curvature",
        "length_thickness",
        "stem_tip",
        "skin_texture",
        "peeled_state",
    ),
    "prop": ("dimensions", "legs_base", "surface_reflection"),
}

# ---------------------------------------------------------------------------
# Insertion strategies, best first. Direct insertion of original pixels is
# always attempted before any regeneration.
# ---------------------------------------------------------------------------
INSERTION_STRATEGIES = (
    {
        "id": "direct_composite",
        "label": "Direct insert (original pixels)",
        "how": "SAM3/Grounding cutout -> alpha matting -> perspective/pose "
        "warp -> scale by anchor -> light/colour/grain harmonise -> "
        "contact shadow -> occlusion mask (hair/fingers/body over "
        "object) -> inpaint only seam edges at low denoise",
        "best_for": "Porsche in scene, collar, held banana/toy, props",
        "limits": "viewpoint must roughly match; large pose change breaks it",
    },
    {
        "id": "reference_inpaint",
        "label": "Reference-guided inpaint",
        "how": "mask the target region (neck for collar, clothing area for "
        "dress, interaction area for banana/toy, car silhouette), "
        "condition on source image reference + exact description + "
        "depth/canny of target pose, medium denoise, preserve "
        "everything outside mask",
        "best_for": "dress on different pose, collar on turned neck, object "
        "in hand with complex grip",
        "limits": "regenerates pixels; logo/text/small hardware can drift, "
        "verify against source and retry",
    },
    {
        "id": "exact_prompt",
        "label": "Exact prompt description only",
        "how": "full DESCRIPTION_FIELDS as ordered prompt fragment with "
        "synonym reinforcement and must-keep tags, negative prompt "
        "against generic/other-brand/other-colour variants",
        "best_for": "fallback when no usable source image / mask",
        "limits": "same type of object, not guaranteed the identical one",
    },
)

# Worn items need body-conforming treatment, not flat paste.
WORN_RULES = {
    "collar": (
        "strap follows neck curvature in 3D, front lower than back if head tilted",
        "buckle/ring/pendant at the position from the source or "
        "context (front centre default)",
        "holes and stitching stay readable",
        "tightness from fit slider: loose / snug / tight, skin contact "
        "shadow under strap edges",
        "hair falls over the strap where hair "
        "covers the neck; strap never floats in front of hair",
        "throat/neck anatomy unchanged, no neck thinning by the mask",
    ),
    "dress": (
        "fabric conforms to bust, waist, hips of the target body and pose; "
        "drape and folds follow gravity and pose, not the source pose",
        "neckline, straps/sleeves, waist seam, hem length at the same body "
        "landmarks as source",
        "pattern scale and repeat direction preserved, "
        "seams/zipper/buttons in the same places",
        "arms/hair occlude dress where they cross it; dress occludes body behind it",
        "transparency/layers as source; skin under sheer parts "
        "shows through with correct tint",
        "composite only if source pose matches target pose; otherwise "
        "reference inpaint (virtual try-on) is the honest route",
    ),
    "heels": (
        "foot angle and toe box follow target foot pose",
        "heel height changes leg/ankle geometry, inpaint ankle area",
    ),
    "glasses": (
        "bridge on nose, temples to ears, lens reflection from scene "
        "light, eyes visible through lenses"
    ),
}

# Character original images used directly: harder than objects.
CHARACTER_DIRECT_PLAN = (
    {
        "tier": 1,
        "id": "person_composite",
        "how": "SAM3 person cutout from original photo, composite into scene, "
        "harmonise light/shadow/grain, inpaint seam",
        "when": "pose, camera angle and lighting already fit the scene",
        "limits": "pose is frozen; interaction with objects/scene is fake "
        "unless occlusion and shadows are rebuilt carefully",
    },
    {
        "tier": 2,
        "id": "person_region_inpaint",
        "how": "generate scene + pose first (ControlNet pose/depth), mask "
        "person region, reference-guided inpaint conditioned on "
        "several original character images + exact character preset",
        "when": "new pose/scene, same character look",
        "limits": "identity can drift; verify face/body vs originals, retry "
        "with stronger reference weight / lower denoise",
    },
    {
        "tier": 3,
        "id": "multi_reference_conditioning",
        "how": "multi-reference image conditioning (IP-Adapter style / "
        "reference latent) with 3-8 originals: face, body, hair, "
        "outfit separately weighted",
        "when": "repeated generations of the same character",
        "limits": "needs a base/workflow that supports references; check "
        "Krea2/MOSS/Qwen-Image workflow support before promising",
    },
    {
        "tier": 4,
        "id": "trained_character_lora",
        "how": "train character LoRA from originals via LU/Unsloth character "
        "training, register in Slider Character Editor as module",
        "when": "character used often, any pose/scene/outfit",
        "limits": "training time and GPU lock; dataset quality decides",
    },
)

# Isolation: object module never writes character/pose/location fields.
FORBIDDEN_LEAKS = (
    "person identity/face/body/hair/skin/ethnicity from object image",
    "pose of a person holding/wearing the object in the source image",
    "location/background of the source image (unless user picks it as scene)",
    "artstyle of the source image",
)
ALLOWED_OUTPUTS = (
    "object identity + exact description",
    "category + tags + checkboxes",
    "placement + interaction from context",
    "scale anchor + size slider",
    "insertion strategy + mask/warp/harmonise plan",
    "must-keep checklist + verification criteria",
    "object preset (save)",
)

TAG_GROUPS = {
    "vehicle": (
        "porsche",
        "sports car",
        "convertible",
        "motorcycle",
        "bicycle",
        "truck",
        "classic car",
    ),
    "toy": ("dildo", "vibrator", "butt plug", "speculum", "pump", "wand"),
    "accessory": (
        "collar",
        "halsband",
        "choker",
        "necklace",
        "earrings",
        "glasses",
        "watch",
        "ring",
        "anklet",
        "handcuffs",
        "blindfold",
        "gag",
        "leash",
    ),
    "clothing": (
        "dress",
        "kleid",
        "evening dress",
        "summer dress",
        "lingerie",
        "heels",
        "corset",
        "stockings",
        "uniform",
        "jacket",
        "skirt",
    ),
    "food_object": (
        "banana",
        "cucumber",
        "carrot",
        "zucchini",
        "eggplant",
        "corn",
        "sausage",
        "pickle",
        "melon",
        "hairbrush",
        "toothbrush",
        "deodorant",
        "bottle",
        "showerhead",
        "pillow",
    ),
    "prop": ("chair", "mirror", "lamp", "phone", "camera", "book", "table"),
}


@dataclass
class ObjectSpec:
    name: str
    category: str
    interaction: str = "display"
    source_images: list = field(default_factory=list)
    description: dict = field(default_factory=dict)
    tags: list = field(default_factory=list)
    size_slider: int = 15  # 0-30, 15 = natural size from source
    exactness_slider: int = 30  # 0-30, 30 = identical object required
    placement: str = ""  # free text from context/prompt
    seed: int = SEED_DEFAULT


def classify(name: str, tags: list | None = None) -> str:
    text = (name + " " + " ".join(tags or [])).lower()
    for category, words in TAG_GROUPS.items():
        if any(w in text for w in words):
            return category
    if "porsche" in text or "car" in text:
        return "vehicle"
    return "prop"


def exact_description_prompt(spec: ObjectSpec) -> str:
    """Ordered prompt fragment: concrete object first, synonyms reinforce,
    no generic diluters. Missing fields are listed, never invented."""
    d = spec.description
    parts = []
    head = " ".join(
        x
        for x in (
            d.get("colour"),
            d.get("material"),
            d.get("brand_model") or spec.name,
            d.get("object_type"),
        )
        if x
    )
    parts.append(head.strip() or spec.name)
    for key in DESCRIPTION_FIELDS:
        if key in ("object_type", "brand_model", "colour", "material"):
            continue
        if d.get(key):
            parts.append(f"{key.replace('_', ' ')}: {d[key]}")
    for key in CATEGORY_FIELDS.get(spec.category, ()):
        if d.get(key):
            parts.append(f"{key.replace('_', ' ')}: {d[key]}")
    parts.append(INTERACTIONS[spec.interaction])
    if spec.placement:
        parts.append(spec.placement)
    return ", ".join(p for p in parts if p)


def missing_fields(spec: ObjectSpec) -> list:
    required = list(DESCRIPTION_FIELDS) + list(CATEGORY_FIELDS.get(spec.category, ()))
    return [k for k in required if not spec.description.get(k)]


def choose_strategy(
    spec: ObjectSpec, pose_matches: bool = False, viewpoint_matches: bool = True
) -> dict:
    if not spec.source_images:
        return INSERTION_STRATEGIES[2]
    if spec.category == "clothing" and not pose_matches:
        return INSERTION_STRATEGIES[1]  # dress drape must be regenerated
    if spec.category == "vehicle" and not viewpoint_matches:
        return INSERTION_STRATEGIES[1]
    return INSERTION_STRATEGIES[0]


def insertion_plan(
    spec: ObjectSpec, pose_matches: bool = False, viewpoint_matches: bool = True
) -> dict:
    strategy = choose_strategy(spec, pose_matches, viewpoint_matches)
    steps = [
        "scan source image(s) with vision model, fill exact description, "
        "report missing fields instead of inventing them",
        f"strategy: {strategy['id']} - {strategy['how']}",
        f"scale anchor: {CATEGORIES[spec.category]['scale_anchor']}; "
        f"size slider {spec.size_slider}/30",
        f"interaction from context: {spec.interaction} "
        f"({INTERACTIONS[spec.interaction]})",
        "occlusion order: background -> object -> body parts in front "
        "(hair, fingers, arms) -> contact shadow -> grain/colour match",
        "verify result vs source: colour, shape, markings/logo/text, "
        "hardware, scale, placement, interaction contact point, lighting; "
        "retry with adjusted mask/denoise/reference weight if drift",
        "save object preset + Obsidian note; old versions never deleted",
    ]
    worn_key = None
    low = spec.name.lower()
    for key in WORN_RULES:
        if (
            key in low
            or (key == "collar" and "halsband" in low)
            or (key == "dress" and "kleid" in low)
        ):
            worn_key = key
    return {
        "object": spec.name,
        "category": spec.category,
        "interaction": spec.interaction,
        "strategy": strategy["id"],
        "exact_prompt": exact_description_prompt(spec),
        "missing_description_fields": missing_fields(spec),
        "worn_rules": list(WORN_RULES.get(worn_key, ())),
        "steps": steps,
        "seed": spec.seed,
        "isolation": {
            "allowed": list(ALLOWED_OUTPUTS),
            "forbidden_leaks": list(FORBIDDEN_LEAKS),
        },
        "execution": "dry-run plan; runtime is a confirmed Suite action "
        "behind GPU lock",
    }


def prefill_from_prompt(prompt: str) -> list:
    """Prompt -> object specs (tags clicked automatically). Interaction is
    read from context words; object identity stays exact, person/pose/
    location words are not consumed by this module."""
    low = prompt.lower()
    specs = []
    interaction = "display"
    for word, inter in (
        ("oral", "oral"),
        ("vaginal", "vaginal"),
        ("anal", "anal"),
        ("wearing", "worn"),
        ("trägt", "worn"),
        ("holding", "held"),
        ("hält", "held"),
        ("sitting in", "sitting_in"),
        ("leaning", "leaning_on"),
        ("beside", "beside"),
        ("neben", "beside"),
    ):
        if word in low:
            interaction = inter
            break
    for category, words in TAG_GROUPS.items():
        for w in words:
            if re.search(rf"\b{re.escape(w)}\b", low):
                inter = interaction
                if category in ("accessory", "clothing") and inter == "display":
                    inter = "worn"
                if category == "vehicle" and inter == "display":
                    inter = "beside"
                specs.append(
                    ObjectSpec(name=w, category=category, interaction=inter, tags=[w])
                )
    return specs


def character_direct_plan(source_images: list, pose_matches: bool = False) -> dict:
    tier = CHARACTER_DIRECT_PLAN[0] if pose_matches else CHARACTER_DIRECT_PLAN[1]
    return {
        "source_images": source_images,
        "recommended_tier": tier,
        "all_tiers": list(CHARACTER_DIRECT_PLAN),
        "note": "original character images can be used directly; composite "
        "is exact but pose-frozen, inpaint/reference tiers allow "
        "new pose/scene with verification against originals, "
        "trained LoRA is the repeatable long-term route",
        "seed": SEED_DEFAULT,
        "obsidian_required": OBSIDIAN_REQUIRED,
    }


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
        ("prefill_image", "confirm"),
        ("prefill_name_search", "read"),
        ("prefill_tag_search", "read"),
        ("prefill_prompt", "read"),
        ("describe_exact", "confirm"),
        ("plan_insertion", "read"),
        ("insert_composite", "confirm+gpu_lock"),
        ("insert_inpaint", "confirm+gpu_lock"),
        ("character_direct_plan", "read"),
        ("save_preset", "confirm"),
    )
)

EXAMPLES = {
    "porsche": ObjectSpec(
        name="Porsche 911",
        category="vehicle",
        interaction="leaning_on",
        source_images=["porsche.jpg"],
        tags=["porsche", "sports car"],
        placement="parked in the scene, person leaning on front fender",
        description={
            "object_type": "sports car",
            "brand_model": "Porsche 911",
            "colour": "guards red",
            "material": "painted metal",
            "shape_silhouette": "low coupe, round headlights",
            "markings_logo_text": "Porsche crest on hood",
            "wheels_rims": "silver five-spoke",
            "must_not_change": "colour, model, wheels, crest",
        },
    ),
    "banana": ObjectSpec(
        name="banana",
        category="food_object",
        interaction="vaginal",
        source_images=["banana.jpg"],
        tags=["banana"],
        description={
            "object_type": "banana",
            "colour": "yellow",
            "ripeness_colour_spots": "ripe, few brown spots",
            "curvature": "gentle curve",
            "length_thickness": "long, thick",
            "must_not_change": "ripeness, curvature, size",
        },
    ),
    "collar": ObjectSpec(
        name="collar / Halsband",
        category="accessory",
        interaction="worn",
        source_images=["collar.jpg"],
        tags=["collar", "halsband"],
        placement="worn around the neck, ring at front centre",
        description={
            "object_type": "collar",
            "colour": "black",
            "material": "leather",
            "strap_width": "wide strap",
            "buckle_type": "silver buckle at back",
            "ring_pendant": "silver O-ring front centre",
            "holes_stitching": "white stitching, five holes",
            "fit_tightness": "snug",
            "must_not_change": "colour, ring, stitching, width",
        },
    ),
    "dress": ObjectSpec(
        name="dress / Kleid",
        category="clothing",
        interaction="worn",
        source_images=["dress.jpg"],
        tags=["dress", "kleid"],
        placement="worn on the body, exactly this dress",
        description={
            "object_type": "dress",
            "colour": "emerald green",
            "material": "satin",
            "neckline": "deep V neckline",
            "sleeves_straps": "thin spaghetti straps",
            "waist_fit": "fitted waist",
            "hem_length": "mini, mid-thigh",
            "fabric_drape": "fluid satin drape, soft folds",
            "must_not_change": "colour, neckline, hem length, fabric",
        },
    ),
}


def self_test() -> dict:
    checks = []

    def ok(name, cond):
        checks.append({"check": name, "passed": bool(cond)})

    ok(
        "categories",
        set(CATEGORIES)
        == {"vehicle", "toy", "accessory", "clothing", "food_object", "prop"},
    )
    ok("classify porsche", classify("Porsche 911") == "vehicle")
    ok("classify collar", classify("Halsband", ["collar"]) == "accessory")
    ok("classify dress", classify("Kleid", ["dress"]) == "clothing")

    porsche = insertion_plan(EXAMPLES["porsche"])
    ok("porsche direct composite", porsche["strategy"] == "direct_composite")
    ok(
        "porsche exact prompt",
        "guards red" in porsche["exact_prompt"]
        and "Porsche crest" in porsche["exact_prompt"],
    )

    banana = insertion_plan(EXAMPLES["banana"])
    ok(
        "banana context interaction",
        banana["interaction"] == "vaginal" and "vaginally" in banana["exact_prompt"],
    )

    collar = insertion_plan(EXAMPLES["collar"])
    ok(
        "collar worn rules",
        len(collar["worn_rules"]) >= 5 and collar["strategy"] == "direct_composite",
    )

    dress_new_pose = insertion_plan(EXAMPLES["dress"], pose_matches=False)
    dress_same_pose = insertion_plan(EXAMPLES["dress"], pose_matches=True)
    ok(
        "dress new pose inpaint",
        dress_new_pose["strategy"] == "reference_inpaint"
        and len(dress_new_pose["worn_rules"]) >= 5,
    )
    ok("dress same pose composite", dress_same_pose["strategy"] == "direct_composite")

    no_image = ObjectSpec(name="banana", category="food_object")
    ok(
        "no image exact prompt fallback",
        choose_strategy(no_image)["id"] == "exact_prompt",
    )
    ok("missing fields reported", "colour" in missing_fields(no_image))

    specs = prefill_from_prompt(
        "woman wearing a collar and a dress beside a porsche, holding a banana"
    )
    names = {s.name for s in specs}
    ok("prompt prefill objects", {"collar", "dress", "porsche", "banana"} <= names)
    ok(
        "prompt prefill worn",
        all(
            s.interaction == "worn"
            for s in specs
            if s.category in ("accessory", "clothing") and s.name in ("collar", "dress")
        ),
    )

    char = character_direct_plan(["orig1.jpg", "orig2.jpg"])
    ok(
        "character direct tiers",
        len(char["all_tiers"]) == 4
        and char["recommended_tier"]["id"] == "person_region_inpaint",
    )
    ok("seed 42", SEED_DEFAULT == 42 and porsche["seed"] == 42)
    ok(
        "actions parity",
        all(a["ui"] and a["cli"] and a["mcp"] and a["api"] for a in ACTIONS)
        and len(ACTIONS) == 10,
    )
    ok("isolation leaks listed", len(FORBIDDEN_LEAKS) == 4)

    passed = sum(1 for c in checks if c["passed"])
    return {
        "passed": passed,
        "total": len(checks),
        "checks": checks,
        "all_passed": passed == len(checks),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "command",
        nargs="?",
        default="self-test",
        choices=("self-test", "plan", "prompt", "character"),
    )
    parser.add_argument("value", nargs="?", default="")
    args = parser.parse_args()
    if args.command == "plan":
        spec = EXAMPLES.get(args.value or "porsche", EXAMPLES["porsche"])
        print(json.dumps(insertion_plan(spec), indent=2, ensure_ascii=False))
    elif args.command == "prompt":
        specs = prefill_from_prompt(args.value)
        print(json.dumps([asdict(s) for s in specs], indent=2, ensure_ascii=False))
    elif args.command == "character":
        print(
            json.dumps(
                character_direct_plan(["original.jpg"]), indent=2, ensure_ascii=False
            )
        )
    else:
        result = self_test()
        print(json.dumps(result, indent=2, ensure_ascii=False))
        raise SystemExit(0 if result["all_passed"] else 1)


if __name__ == "__main__":
    main()
