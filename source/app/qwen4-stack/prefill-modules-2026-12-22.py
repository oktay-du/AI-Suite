"""Independent prefill modules: character, pose, location/scene, practice, artstyle.

English source language. Static planning/registry module only: no GPU work,
no downloads, no deletion, no program start, no web fetch. Runtime image
analysis, vault/internet search and generation stay confirmed Suite actions
behind the GPU lock.

Flow requested by user:
1. Before prompt generation the user may add one or more example images,
   type a name, click tags, search tags, or only fill in a prompt and click
   "Prefill tags". The AI evaluates which details are present and at which
   strength, reads the existing lists first, and prefills sliders, tags and
   checkboxes from image + name + tags + original prompt + clicked tags.
2. Missing details the AI finds are stored forever, but under a separate
   "new details" registry (candidate/quarantine), never by editing the core
   lists, so a broken addition can never corrupt the known lists.
3. The user can click more tags afterwards, go to the Slider Character
   Editor, and run tag search + name search + image import combined there;
   the preset is filled from everything before plus the current input.
4. Character, Pose, Location/Scene, Practice and Artstyle are independent
   modules, each with its own image import, name search, tag search, prompt
   prefill and presets. Cross-contamination is prevented by domain rules:
   a location image showing e.g. a black model contributes only the
   location, never skin/ethnicity/identity into character sliders or tags.
   The same isolation applies to pose, practice and artstyle.
5. Artstyle covers amateur vs studio, phone portrait (vertical) and
   widescreen video, also fillable from images and tag search.
"""

from __future__ import annotations

import argparse
import json
import re
from dataclasses import asdict, dataclass

SEED_DEFAULT = 42
OBSIDIAN_REQUIRED = True
PAID_CIVITAI_IDS_EXCLUDED = (118111, 897413, 2257360, 720280, 3081585)
VISION_MODELS = {
    "first": "qwen35-2b-vision-heretic (iGPU, fast image scan)",
    "hard": "qwen4-vision (CUDA, hard image/OCR/grounding, ~15 s ok)",
    "text": "qwen35-2b-vision-heretic small chat, escalate to Qwen4-35B-A3B IQ2_S",
}
SEARCH_ORDER = (
    "obsidian_qwenarchiv_vault",
    "installed_lora_characters",  # character module only
    "mnemopi_memories",
    "internet_manufacturer_source_first",  # civitai.red for safetensors
    "example_images",
)
NEW_DETAILS_FILE = "character-presets/learned-new-details.json"
NEW_DETAILS_OBSIDIAN = "Knowledge/Apps/Learned-New-Details.md"

# --------------------------------------------------------------------------
# Detail domains: the isolation contract between modules.
# --------------------------------------------------------------------------
DOMAINS = (
    "identity",
    "age",
    "country_ethnicity",
    "body",
    "face",
    "hair",
    "anatomy",
    "skin",
    "archetype",
    "clothing",
    "pose",
    "limbs",
    "gaze_expression",
    "location",
    "background",
    "furniture_props",
    "scene_lighting",
    "practice",
    "toy_object_food",
    "interaction",
    "medium",
    "capture",
    "aspect_ratio",
    "camera_lens",
    "color_grade",
    "quality",
)

