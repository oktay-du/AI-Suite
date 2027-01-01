"""Face sliders for Slider Character Editor.

English source language. Static registry/planning module only:
no GPU work, no downloads, no deletion, no program start.
Seed 42 default, Obsidian mandatory, Real vs Animated preset axis.
Real sliders 0-30 mapped to 15 steps; Animated -10 to 50 extreme.

Face fat, double chin and cheeks are individual sliders, independent
of overall body weight: a slim character can have soft cheeks, and a
fuller character can keep a sharp jawline. Angular / striking bone
structure (markant, kantig) is separate from face fat.
"""

from __future__ import annotations

import argparse
import json
from dataclasses import dataclass

SEED_DEFAULT = 42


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


SLIDERS = (
    # Face fat / double chin / cheeks (Baeckchen), independent of body weight
    Slider(
        "face_fat",
        "Face fat",
        "Gesichtsfett",
        "lean defined face, no face fat",
        "soft natural face fullness",
        "round chubby face, full face fat",
        "exaggerated round chubby anime face",
        "face_fat",
    ),
    Slider(
        "double_chin",
        "Double chin",
        "Doppelkinn",
        "no double chin, clean jaw-neck line",
        "slight softness under the chin",
        "clear double chin",
        "exaggerated stacked double chin",
        "face_fat",
    ),
    Slider(
        "under_chin_fat",
        "Under-chin fat",
        "Fett unter dem Kinn",
        "tight under-chin area",
        "soft under-chin fullness",
        "heavy under-chin fat pad",
        "exaggerated under-chin fat",
        "face_fat",
    ),
    Slider(
        "cheek_fullness",
        "Cheek fullness (Baeckchen)",
        "Bäckchen-Fülle",
        "flat cheeks, hollow cheek area",
        "soft rounded cheeks (Baeckchen)",
        "full plump chubby cheeks",
        "huge exaggerated plump anime cheeks",
        "face_fat",
    ),
    Slider(
        "cheek_roundness",
        "Cheek roundness",
        "Wangen-Rundheit",
        "flat straight cheeks",
        "gently rounded cheeks",
        "very round apple cheeks",
        "perfectly round exaggerated cheeks",
        "face_fat",
    ),
    Slider(
        "apple_cheeks",
        "Apple cheeks when smiling",
        "Apfelbäckchen beim Lächeln",
        "no apple cheeks",
        "natural apple cheeks when smiling",
        "pronounced raised apple cheeks",
        "exaggerated raised anime apple cheeks",
        "face_fat",
    ),
    Slider(
        "jaw_fat",
        "Jaw fat / jowls",
        "Kieferfett / Hängebäckchen",
        "clean jaw, no jowls",
        "soft jaw fullness",
        "heavy jowls along the jaw",
        "exaggerated hanging jowls",
        "face_fat",
    ),
    Slider(
        "neck_fat",
        "Neck fat",
        "Halsfett",
        "slim defined neck",
        "soft neck fullness",
        "thick neck, neck folds",
        "exaggerated thick neck",
        "face_fat",
    ),
    Slider(
        "neck_length",
        "Neck length",
        "Halslänge",
        "short neck",
        "natural neck length",
        "long elegant neck",
        "exaggerated long swan neck",
        "face_fat",
    ),
    Slider(
        "face_roundness",
        "Face roundness",
        "Gesichts-Rundheit",
        "long narrow face shape",
        "balanced oval face",
        "round full-moon face",
        "perfectly round exaggerated face",
        "face_fat",
    ),
    Slider(
        "baby_face",
        "Baby face",
        "Babyface",
        "mature defined face",
        "youthful soft face",
        "strong baby face, very soft youthful features",
        "extreme baby-faced anime look",
        "face_fat",
    ),
    # Bone structure: striking / angular (markant, kantig)
    Slider(
        "face_angularity",
        "Face angularity (kantig)",
        "Gesicht kantig",
        "soft round face, no hard angles",
        "defined feminine bone structure",
        "very angular striking face, hard planes",
        "extremely sharp angular anime face",
        "bone_structure",
    ),
    Slider(
        "face_strikingness",
        "Striking features (markant)",
        "Markante Gesichtszüge",
        "soft plain features",
        "distinctive features",
        "very striking memorable bone structure",
        "exaggerated striking supermodel bone structure",
        "bone_structure",
    ),
    Slider(
        "jawline_sharpness",
        "Jawline sharpness",
        "Jawline-Schärfe",
        "soft undefined jawline",
        "defined clean jawline",
        "razor-sharp sculpted jawline",
        "impossibly sharp anime jawline",
        "bone_structure",
    ),
    Slider(
        "jaw_width",
        "Jaw width",
        "Kieferbreite",
        "narrow delicate jaw",
        "balanced jaw width",
        "wide strong square jaw",
        "exaggerated wide square jaw",
        "bone_structure",
    ),
    Slider(
        "jaw_angle",
        "Jaw angle definition",
        "Kieferwinkel",
        "rounded soft jaw angle",
        "defined jaw angle",
        "sharp angular jaw corners",
        "extremely pointed jaw corners",
        "bone_structure",
    ),
    Slider(
        "chin_projection",
        "Chin projection",
        "Kinn-Hervorstehen",
        "recessed weak chin",
        "balanced chin projection",
        "strong projecting chin",
        "exaggerated projecting chin",
        "bone_structure",
    ),
    Slider(
        "chin_pointiness",
        "Chin pointiness",
        "Kinn spitz vs rund",
        "round soft chin",
        "gently pointed chin",
        "sharp pointed chin",
        "very sharp V-shaped anime chin",
        "bone_structure",
    ),
    Slider(
        "chin_width",
        "Chin width",
        "Kinnbreite",
        "narrow pointed chin",
        "balanced chin width",
        "wide square chin",
        "exaggerated square chin",
        "bone_structure",
    ),
    Slider(
        "cheekbone_height",
        "Cheekbone height",
        "Wangenknochen-Höhe",
        "low cheekbones",
        "natural cheekbone height",
        "high prominent cheekbones",
        "extremely high exaggerated cheekbones",
        "bone_structure",
    ),
    Slider(
        "cheekbone_prominence",
        "Cheekbone prominence",
        "Wangenknochen-Ausprägung",
        "flat cheekbones, hidden bone",
        "defined cheekbones",
        "very prominent sculpted cheekbones",
        "exaggerated protruding cheekbones",
        "bone_structure",
    ),
    Slider(
        "cheek_hollowness",
        "Cheek hollowness",
        "Wangen-Hohlheit",
        "full cheeks, no hollow",
        "slight cheek hollow under cheekbones",
        "deep hollow cheeks, gaunt model look",
        "extremely gaunt hollow anime cheeks",
        "bone_structure",
    ),
    Slider(
        "temple_definition",
        "Temple definition",
        "Schläfen-Definition",
        "soft full temples",
        "defined temples",
        "hollow sculpted temples",
        "exaggerated hollow temples",
        "bone_structure",
    ),
    Slider(
        "brow_ridge",
        "Brow ridge",
        "Augenbrauenknochen",
        "smooth soft brow area",
        "defined brow ridge",
        "strong prominent brow ridge",
        "exaggerated heavy brow ridge",
        "bone_structure",
    ),
    Slider(
        "forehead_height",
        "Forehead height",
        "Stirnhöhe",
        "low small forehead",
        "balanced forehead",
        "high large forehead",
        "exaggerated huge anime forehead",
        "bone_structure",
    ),
    Slider(
        "forehead_roundness",
        "Forehead roundness",
        "Stirn-Rundheit",
        "flat forehead",
        "gently rounded forehead",
        "round domed forehead",
        "exaggerated domed forehead",
        "bone_structure",
    ),
    Slider(
        "face_length",
        "Face length",
        "Gesichtslänge",
        "short compact face",
        "balanced face length",
        "long elongated face",
        "extremely long exaggerated face",
        "bone_structure",
    ),
    Slider(
        "face_width",
        "Face width",
        "Gesichtsbreite",
        "narrow slim face",
        "balanced face width",
        "wide broad face",
        "exaggerated wide face",
        "bone_structure",
    ),
    Slider(
        "midface_length",
        "Midface length",
        "Mittelgesicht-Länge",
        "short compact midface",
        "balanced midface",
        "long midface",
        "exaggerated long midface",
        "bone_structure",
    ),
    Slider(
        "nose_bridge_height",
        "Nose bridge height",
        "Nasenrücken-Höhe",
        "flat low nose bridge",
        "natural nose bridge",
        "high straight nose bridge",
        "exaggerated high anime nose bridge",
        "bone_structure",
    ),
    Slider(
        "nose_width",
        "Nose width",
        "Nasenbreite",
        "very narrow nose",
        "balanced nose width",
        "wide broad nose",
        "exaggerated wide nose",
        "bone_structure",
    ),
    Slider(
        "nose_tip",
        "Nose tip shape",
        "Nasenspitze",
        "round soft nose tip",
        "defined nose tip",
        "sharp pointed upturned nose tip",
        "tiny sharp anime nose tip",
        "bone_structure",
    ),
    Slider(
        "lip_fullness",
        "Lip fullness",
        "Lippenfülle",
        "thin lips",
        "natural full lips",
        "very full plump lips",
        "exaggerated huge plump lips",
        "bone_structure",
    ),
    Slider(
        "eye_size",
        "Eye size",
        "Augengröße",
        "small narrow eyes",
        "natural eye size",
        "large expressive eyes",
        "huge exaggerated anime eyes",
        "bone_structure",
    ),
    Slider(
        "eye_spacing",
        "Eye spacing",
        "Augenabstand",
        "close-set eyes",
        "balanced eye spacing",
        "wide-set eyes",
        "exaggerated wide-set anime eyes",
        "bone_structure",
    ),
    Slider(
        "eyebrow_thickness",
        "Eyebrow thickness",
        "Augenbrauen-Dicke",
        "thin fine eyebrows",
        "natural eyebrows",
        "thick strong eyebrows",
        "exaggerated thick anime eyebrows",
        "bone_structure",
    ),
    Slider(
        "eyebrow_arch",
        "Eyebrow arch",
        "Augenbrauen-Bogen",
        "straight flat eyebrows",
        "gently arched eyebrows",
        "high dramatic eyebrow arch",
        "exaggerated high anime eyebrow arch",
        "bone_structure",
    ),
    # Skin / surface of the face
    Slider(
        "face_skin_smoothness",
        "Face skin smoothness",
        "Gesichtshaut-Glattheit",
        "visible pores and texture",
        "smooth natural skin",
        "flawless porcelain skin",
        "perfect airbrushed anime skin",
        "face_skin",
    ),
    Slider(
        "face_freckles",
        "Face freckles",
        "Sommersprossen Gesicht",
        "no freckles",
        "light freckles across nose and cheeks",
        "dense freckles all over face",
        "exaggerated dense freckle pattern",
        "face_skin",
    ),
    Slider(
        "face_moles",
        "Face moles / beauty marks",
        "Muttermale Gesicht",
        "no moles",
        "one beauty mark",
        "several visible moles",
        "many exaggerated beauty marks",
        "face_skin",
    ),
    Slider(
        "face_redness",
        "Face redness / blush",
        "Gesichtsröte / Blush",
        "no redness, even skin tone",
        "natural blush on cheeks",
        "strong flushed red cheeks",
        "exaggerated full-face anime blush",
        "face_skin",
    ),
    Slider(
        "under_eye_definition",
        "Under-eye definition",
        "Augenringe / Unterlid",
        "smooth under-eye area",
        "slight under-eye shadow",
        "clear eye bags / tired look",
        "exaggerated dark anime eye bags",
        "face_skin",
    ),
    Slider(
        "smile_lines",
        "Smile lines",
        "Lachfalten",
        "no smile lines",
        "soft smile lines",
        "deep nasolabial folds",
        "exaggerated deep folds",
        "face_skin",
    ),
    Slider(
        "face_asymmetry",
        "Face asymmetry",
        "Gesichts-Asymmetrie",
        "perfectly symmetrical face",
        "natural slight asymmetry",
        "clearly asymmetric features",
        "exaggerated asymmetric face",
        "face_skin",
    ),
)

