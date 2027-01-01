"""Image cutout compose: cut categories/parts out of source images and build
them into a generated target image, instead of describing them in a prompt only.

English source language. Static planning/registry module only:
no GPU work, no downloads, no deletion, no program start, no web fetch.
Runtime segmentation/compositing/inpainting stays a confirmed Suite action
behind the GPU lock.

Requested flow (user, 2026-12-22):
- Categories are taken over from an image for real: the region is cut out
  (segmentation mask + alpha matting) and built into the target image.
- Character works from several source images at once: one full-body image
  plus part images, for example only breasts or only vagina, that the
  character should have in addition to / instead of what the full-body
  image shows.
- Three build stages, best first:
  1. Direct pixel composite of the original cutout (pose/angle/light fit).
  2. Reference-guided inpaint into the target mask (pose/angle differ).
  3. Exact prompt description fallback (no usable source pixels).
- Every result is verified against the source cutout; drift triggers a
  retry with the next stage instead of silently accepting a changed part.

Rules kept from the Suite:
- Seed 42 is the active default (editable, never random by default).
- Obsidian QwenArchiv note is mandatory for every compose preset/run.
- Presets are versioned and never deleted; rollback points at an older one.
- Preset sorting axis is real vs animated, not adult vs non-adult.
- Module isolation: a source image contributes only its own category.
  A location photo does not change character sliders, an object photo
  does not change pose/location/artstyle, a part photo changes only
  its own body region.
- Every character is an adult 18-99; age/category wording appears once
  in the subject token, part descriptions stay concrete (no repeated
  generalisations that dilute the feature).
"""

from __future__ import annotations

import argparse
import json
from dataclasses import dataclass, field

SEED_DEFAULT = 42
OBSIDIAN_MANDATORY = True
PRESET_KINDS = ("real", "animated")  # sorting axis, never adult/non-adult

# ---------------------------------------------------------------------------
# Categories that can be cut out of a source image and built into the target.
# ``cutout`` says how literally pixels can move:
#   direct   - original pixels can be composited when pose/angle/light fit
#   region   - body region transplant; direct only at matching angle/pose,
#              otherwise reference-guided inpaint into the target region mask
#   plate    - background plate; target subject is composited/generated on it
#   guide    - no pixels move; structure (pose/depth) guides generation
#   style    - no pixels move; look is transferred by reference conditioning
# ---------------------------------------------------------------------------