MODULES = {
    "character": {
        "label_en": "Character",
        "label_de": "Character",
        "purpose": "who the person is: identity reference, age, country/"
        "ethnicity, body, face, hair, anatomy, skin, archetype, "
        "clothing style; fills Slider Character Editor + tags",
        "allowed_domains": (
            "identity",
            "age",
            "country_ethnicity",
            "body",
            "face",
            "hair",
            "anatomy",
            "skin",
            "archetype",
            "clothing",
        ),
        "forbidden_domains": (
            "pose",
            "limbs",
            "location",
            "background",
            "furniture_props",
            "scene_lighting",
            "practice",
            "toy_object_food",
            "interaction",
            "medium",
            "capture",
            "aspect_ratio",
            "camera_lens",
            "color_grade",
        ),
        "inputs": (
            "image_import",
            "name_search",
            "tag_click",
            "tag_search",
            "prompt_prefill",
        ),
        "preset_kind": "character preset, sorted real vs animated",
        "slider_groups": (
            "body_proportions",
            "face",
            "hair",
            "anatomy_details",
            "colour_per_part",
            "body_fat_distribution",
            "youth_skin",
            "skin_hair",
            "body_hair_zones",
        ),
        "checkbox_groups": (
            "archetype",
            "country_ethnicity",
            "age_expansion",
            "body",
            "anatomy",
            "genital_state",
            "hair",
            "face",
            "accessory",
            "clothing",
            "bdsm",
        ),
        "example": "name 'Mia Khalifa' + example photos, or tags "
        "'ebony singer 90s like Aaliyah'",
    },
    "pose": {
        "label_en": "Pose",
        "label_de": "Pose",
        "purpose": "how the body is positioned, taken from pose example "
        "images; identity/body/location of the model in the "
        "pose image are ignored",
        "allowed_domains": ("pose", "limbs", "gaze_expression"),
        "forbidden_domains": (
            "identity",
            "age",
            "country_ethnicity",
            "body",
            "face",
            "hair",
            "anatomy",
            "skin",
            "archetype",
            "location",
            "background",
            "practice",
            "medium",
            "capture",
            "aspect_ratio",
        ),
        "inputs": (
            "image_import",
            "name_search",
            "tag_click",
            "tag_search",
            "prompt_prefill",
        ),
        "preset_kind": "pose preset",
        "slider_groups": (
            "pose_intensity",
            "arch",
            "leg_spread",
            "arm_angle",
            "head_tilt",
            "torso_twist",
        ),
        "checkbox_groups": (
            "solo_position",
            "pose_action",
            "orientation",
            "gaze",
            "expression",
        ),
        "example": "pose image kneeling / bend over / doggy / standing / POV",
    },
    "location_scene": {
        "label_en": "Location / Scene",
        "label_de": "Location / Szene",
        "purpose": "where it happens: place, background, furniture, props, "
        "scene lighting; a person visible in the scene image "
        "contributes nothing to character sliders or tags",
        "allowed_domains": (
            "location",
            "background",
            "furniture_props",
            "scene_lighting",
        ),
        "forbidden_domains": (
            "identity",
            "age",
            "country_ethnicity",
            "body",
            "face",
            "hair",
            "anatomy",
            "skin",
            "archetype",
            "clothing",
            "pose",
            "practice",
            "medium",
            "capture",
            "aspect_ratio",
        ),
        "inputs": (
            "image_import",
            "name_search",
            "tag_click",
            "tag_search",
            "prompt_prefill",
        ),
        "preset_kind": "scene preset (24 location + 20 lighting presets, "
        "example-image gallery selectable)",
        "slider_groups": (
            "scene_clutter",
            "scene_brightness",
            "background_depth",
            "prop_density",
        ),
        "checkbox_groups": ("location", "lighting", "background", "props"),
        "example": "scene image garage / bedroom / beach / dungeon; model "
        "in it may be black, blonde or anything - ignored here",
    },
    "practice": {
        "label_en": "Practice",
        "label_de": "Practice",
        "purpose": "what is done: solo practice, toy/object/food use, "
        "interaction, BDSM practice; who/where/how it was "
        "photographed are ignored",
        "allowed_domains": ("practice", "toy_object_food", "interaction"),
        "forbidden_domains": (
            "identity",
            "age",
            "country_ethnicity",
            "body",
            "face",
            "hair",
            "skin",
            "location",
            "background",
            "medium",
            "capture",
            "aspect_ratio",
        ),
        "inputs": (
            "image_import",
            "name_search",
            "tag_click",
            "tag_search",
            "prompt_prefill",
        ),
        "preset_kind": "practice preset",
        "slider_groups": ("practice_intensity", "bdsm_intensity"),
        "checkbox_groups": ("solo_practice", "toy", "object", "food", "bdsm"),
        "example": "fingering / rubbing / fisting / dildo / hairbrush / "
        "cucumber / BDSM roleplay",
    },
    "artstyle": {
        "label_en": "Artstyle / Capture",
        "label_de": "Art style / shot",
        "purpose": "how it looks and was captured: realistic/animation/"
        "manga medium, amateur vs studio, phone portrait "
        "vertical, widescreen video, lens, colour grade",
        "allowed_domains": (
            "medium",
            "capture",
            "aspect_ratio",
            "camera_lens",
            "color_grade",
            "quality",
        ),
        "forbidden_domains": (
            "identity",
            "age",
            "country_ethnicity",
            "body",
            "face",
            "hair",
            "anatomy",
            "skin",
            "pose",
            "location",
            "background",
            "practice",
        ),
        "inputs": (
            "image_import",
            "name_search",
            "tag_click",
            "tag_search",
            "prompt_prefill",
        ),
        "preset_kind": "artstyle preset",
        "slider_groups": (
            "amateur_vs_studio",
            "grain",
            "sharpness",
            "color_saturation",
            "flash_intensity",
        ),
        "checkbox_groups": ("medium", "capture", "aspect_ratio", "camera", "quality"),
        "example": "amateur phone portrait 9:16, studio flash, widescreen "
        "video 16:9, manga, animation, realistic",
    },
}