CHECKBOX_GROUPS = {
    "face_fat": (
        "lean face",
        "soft cheeks",
        "Baeckchen",
        "chubby cheeks",
        "round face",
        "baby face",
        "double chin",
        "no double chin",
        "jowls",
        "thick neck",
        "slim neck",
    ),
    "bone_structure": (
        "angular face",
        "kantig",
        "markant",
        "striking features",
        "sharp jawline",
        "soft jawline",
        "square jaw",
        "pointed chin",
        "round chin",
        "high cheekbones",
        "prominent cheekbones",
        "hollow cheeks",
        "gaunt",
        "heart face",
        "oval face",
        "round face",
        "square face",
        "diamond face",
        "long face",
    ),
    "face_features": (
        "large eyes",
        "small eyes",
        "thick eyebrows",
        "thin eyebrows",
        "arched eyebrows",
        "full lips",
        "thin lips",
        "button nose",
        "straight nose",
        "freckles",
        "beauty mark",
        "blush",
        "dimples",
    ),
    "face_lora": (
        "face slider LoRA Krea2",
        "face slider LoRA MOSS",
        "face slider LoRA Wan",
        "jawline LoRA support",
        "cheekbone LoRA support",
        "chubby face LoRA support",
        "angular face LoRA support",
    ),
}