CATEGORIES: dict[str, dict] = {
    "character_full": {
        "label_de": "Character Ganzkoerper",
        "cutout": "region",
        "mask_prompt": "whole person",
        "contributes": (
            "identity",
            "face",
            "hair",
            "body proportions",
            "skin tone",
            "pose base",
        ),
        "ignored": ("location", "objects", "artstyle"),
    },
    "character_part": {
        "label_de": "Character Teilbild",
        "cutout": "region",
        "mask_prompt": "named body region only",
        "contributes": ("only the named body region",),
        "ignored": (
            "identity outside region",
            "pose",
            "location",
            "objects",
            "artstyle",
        ),
    },
    "clothing": {
        "label_de": "Kleidung (Kleid, Dessous, Uniform ...)",
        "cutout": "direct",
        "mask_prompt": "garment only, no body",
        "contributes": (
            "garment cut",
            "fabric",
            "pattern",
            "color",
            "seams",
            "hardware",
        ),
        "ignored": ("wearer identity", "wearer body", "location"),
    },
    "accessory": {
        "label_de": "Accessoire (Halsband, Kette, Brille ...)",
        "cutout": "direct",
        "mask_prompt": "accessory only",
        "contributes": ("shape", "material", "color", "hardware", "fit"),
        "ignored": ("wearer identity", "location"),
    },
    "object": {
        "label_de": "Gegenstand (Porsche, Moebel, Instrument ...)",
        "cutout": "direct",
        "mask_prompt": "object only",
        "contributes": ("brand/model", "color", "material", "markings", "proportions"),
        "ignored": ("person in source", "pose", "location", "artstyle"),
    },
    "toy_food_household": {
        "label_de": "Toy / Essen / Haushaltsgegenstand",
        "cutout": "direct",
        "mask_prompt": "item only",
        "contributes": ("exact item", "color", "material", "size relation"),
        "ignored": ("person in source", "location"),
    },
    "animal_prop": {
        "label_de": "Tier als Requisite (daneben/gehalten)",
        "cutout": "direct",
        "mask_prompt": "animal only",
        "contributes": ("species/breed", "fur pattern", "collar"),
        "ignored": ("person in source", "location"),
        "rule": "beside or held only, never sexual interaction with animals",
    },
    "location_plate": {
        "label_de": "Location/Szene als Hintergrundplatte",
        "cutout": "plate",
        "mask_prompt": "background without the model",
        "contributes": ("room/place", "furniture layout", "lighting mood"),
        "ignored": ("model identity", "model skin/ethnicity", "pose"),
    },
    "pose_guide": {
        "label_de": "Pose (Struktur, keine Pixel)",
        "cutout": "guide",
        "mask_prompt": "pose skeleton / depth map",
        "contributes": ("limb positions", "gaze direction", "body angle"),
        "ignored": ("identity", "hair", "body shape", "location"),
    },
    "practice_region": {
        "label_de": "Praktik/Interaktion (Kontaktregion)",
        "cutout": "guide",
        "mask_prompt": "contact/interaction region",
        "contributes": ("interaction type", "contact points"),
        "ignored": ("identity", "location", "artstyle"),
    },
    "artstyle_reference": {
        "label_de": "Artstyle/Qualitaet/Kamera (Referenz, keine Pixel)",
        "cutout": "style",
        "mask_prompt": "whole frame look",
        "contributes": (
            "amateur/studio look",
            "lens",
            "color grade",
            "orientation 9:16 or 16:9",
        ),
        "ignored": ("identity", "objects", "location content"),
    },
}

# ---------------------------------------------------------------------------
# Character part images. A full-body image defines identity, proportions and
# pose base; each part image overrides exactly its own region on top.
# Priority: explicit part image > full-body image > slider values > prompt
# tags > name/tag search result. Conflicts are reported, never silently
# merged into a different region.
# ---------------------------------------------------------------------------

CHARACTER_PARTS: dict[str, dict] = {
    "face": {
        "label_de": "Gesicht",
        "landmarks": ("eyes", "nose", "lips", "jawline", "cheekbones"),
        "keeps": (
            "face shape",
            "eye shape/color",
            "lip shape",
            "dimples",
            "blush",
            "makeup",
        ),
        "blend_boundary": "hairline, jaw, neck",
    },
    "hair": {
        "label_de": "Haare",
        "landmarks": ("hairline", "parting", "shoulder fall"),
        "keeps": ("color", "length", "texture", "style", "two-tone split"),
        "blend_boundary": "hairline, shoulders, background strands",
    },
    "breasts": {
        "label_de": "Brueste",
        "landmarks": (
            "sternum",
            "nipple positions",
            "underbust fold",
            "shoulder width",
        ),
        "keeps": (
            "size",
            "shape",
            "sag/perkiness",
            "areola size/color",
            "nipple size/protrusion",
            "spacing",
        ),
        "blend_boundary": "chest skin gradient, underbust shadow",
    },
    "butt": {
        "label_de": "Po",
        "landmarks": ("hip width", "glute fold", "thigh transition"),
        "keeps": (
            "size",
            "fullness",
            "lift/sag",
            "fold definition",
            "cellulite",
            "dimples",
        ),
        "blend_boundary": "lower back, hip, thigh transition",
    },
    "mons_vagina": {
        "label_de": "Liebeshuegel / Vagina",
        "landmarks": ("mons pubis", "hip bones", "thigh gap", "perineum"),
        "keeps": (
            "mons size/fullness",
            "labia majora/minora size",
            "meat curtains",
            "innie/outie",
            "clit size/hood",
            "opening/tight-loose state",
            "part colors from black through hellrosa to almost white",
            "pubic hair zone",
        ),
        "blend_boundary": "mons-to-belly gradient, inner thighs",
    },
    "belly_waist": {
        "label_de": "Bauch / Taille",
        "landmarks": ("navel", "hip bones", "ribcage"),
        "keeps": (
            "belly fat distribution",
            "sitting folds",
            "sixpack",
            "visible ribs",
            "stretch marks",
            "waist width",
        ),
        "blend_boundary": "ribcage, hips",
    },
    "hands": {
        "label_de": "Haende",
        "landmarks": ("wrist", "finger joints"),
        "keeps": ("finger length", "nails", "rings"),
        "blend_boundary": "wrist",
    },
    "feet": {
        "label_de": "Fuesse",
        "landmarks": ("ankle", "toe joints"),
        "keeps": ("toe shape", "nail polish", "anklet"),
        "blend_boundary": "ankle",
    },
    "skin_texture": {
        "label_de": "Hauttextur / Unreinheiten / Haarzonen",
        "landmarks": ("region border",),
        "keeps": (
            "pores",
            "freckles",
            "moles",
            "acne/blemishes",
            "cellulite",
            "stretch marks",
            "body-hair zones",
            "peach fuzz",
            "stubble",
        ),
        "blend_boundary": "feathered region edge",
    },
    "tattoo_scar": {
        "label_de": "Tattoo / Narbe / Muttermal",
        "landmarks": ("body anchor point", "rotation on skin"),
        "keeps": ("motif", "line work", "color", "exact placement"),
        "blend_boundary": "skin curvature warp",
    },
}