# Known core lists per module (excerpt registry; full catalogs live in the
# slider/tag modules). The AI reads these first and rates findings against
# them; anything not listed becomes a new-detail candidate, never an edit.
KNOWN_DETAILS = {
    "character": {
        "identity": ("named_character", "lora_character"),
        "age": ("teen_18", "college_teen_18_22", "milf_35", "granny_50"),
        "country_ethnicity": (
            "turkish",
            "ebony",
            "arab",
            "japanese",
            "latina",
            "european",
            "african",
        ),
        "body": (
            "thick",
            "slim",
            "petite",
            "bbw",
            "athletic",
            "curvy",
            "breast_size",
            "butt_size",
            "height",
            "waist",
            "hips",
        ),
        "face": (
            "doe_eyes",
            "double_chin",
            "dimples",
            "blushed_cheeks",
            "jawline",
            "cheekbones",
            "eyelash_length",
        ),
        "hair": (
            "long_hair",
            "pigtails",
            "ponytail",
            "braids",
            "brunette",
            "blonde",
            "two_tone_hair",
            "hair_length",
        ),
        "anatomy": (
            "mons_pubis",
            "labia_majora",
            "labia_minora",
            "meat_curtains",
            "clit_size",
            "cameltoe",
            "innie",
            "outie",
            "areola_size",
        ),
        "skin": (
            "freckles",
            "cellulite",
            "stretch_marks",
            "acne",
            "skin_tone",
            "body_hair_zones",
            "peach_fuzz",
        ),
        "archetype": (
            "singer",
            "90s",
            "bimbo",
            "goth",
            "nerd",
            "tomboy",
            "cheerleader",
            "maid",
            "nurse",
            "high_class_escort",
            "prostitute",
            "stripper",
            "e_girl",
        ),
        "clothing": (
            "dental_braces",
            "nose_piercing",
            "choker",
            "heels",
            "latex",
            "fishnet",
        ),
    },
    "pose": {
        "pose": (
            "kneeling",
            "standing",
            "bend_over",
            "doggy",
            "sitting",
            "lying",
            "squatting",
            "all_fours",
            "spread_legs",
        ),
        "limbs": (
            "arms_up",
            "hands_on_hips",
            "legs_crossed",
            "one_leg_up",
            "back_arch",
        ),
        "gaze_expression": (
            "pov",
            "looking_at_camera",
            "voyeur",
            "looking_away",
            "smile",
            "ahegao",
        ),
    },
    "location_scene": {
        "location": (
            "garage",
            "bedroom",
            "bathroom",
            "kitchen",
            "office",
            "beach",
            "pool",
            "forest",
            "dungeon",
            "castle",
            "spaceship",
            "sauna",
            "gym",
            "library",
            "car",
            "hospital",
            "classroom",
            "living_room",
            "desert",
            "rooftop",
            "street_night",
            "concrete",
            "hell",
            "heaven",
        ),
        "background": ("plain_wall", "window", "mirror", "bed", "sofa"),
        "furniture_props": ("bed", "chair", "table", "shower", "bathtub"),
        "scene_lighting": (
            "studio_light",
            "camera_flash",
            "sunlight",
            "moonlight",
            "neon",
            "candlelight",
            "red_light",
            "rim_light",
            "fluorescent",
            "night_vision",
        ),
    },
    "practice": {
        "practice": (
            "fingering",
            "rubbing",
            "fisting",
            "spreading",
            "facesitting",
            "voyeur_practice",
        ),
        "toy_object_food": (
            "dildo",
            "vibrator",
            "butt_plug",
            "speculum",
            "hairbrush",
            "electric_toothbrush",
            "deodorant_bottle",
            "showerhead",
            "pillow",
            "cucumber",
            "banana",
            "carrot",
            "zucchini",
        ),
        "interaction": (
            "bdsm_roleplay",
            "bondage",
            "handcuffs",
            "collar",
            "blindfold",
            "gag",
            "spanking",
        ),
    },
    "artstyle": {
        "medium": ("realistic", "animation", "manga", "hentai_adult", "bdsm_adult"),
        "capture": (
            "amateur",
            "studio",
            "phone_photo",
            "webcam",
            "professional_camera",
            "film_grain",
        ),
        "aspect_ratio": (
            "portrait_9_16",
            "portrait_3_4",
            "square_1_1",
            "widescreen_16_9",
            "cinematic_21_9",
        ),
        "camera_lens": ("wide_angle", "telephoto", "fisheye", "pov_camera"),
        "color_grade": ("warm", "cold", "high_contrast", "muted", "saturated"),
        "quality": ("sharp", "soft_focus", "grainy", "clean"),
    },
}