ACTIONS = (
    {
        "id": "slider.face_list",
        "ui": True,
        "cli": True,
        "mcp": True,
        "api": True,
        "safety": "read",
    },
    {
        "id": "slider.face_plan",
        "ui": True,
        "cli": True,
        "mcp": True,
        "api": True,
        "safety": "read",
    },
    {
        "id": "slider.face_apply",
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


def plan(
    values: dict | None = None, animated: bool = False, seed: int = SEED_DEFAULT
) -> dict:
    values = values or {}
    known = {s.key: s for s in SLIDERS}
    unknown = sorted(set(values) - set(known))
    items = []
    for k, v in values.items():
        if k in known:
            s = known[k]
            items.append(
                {
                    "key": k,
                    "value": v,
                    "step15": map_step(v, animated),
                    "prompt": phrase(s, v, animated),
                    "group": s.group,
                }
            )
    return {
        "seed": seed,
        "animated": animated,
        "obsidian_mandatory": True,
        "items": items,
        "unknown": unknown,
        "rules": [
            "face fat, double chin and Baeckchen are individual, independent of overall body weight",
            "angular/striking bone structure (markant, kantig) is separate from face fat",
            "jawline sharpness, jaw width and chin shape are separate sliders",
            "cheekbone height, prominence and cheek hollowness are separate sliders",
            "a slim character can have soft cheeks; a fuller character can keep a sharp jawline",
        ],
    }


def self_test() -> dict:
    keys = {s.key for s in SLIDERS}
    checks = {
        "double_chin_present": "double_chin" in keys,
        "baeckchen_present": "cheek_fullness" in keys,
        "angular_present": "face_angularity" in keys and "face_strikingness" in keys,
        "jawline_present": "jawline_sharpness" in keys,
        "cheekbones_present": "cheekbone_height" in keys
        and "cheekbone_prominence" in keys,
        "face_fat_present": "face_fat" in keys,
        "seed_42": plan()["seed"] == 42,
        "unknown_reported": plan({"nope": 1})["unknown"] == ["nope"],
        "anime_extreme": "anime"
        in plan({"cheek_fullness": 45}, animated=True)["items"][0]["prompt"],
        "actions_parity": all(
            a["ui"] and a["cli"] and a["mcp"] and a["api"] for a in ACTIONS
        ),
    }
    return {"ok": all(checks.values()), "checks": checks, "sliders": len(SLIDERS)}


def main() -> None:
    ap = argparse.ArgumentParser(description="Face sliders registry")
    ap.add_argument(
        "command", choices=("list", "plan", "self-test"), nargs="?", default="self-test"
    )
    ap.add_argument("--animated", action="store_true")
    args = ap.parse_args()
    if args.command == "list":
        print(json.dumps([s.key for s in SLIDERS], indent=2))
    elif args.command == "plan":
        print(
            json.dumps(
                plan(
                    {
                        "double_chin": 5,
                        "cheek_fullness": 22,
                        "face_angularity": 25,
                        "jawline_sharpness": 26,
                        "cheekbone_prominence": 24,
                    },
                    animated=args.animated,
                ),
                indent=2,
                ensure_ascii=False,
            )
        )
    else:
        print(json.dumps(self_test(), indent=2))


if __name__ == "__main__":
    main()