PART_PRIORITY = (
    "explicit part image",
    "full-body image",
    "slider values",
    "prompt tags",
    "name/tag search",
)

# ---------------------------------------------------------------------------
# Build stages. Direct composite is the real cut-out-and-build-in path;
# inpaint keeps the source as reference inside the target mask when the
# angle/pose does not allow moving pixels; prompt text is only fallback.
# ---------------------------------------------------------------------------

STAGES: tuple[dict, ...] = (
    {
        "id": "direct_composite",
        "label_de": "Originalpixel direkt einbauen",
        "needs": (
            "segmentation mask (SAM3/Grounding)",
            "alpha matting",
            "matching pose/angle",
            "scale anchor",
            "light/color harmonisation",
            "contact shadow",
            "occlusion by hair/fingers/arms",
            "seam inpaint at low denoise only",
        ),
        "result": "the exact cut-out region appears in the target image",
    },
    {
        "id": "reference_inpaint",
        "label_de": "Referenzgefuehrtes Inpaint in Zielmaske",
        "needs": (
            "target region mask from pose/depth",
            "source cutout as reference conditioning",
            "part description with must-keep fields",
            "denoise limited to the mask",
        ),
        "result": "same part rebuilt in the new pose/angle, verified "
        "against the source",
    },
    {
        "id": "prompt_fallback",
        "label_de": "Exakte Prompt-Beschreibung (kein Bild)",
        "needs": (
            "must-keep description fields",
            "synonym reinforcement",
            "slider-derived strength",
        ),
        "result": "closest description-only approximation, marked as such",
    },
)

# Compatibility scoring decides the stage. Each factor 0..1, weighted.
COMPATIBILITY_FACTORS = {
    "pose_angle_match": 0.30,  # same viewing angle / body rotation
    "resolution_match": 0.20,  # source region sharp enough for target size
    "lighting_match": 0.15,  # direction/color can be harmonised
    "scale_plausible": 0.15,  # part fits target proportions via anchors
    "occlusion_clean": 0.10,  # region fully visible, nothing covering it
    "boundary_clean": 0.10,  # skin/background edge can be feathered
}
DIRECT_THRESHOLD = 0.72  # >= : move original pixels
INPAINT_THRESHOLD = 0.38  # >= : reference inpaint; below: prompt fallback

# Verification of the built-in region against the source cutout.
VERIFY_CHECKS = (
    "shape/silhouette",
    "size relation to body anchors",
    "color of the part",
    "markings/logo/text where present",
    "hardware/pattern where present",
    "placement on landmarks",
    "contact points",
    "light direction",
    "skin-tone gradient at boundary",
    "no extra fingers/limbs at seam",
    "region did not drift into another category",
)
VERIFY_PASS_SCORE = 0.80
MAX_RETRIES = 2  # then next stage; never silently accept drift