ARTSTYLE_PRESETS = {
    "amateur_phone_portrait": {
        "capture": "amateur phone photo",
        "aspect_ratio": "9:16 vertical",
        "width": 832,
        "height": 1472,
        "notes": "portrait phone, flash optional, slight grain, imperfect framing",
    },
    "amateur_widescreen_video": {
        "capture": "amateur video still",
        "aspect_ratio": "16:9 widescreen",
        "width": 1472,
        "height": 832,
        "notes": "video frame, motion feel",
    },
    "studio_portrait": {
        "capture": "studio",
        "aspect_ratio": "3:4",
        "width": 1024,
        "height": 1536,
        "notes": "studio light, clean background",
    },
    "studio_widescreen": {
        "capture": "studio",
        "aspect_ratio": "16:9",
        "width": 1536,
        "height": 864,
        "notes": "widescreen video / banner",
    },
    "manga_page": {"medium": "manga (not adult)", "aspect_ratio": "3:4"},
    "animation_frame": {"medium": "animation (not adult)", "aspect_ratio": "16:9"},
}

# Prompt keyword routing: each keyword belongs to exactly one module, so a
# prompt prefill can never leak a location trait into the character.
PROMPT_KEYWORDS = {
    "character": (
        "ebony",
        "turkish",
        "arab",
        "japanese",
        "latina",
        "singer",
        "90s",
        "teen",
        "college teen",
        "milf",
        "granny",
        "thick",
        "slim",
        "petite",
        "bbw",
        "athletic",
        "curvy",
        "bimbo",
        "goth",
        "nerd",
        "tomboy",
        "cheerleader",
        "maid",
        "nurse",
        "stripper",
        "long hair",
        "pigtails",
        "brunette",
        "blonde",
        "freckles",
        "dental braces",
        "nose piercing",
        "doe eyes",
        "double chin",
        "dimples",
        "blushed cheeks",
    ),
    "pose": (
        "kneeling",
        "standing",
        "bend over",
        "doggy",
        "sitting",
        "lying",
        "squatting",
        "all fours",
        "spread legs",
        "arms up",
        "pov",
        "looking at camera",
        "voyeur",
        "back arch",
    ),
    "location_scene": (
        "garage",
        "bedroom",
        "bathroom",
        "kitchen",
        "office",
        "beach",
        "pool",
        "forest",
        "dungeon",
        "castle",
        "spaceship",
        "sauna",
        "gym",
        "library",
        "car",
        "hospital",
        "classroom",
        "living room",
        "desert",
        "rooftop",
        "studio light",
        "camera flash",
        "sunlight",
        "moonlight",
        "neon",
        "candlelight",
        "red light",
        "rim light",
    ),
    "practice": (
        "fingering",
        "rubbing",
        "fisting",
        "dildo",
        "vibrator",
        "butt plug",
        "speculum",
        "hairbrush",
        "toothbrush",
        "deodorant",
        "showerhead",
        "pillow",
        "cucumber",
        "banana",
        "carrot",
        "bdsm",
        "bondage",
        "handcuffs",
        "collar",
        "blindfold",
        "gag",
    ),
    "artstyle": (
        "amateur",
        "studio",
        "phone photo",
        "handy",
        "portrait",
        "portrait orientation",
        "vertical",
        "widescreen",
        "video",
        "manga",
        "animation",
        "realistic",
        "film grain",
        "webcam",
        "fisheye",
        "wide angle",
    ),
}


@dataclass
class DetailFinding:
    """One detail the AI found, with strength and provenance."""

    module: str
    domain: str
    key: str
    strength: float = 15.0  # slider strength 0-30 (animated -10..50)
    confidence: float = 0.5  # 0..1
    source: str = "image"  # image|name|tag|prompt|vault|lora|memory|internet
    evidence: str = ""


@dataclass
class LearnedDetail:
    """A missing detail, stored forever under 'new details' only.

    It never edits the core lists. Status starts as candidate (quarantine);
    promotion to approved needs a repeat finding or user confirmation, and
    a broken entry is disabled, not deleted, so nothing can break.
    """

    module: str
    domain: str
    key: str
    first_seen_source: str
    evidence: str = ""
    confidence: float = 0.5
    seen_count: int = 1
    status: str = "candidate"  # candidate|approved|disabled
    stored_in: str = NEW_DETAILS_FILE


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", text.strip().lower()).strip("_")


def evaluate_findings(module: str, findings: list[DetailFinding]) -> dict:
    """Rate findings against the known lists of exactly one module.

    Known details are accepted with their strength. Unknown details in an
    allowed domain become new-detail candidates. Findings from forbidden
    domains are rejected as cross-module contamination (e.g. skin/ethnicity
    found in a location image never reaches the character module).
    """
    spec = MODULES[module]
    known = KNOWN_DETAILS[module]
    accepted, new_candidates, rejected = [], [], []
    for f in findings:
        entry = asdict(f)
        if (
            f.domain in spec["forbidden_domains"]
            or f.domain not in spec["allowed_domains"]
        ):
            entry["reason"] = (
                f"domain '{f.domain}' is forbidden in "
                f"module '{module}'; cross-module "
                f"contamination prevented"
            )
            rejected.append(entry)
        elif f.key in known.get(f.domain, ()):
            entry["status"] = "known"
            accepted.append(entry)
        else:
            entry["status"] = "new_detail_candidate"
            entry["stored_in"] = NEW_DETAILS_FILE
            new_candidates.append(entry)
    return {
        "module": module,
        "accepted": accepted,
        "new_detail_candidates": new_candidates,
        "rejected_cross_module": rejected,
        "core_lists_modified": False,
    }


class LearnedDetailRegistry:
    """Append-only 'new details' store, separate from the core lists."""

    def __init__(self) -> None:
        self.entries: dict[tuple[str, str, str], LearnedDetail] = {}

    def add(self, finding: DetailFinding) -> dict:
        spec = MODULES[finding.module]
        if finding.domain not in spec["allowed_domains"]:
            return {"stored": False, "reason": "forbidden domain for this module"}
        key = (finding.module, finding.domain, _slug(finding.key))
        if not key[2] or not (0.0 <= finding.confidence <= 1.0):
            return {
                "stored": False,
                "reason": "invalid key/confidence, quarantined, core untouched",
            }
        if key in self.entries:
            e = self.entries[key]
            e.seen_count += 1
            e.confidence = max(e.confidence, finding.confidence)
            if e.seen_count >= 2 and e.status == "candidate":
                e.status = "approved"  # repeat finding promotes it
            return {
                "stored": True,
                "entry": asdict(e),
                "promoted_by_repeat": e.status == "approved",
            }
        e = LearnedDetail(
            module=finding.module,
            domain=finding.domain,
            key=key[2],
            first_seen_source=finding.source,
            evidence=finding.evidence,
            confidence=finding.confidence,
        )
        self.entries[key] = e
        return {"stored": True, "entry": asdict(e), "promoted_by_repeat": False}

    def disable(self, module: str, domain: str, key: str) -> dict:
        """Broken addition: disable it, never delete, core stays intact."""
        e = self.entries.get((module, domain, _slug(key)))
        if e is None:
            return {"disabled": False, "reason": "not found"}
        e.status = "disabled"
        return {"disabled": True, "entry": asdict(e), "core_lists_modified": False}

    def save_plan(self) -> dict:
        return {
            "file": NEW_DETAILS_FILE,
            "obsidian_note": NEW_DETAILS_OBSIDIAN,
            "entries": [asdict(e) for e in self.entries.values()],
            "rule": "append-only, separate from core lists, candidate "
            "quarantine first, promotion by repeat finding or "
            "user confirmation, broken entries disabled only",
        }