@dataclass
class SourceImage:
    """One imported source image assigned to exactly one category."""

    path: str
    category: str  # key of CATEGORIES
    part: str | None = None  # key of CHARACTER_PARTS if part
    compatibility: dict = field(default_factory=dict)  # factor -> 0..1
    must_keep: tuple = ()  # fields that must not change
    note: str = ""

    def validate(self) -> list[str]:
        problems = []
        if self.category not in CATEGORIES:
            problems.append(f"unknown category: {self.category}")
        if self.category == "character_part" and self.part not in CHARACTER_PARTS:
            problems.append(f"character_part needs a known part, got {self.part}")
        if self.part and self.category != "character_part":
            problems.append("part is only valid for character_part")
        for factor in self.compatibility:
            if factor not in COMPATIBILITY_FACTORS:
                problems.append(f"unknown compatibility factor: {factor}")
        return problems


def compatibility_score(source: SourceImage) -> float:
    """Weighted 0..1 score; missing factors count as neutral 0.5."""
    total = 0.0
    for factor, weight in COMPATIBILITY_FACTORS.items():
        total += weight * float(source.compatibility.get(factor, 0.5))
    return round(total, 4)


def choose_stage(source: SourceImage) -> dict:
    """Pick direct composite / reference inpaint / prompt fallback."""
    kind = CATEGORIES[source.category]["cutout"]
    score = compatibility_score(source)
    if kind == "guide":
        stage = "pose/depth guide conditioning (no pixels move)"
    elif kind == "style":
        stage = "style reference conditioning (no pixels move)"
    elif kind == "plate":
        stage = "background plate, subject generated/composited on top"
    elif score >= DIRECT_THRESHOLD:
        stage = "direct_composite"
    elif score >= INPAINT_THRESHOLD:
        stage = "reference_inpaint"
    else:
        stage = "prompt_fallback"
    return {
        "source": source.path,
        "category": source.category,
        "part": source.part,
        "score": score,
        "stage": stage,
    }


def compose_plan(
    sources: list[SourceImage],
    *,
    kind: str = "real",
    seed: int = SEED_DEFAULT,
    prompt: str = "",
    confirm: bool = False,
    dry_run: bool = True,
) -> dict:
    """Full dry-run plan: cut out every category, build into one target.

    Character assembly order: full-body base first (identity/proportions/
    pose), then each part image overrides only its region, then clothing/
    accessories/objects, location plate underneath, pose/practice guides
    and artstyle reference condition the generation. Execution itself is a
    confirmed Suite action behind the GPU lock; this module only plans.
    """
    if kind not in PRESET_KINDS:
        raise ValueError(f"kind must be one of {PRESET_KINDS}, got {kind}")
    problems = [p for s in sources for p in s.validate()]
    parts = [s.part for s in sources if s.category == "character_part"]
    duplicate_parts = sorted({p for p in parts if parts.count(p) > 1})

    order = (
        "location_plate",
        "character_full",
        "character_part",
        "clothing",
        "accessory",
        "object",
        "toy_food_household",
        "animal_prop",
        "pose_guide",
        "practice_region",
        "artstyle_reference",
    )
    steps = []
    for category in order:
        for source in sources:
            if source.category != category:
                continue
            decision = choose_stage(source)
            cat = CATEGORIES[category]
            step = {
                **decision,
                "mask_prompt": cat["mask_prompt"],
                "contributes": list(cat["contributes"]),
                "ignored_isolation": list(cat["ignored"]),
                "must_keep": list(source.must_keep),
            }
            if source.part:
                part = CHARACTER_PARTS[source.part]
                step["landmarks"] = list(part["landmarks"])
                step["keeps"] = list(part["keeps"])
                step["blend_boundary"] = part["blend_boundary"]
                step["priority"] = PART_PRIORITY[0]
            steps.append(step)

    return {
        "kind": kind,  # real vs animated only
        "seed": seed,  # always active, default 42
        "prompt": prompt,
        "dry_run": dry_run,
        "execute": bool(confirm and not dry_run),
        "gpu_lock": "execution only as confirmed Suite action behind GPU lock",
        "obsidian_mandatory": OBSIDIAN_MANDATORY,
        "obsidian_note": "Knowledge/Apps/Image-Cutout-Compose-2026-12-22.md",
        "preset_storage": f"compose-presets/{kind}/<name>/ (versioned, never deleted)",
        "problems": problems,
        "duplicate_parts_reported": duplicate_parts,
        "part_priority": list(PART_PRIORITY),
        "steps": steps,
        "verification": {
            "checks": list(VERIFY_CHECKS),
            "pass_score": VERIFY_PASS_SCORE,
            "max_retries": MAX_RETRIES,
            "on_drift": "retry, then next stage, report drift; never "
            "silently accept a changed part/object",
        },
        "honest_limits": (
            "Direct pixel transplant needs matching angle/pose/light; a "
            "front part photo cannot become a side view by cutting alone, "
            "that case is reference inpaint. Identity/body regions are "
            "harder than objects because pose is frozen in the source and "
            "skin boundaries must blend; verification against the source "
            "decides, user judges the visual result."
        ),
    }