def prompt_prefill(prompt: str) -> dict:
    """User fills only the prompt and clicks 'Prefill tags'.

    Keywords route to exactly one module each; tags/checkboxes are clicked
    per module independently. Nothing leaks between modules.
    """
    text = " " + prompt.lower() + " "
    result = {}
    for module, keywords in PROMPT_KEYWORDS.items():
        clicked = [k for k in keywords if k in text]
        result[module] = {
            "clicked_tags": clicked,
            "checkboxes_checked": [_slug(k) for k in clicked],
            "source": "original_prompt",
        }
    return {
        "prompt": prompt,
        "modules": result,
        "rule": "each keyword belongs to one module only; location/"
        "pose traits never click character checkboxes",
    }


def merge_inputs(previous: dict, clicked_tags: list[str], current: dict) -> dict:
    """Combine everything before + user clicks + current input.

    Precedence: current explicit input > user-clicked tags > prompt
    prefill > image estimate > search result. Conflicts are reported,
    never silently overwritten.
    """
    merged, conflicts = {}, []
    for layer_name, layer in (
        ("previous", previous),
        ("clicked", {t: True for t in clicked_tags}),
        ("current", current),
    ):
        for key, value in layer.items():
            if key in merged and merged[key] != value:
                conflicts.append(
                    {
                        "key": key,
                        "kept_layer": layer_name,
                        "old": merged[key],
                        "new": value,
                    }
                )
            merged[key] = value
    return {
        "merged": merged,
        "conflicts": conflicts,
        "precedence": "current > clicked tags > prompt prefill > "
        "image estimate > search",
    }


def module_plan(
    module: str,
    name: str = "",
    tags: str = "",
    images: tuple[str, ...] = (),
    prompt: str = "",
    previous: dict | None = None,
) -> dict:
    """Dry-run plan for one independent module (character/pose/...)."""
    spec = MODULES[module]
    return {
        "module": module,
        "label_de": spec["label_de"],
        "purpose": spec["purpose"],
        "independent": True,
        "inputs": {
            "name_search": name or None,
            "tag_search": tags or None,
            "image_import": list(images),
            "prompt_prefill": prompt or None,
            "previous_state": previous or {},
        },
        "search_order": [
            s
            for s in SEARCH_ORDER
            if module == "character" or s != "installed_lora_characters"
        ],
        "vision_models": VISION_MODELS,
        "ai_evaluation": "read known lists first, rate every found detail "
        "with strength 0-30 and confidence, prefill "
        "sliders/tags/checkboxes, fine-tuning optional",
        "allowed_domains": list(spec["allowed_domains"]),
        "forbidden_domains": list(spec["forbidden_domains"]),
        "isolation_rule": "findings outside allowed domains are rejected; "
        "e.g. a black model in a location image fills "
        "only the location, never character skin/"
        "ethnicity sliders or tags; same for pose",
        "new_details": "missing details stored forever under "
        f"{NEW_DETAILS_FILE} as candidates, core lists "
        "never edited, broken entries disabled only",
        "preset": spec["preset_kind"],
        "save_preset": f"character-presets/{module}/<name>.json + Obsidian "
        "note, old versions never deleted",
        "seed": SEED_DEFAULT,
        "obsidian_required": OBSIDIAN_REQUIRED,
        "paid_civitai_ids_excluded": list(PAID_CIVITAI_IDS_EXCLUDED),
        "dry_run": True,
        "execution": "confirmed Suite action behind GPU lock only",
    }


def combined_character_plan(
    name: str = "",
    tags: str = "",
    images: tuple[str, ...] = (),
    prompt: str = "",
    clicked_tags: tuple[str, ...] = (),
    previous: dict | None = None,
) -> dict:
    """Slider Character Editor: name + tag search + image import combined,
    filled from everything before plus the current input."""
    prefill = prompt_prefill(prompt) if prompt else None
    merged = merge_inputs(
        previous or {},
        list(clicked_tags),
        {"name": name, "tags": tags, "images": list(images)},
    )
    plan = module_plan("character", name, tags, images, prompt, previous)
    plan["prompt_prefill_result"] = prefill
    plan["merged_inputs"] = merged
    plan["flow"] = (
        "prompt -> Prefill tags clicks checkboxes -> user "
        "clicks more tags -> Slider Character Editor -> tag "
        "search + name search + image import combined -> "
        "sliders/checkboxes prefilled -> optional fine-tune "
        "-> Save preset (real vs animated)"
    )
    return plan


def scene_preset_plan(name: str, images: tuple[str, ...] = (), tags: str = "") -> dict:
    plan = module_plan("location_scene", name, tags, images)
    plan["scene_presets"] = {
        "locations": list(KNOWN_DETAILS["location_scene"]["location"]),
        "lighting": list(KNOWN_DETAILS["location_scene"]["scene_lighting"]),
        "example_gallery": "preset-examples/locations|lighting, "
        "selectable by image, seed 42",
        "person_in_scene_image": "ignored for character; only location, "
        "background, furniture, lighting taken",
    }
    return plan


def actions() -> list[dict]:
    out = []
    for module in MODULES:
        for verb, safety in (
            ("import_images", "confirm"),
            ("name_search", "read"),
            ("tag_search", "read"),
            ("prompt_prefill", "read"),
            ("evaluate_details", "confirm"),
            ("save_preset", "confirm"),
            ("learn_new_details", "confirm"),
        ):
            out.append(
                {
                    "id": f"prefill.{module}.{verb}",
                    "module": module,
                    "safety": safety,
                    "surfaces": ["ui", "cli", "mcp", "api"],
                }
            )
    return out


def self_test() -> dict:
    checks = []

    def check(name: str, cond: bool) -> None:
        checks.append({"name": name, "passed": bool(cond)})

    check(
        "five independent modules",
        set(MODULES) == {"character", "pose", "location_scene", "practice", "artstyle"},
    )
    # Location image with a black model: only location accepted.
    loc = evaluate_findings(
        "location_scene",
        [
            DetailFinding("location_scene", "location", "garage", 25, 0.9),
            DetailFinding(
                "location_scene",
                "country_ethnicity",
                "ebony",
                28,
                0.95,
                evidence="black model in scene image",
            ),
            DetailFinding("location_scene", "skin", "skin_tone", 26, 0.9),
        ],
    )
    check("location accepts garage", len(loc["accepted"]) == 1)
    check(
        "location rejects model ethnicity/skin", len(loc["rejected_cross_module"]) == 2
    )
    check("core lists never modified", loc["core_lists_modified"] is False)
    # Pose image: pose accepted, hair/identity rejected.
    pose = evaluate_findings(
        "pose",
        [
            DetailFinding("pose", "pose", "kneeling", 24, 0.9),
            DetailFinding("pose", "hair", "long_hair", 20, 0.9),
            DetailFinding("pose", "identity", "named_character", 20, 0.9),
        ],
    )
    check(
        "pose isolated",
        len(pose["accepted"]) == 1 and len(pose["rejected_cross_module"]) == 2,
    )
    # Character: known + new detail candidate.
    char = evaluate_findings(
        "character",
        [
            DetailFinding("character", "archetype", "singer", 22, 0.9),
            DetailFinding(
                "character", "archetype", "jazz_club_diva", 18, 0.7, source="image"
            ),
            DetailFinding("character", "location", "garage", 20, 0.9),
        ],
    )
    check("character known accepted", len(char["accepted"]) == 1)
    check(
        "missing detail becomes new candidate", len(char["new_detail_candidates"]) == 1
    )
    check("character rejects location", len(char["rejected_cross_module"]) == 1)
    # Learned registry: quarantine, repeat promotion, disable not delete.
    reg = LearnedDetailRegistry()
    r1 = reg.add(
        DetailFinding(
            "character", "archetype", "jazz_club_diva", 18, 0.7, source="image"
        )
    )
    check(
        "new detail candidate quarantined",
        r1["entry"]["status"] == "candidate"
        and r1["entry"]["stored_in"] == NEW_DETAILS_FILE,
    )
    r2 = reg.add(
        DetailFinding("character", "archetype", "jazz_club_diva", 19, 0.8, source="tag")
    )
    check("repeat finding promotes", r2["entry"]["status"] == "approved")
    r3 = reg.disable("character", "archetype", "jazz_club_diva")
    check(
        "broken detail disabled, core intact",
        r3["disabled"] and r3["core_lists_modified"] is False,
    )
    check(
        "forbidden domain not stored",
        reg.add(DetailFinding("location_scene", "skin", "skin_tone"))["stored"]
        is False,
    )
    # Prompt prefill routing without leakage.
    pre = prompt_prefill(
        "ebony singer 90s kneeling in a garage, amateur phone photo portrait, fingering"
    )
    check(
        "prompt character tags", "ebony" in pre["modules"]["character"]["clicked_tags"]
    )
    check(
        "prompt pose separate",
        "kneeling" in pre["modules"]["pose"]["clicked_tags"]
        and "kneeling" not in pre["modules"]["character"]["clicked_tags"],
    )
    check(
        "prompt location separate",
        "garage" in pre["modules"]["location_scene"]["clicked_tags"]
        and "garage" not in pre["modules"]["character"]["clicked_tags"],
    )
    check(
        "prompt artstyle amateur phone vertical",
        "amateur" in pre["modules"]["artstyle"]["clicked_tags"]
        and "portrait" in pre["modules"]["artstyle"]["clicked_tags"],
    )
    check(
        "prompt practice separate",
        "fingering" in pre["modules"]["practice"]["clicked_tags"],
    )
    # Merge precedence + conflict report.
    m = merge_inputs({"hair": "blonde"}, ["thick"], {"hair": "brunette"})
    check(
        "merge current wins, conflict reported",
        m["merged"]["hair"] == "brunette"
        and len(m["conflicts"]) == 1
        and m["merged"]["thick"] is True,
    )
    # Artstyle presets.
    check(
        "phone portrait 9:16",
        ARTSTYLE_PRESETS["amateur_phone_portrait"]["aspect_ratio"].startswith("9:16"),
    )
    check(
        "widescreen video 16:9",
        ARTSTYLE_PRESETS["amateur_widescreen_video"]["aspect_ratio"].startswith("16:9"),
    )
    # Combined character + scene plans.
    comb = combined_character_plan(
        name="Aaliyah",
        tags="ebony singer 90s",
        images=("ref1.jpg", "ref2.jpg"),
        prompt="ebony singer 90s",
        clicked_tags=("thick",),
        previous={"hair_length": 24},
    )
    check(
        "combined character plan dry-run seed42",
        comb["dry_run"]
        and comb["seed"] == 42
        and comb["merged_inputs"]["merged"]["thick"] is True,
    )
    scene = scene_preset_plan("garage night", images=("scene.jpg",))
    check(
        "scene preset ignores person",
        "ignored for character" in scene["scene_presets"]["person_in_scene_image"],
    )
    check(
        "actions parity 5 modules x 7",
        len(actions()) == 35
        and all(a["surfaces"] == ["ui", "cli", "mcp", "api"] for a in actions()),
    )
    passed = sum(1 for c in checks if c["passed"])
    return {
        "passed": passed,
        "total": len(checks),
        "checks": checks,
        "all_passed": passed == len(checks),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("modules")
    sub.add_parser("self-test")
    p_plan = sub.add_parser("plan")
    p_plan.add_argument("module", choices=sorted(MODULES))
    p_plan.add_argument("--name", default="")
    p_plan.add_argument("--tags", default="")
    p_plan.add_argument("--images", nargs="*", default=[])
    p_plan.add_argument("--prompt", default="")
    p_pre = sub.add_parser("prompt-prefill")
    p_pre.add_argument("prompt")
    p_comb = sub.add_parser("combined-character")
    p_comb.add_argument("--name", default="")
    p_comb.add_argument("--tags", default="")
    p_comb.add_argument("--images", nargs="*", default=[])
    p_comb.add_argument("--prompt", default="")
    args = parser.parse_args()

    if args.cmd == "modules":
        out = {
            k: {
                "label_de": v["label_de"],
                "purpose": v["purpose"],
                "preset": v["preset_kind"],
            }
            for k, v in MODULES.items()
        }
    elif args.cmd == "self-test":
        out = self_test()
    elif args.cmd == "plan":
        out = module_plan(
            args.module, args.name, args.tags, tuple(args.images), args.prompt
        )
    elif args.cmd == "prompt-prefill":
        out = prompt_prefill(args.prompt)
    else:
        out = combined_character_plan(
            args.name, args.tags, tuple(args.images), args.prompt
        )
    print(json.dumps(out, indent=2, ensure_ascii=False))
    return 0 if out.get("all_passed", True) else 1


if __name__ == "__main__":
    raise SystemExit(main())