# UI/CLI/MCP/API parity actions (same registry shape as the other modules).
ACTIONS = tuple(
    {
        "id": f"cutout.{name}",
        "ui": True,
        "cli": True,
        "mcp": True,
        "api": True,
        "safety": safety,
    }
    for name, safety in (
        ("categories", "read"),
        ("parts", "read"),
        ("plan", "read"),
        ("score", "read"),
        ("verify_plan", "read"),
        ("compose", "confirm+gpu_lock"),
        ("save_preset", "confirm"),
        ("load_preset", "read"),
    )
)


def self_test() -> dict:
    checks = []

    def check(name: str, ok: bool) -> None:
        checks.append({"name": name, "ok": bool(ok)})

    full = SourceImage(
        "fullbody.png",
        "character_full",
        compatibility={
            "pose_angle_match": 0.9,
            "resolution_match": 0.9,
            "lighting_match": 0.8,
            "scale_plausible": 0.9,
            "occlusion_clean": 0.9,
            "boundary_clean": 0.8,
        },
    )
    breasts = SourceImage(
        "breasts.png",
        "character_part",
        part="breasts",
        compatibility={
            "pose_angle_match": 0.85,
            "resolution_match": 0.95,
            "lighting_match": 0.8,
            "scale_plausible": 0.85,
            "occlusion_clean": 1.0,
            "boundary_clean": 0.85,
        },
        must_keep=("areola color", "nipple protrusion"),
    )
    vagina_side = SourceImage(
        "vagina.png",
        "character_part",
        part="mons_vagina",
        compatibility={
            "pose_angle_match": 0.35,
            "resolution_match": 0.9,
            "lighting_match": 0.6,
            "scale_plausible": 0.8,
            "occlusion_clean": 0.9,
            "boundary_clean": 0.7,
        },
    )
    porsche = SourceImage(
        "porsche.jpg",
        "object",
        compatibility={
            "pose_angle_match": 0.95,
            "resolution_match": 0.95,
            "lighting_match": 0.9,
            "scale_plausible": 0.95,
            "occlusion_clean": 1.0,
            "boundary_clean": 0.95,
        },
    )
    collar = SourceImage("collar.png", "accessory")
    garage = SourceImage("garage.jpg", "location_plate")
    pose = SourceImage("pose.jpg", "pose_guide")
    style = SourceImage("phone.jpg", "artstyle_reference")

    plan = compose_plan(
        [full, breasts, vagina_side, porsche, collar, garage, pose, style],
        prompt="kneeling in a garage, amateur phone photo",
    )
    by_part = {s["part"]: s for s in plan["steps"] if s["part"]}
    by_cat = {s["category"]: s for s in plan["steps"]}

    check("seed 42 default", plan["seed"] == 42)
    check(
        "real/animated axis only",
        plan["kind"] == "real" and PRESET_KINDS == ("real", "animated"),
    )
    check("dry run default, no execution", plan["dry_run"] and not plan["execute"])
    check(
        "full body before parts",
        [s["category"] for s in plan["steps"]].index("character_full")
        < [s["category"] for s in plan["steps"]].index("character_part"),
    )
    check(
        "breast part direct composite",
        by_part["breasts"]["stage"] == "direct_composite",
    )
    check(
        "angle-mismatched vagina part inpaint, not fake cutout",
        by_part["mons_vagina"]["stage"] == "reference_inpaint",
    )
    check(
        "part priority explicit part first",
        by_part["breasts"]["priority"] == "explicit part image",
    )
    check(
        "part keeps areola/nipple details",
        any("areola" in k for k in by_part["breasts"]["keeps"]),
    )
    check(
        "mons/vagina keeps labia/clit/colors",
        any("labia" in k for k in by_part["mons_vagina"]["keeps"])
        and any("hellrosa" in k for k in by_part["mons_vagina"]["keeps"]),
    )
    check(
        "porsche object direct composite",
        by_cat["object"]["stage"] == "direct_composite",
    )
    check(
        "location plate ignores model ethnicity",
        any("ethnicity" in i for i in by_cat["location_plate"]["ignored_isolation"]),
    )
    check("pose guide moves no pixels", "no pixels" in by_cat["pose_guide"]["stage"])
    check(
        "artstyle reference moves no pixels",
        "no pixels" in by_cat["artstyle_reference"]["stage"],
    )
    check(
        "verification with retry and pass score",
        plan["verification"]["pass_score"] == VERIFY_PASS_SCORE
        and plan["verification"]["max_retries"] == MAX_RETRIES,
    )
    check("obsidian mandatory", plan["obsidian_mandatory"])
    check(
        "unknown part reported",
        SourceImage("x.png", "character_part", part="nope").validate(),
    )
    check(
        "duplicate parts reported",
        compose_plan([breasts, breasts])["duplicate_parts_reported"] == ["breasts"],
    )
    check(
        "actions parity",
        all(a["ui"] and a["cli"] and a["mcp"] and a["api"] for a in ACTIONS),
    )
    check("no problems in example plan", plan["problems"] == [])

    passed = sum(1 for c in checks if c["ok"])
    return {"passed": passed, "total": len(checks), "checks": checks}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("self-test")
    sub.add_parser("categories")
    sub.add_parser("parts")
    plan_p = sub.add_parser("plan")
    plan_p.add_argument("--kind", default="real", choices=PRESET_KINDS)
    plan_p.add_argument("--seed", type=int, default=SEED_DEFAULT)
    args = parser.parse_args()

    if args.cmd == "self-test":
        result = self_test()
        print(json.dumps(result, indent=2, ensure_ascii=False))
        return 0 if result["passed"] == result["total"] else 1
    if args.cmd == "categories":
        print(json.dumps(CATEGORIES, indent=2, ensure_ascii=False))
        return 0
    if args.cmd == "parts":
        print(json.dumps(CHARACTER_PARTS, indent=2, ensure_ascii=False))
        return 0
    # Example: full body + breast part + vagina part + Porsche + collar.
    example = [
        SourceImage(
            "fullbody.png", "character_full", compatibility={"pose_angle_match": 0.9}
        ),
        SourceImage(
            "breasts.png",
            "character_part",
            part="breasts",
            compatibility={"pose_angle_match": 0.85, "resolution_match": 0.95},
        ),
        SourceImage(
            "vagina.png",
            "character_part",
            part="mons_vagina",
            compatibility={"pose_angle_match": 0.35, "resolution_match": 0.9},
        ),
        SourceImage(
            "porsche.jpg",
            "object",
            compatibility={"pose_angle_match": 0.95, "resolution_match": 0.95},
        ),
        SourceImage("collar.png", "accessory"),
        SourceImage("garage.jpg", "location_plate"),
    ]
    print(
        json.dumps(
            compose_plan(example, kind=args.kind, seed=args.seed),
            indent=2,
            ensure_ascii=False,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
