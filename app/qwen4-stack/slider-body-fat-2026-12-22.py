"""Body fat distribution sliders for Slider Character Editor.

English source language. Static registry/planning module only:
no GPU work, no downloads, no deletion, no program start.
Seed 42 default, Obsidian mandatory, Real vs Animated preset axis.
Real sliders 0-30 mapped to 15 steps; Animated -10 to 50 extreme.
"""

from __future__ import annotations

import argparse
import json
from dataclasses import asdict, dataclass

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
    # Individual fat distribution, independent of overall weight
    Slider(
        "overall_body_fat",
        "Overall body fat",
        "Gesamt-Körperfett",
        "very lean",
        "average body fat",
        "very high body fat",
        "extreme unrealistic body fat",
        "fat_distribution",
    ),
    Slider(
        "belly_fat",
        "Belly fat",
        "Bauchfett",
        "flat belly, no belly fat",
        "soft feminine belly",
        "large fat belly",
        "huge exaggerated belly",
        "fat_distribution",
    ),
    Slider(
        "belly_softness",
        "Belly softness",
        "Bauch-Weichheit",
        "firm flat stomach",
        "soft feminine stomach",
        "very soft hanging belly",
        "extremely soft exaggerated belly",
        "fat_distribution",
    ),
    Slider(
        "belly_folds_sitting",
        "Belly folds when sitting",
        "Bauchfalten beim Sitzen",
        "no belly folds when sitting",
        "small natural belly fold when sitting",
        "deep multiple belly folds when sitting",
        "exaggerated stacked belly folds",
        "fat_distribution",
    ),
    Slider(
        "belly_folds_standing",
        "Belly folds standing",
        "Bauchfalten stehend",
        "no standing belly folds",
        "slight lower belly fold",
        "clear standing belly folds",
        "extreme standing folds",
        "fat_distribution",
    ),
    Slider(
        "lower_belly_pouch",
        "Lower belly pouch",
        "Unterbauch-Wölbung",
        "no lower belly pouch",
        "small feminine lower belly pouch",
        "large lower belly pouch",
        "huge lower belly pouch",
        "fat_distribution",
    ),
    Slider(
        "waist_fat",
        "Waist fat / love handles",
        "Hüftspeck",
        "no love handles, narrow waist",
        "soft love handles",
        "large love handles",
        "exaggerated love handles",
        "fat_distribution",
    ),
    Slider(
        "back_fat",
        "Back fat",
        "Rückenfett",
        "smooth lean back",
        "soft back",
        "back rolls",
        "exaggerated back rolls",
        "fat_distribution",
    ),
    Slider(
        "arm_fat",
        "Arm fat",
        "Armfett",
        "slim arms",
        "soft arms",
        "thick fat arms",
        "exaggerated fat arms",
        "fat_distribution",
    ),
    Slider(
        "thigh_fat",
        "Thigh fat",
        "Oberschenkelfett",
        "slim thighs",
        "thick thighs",
        "very thick fat thighs",
        "exaggerated huge thighs",
        "fat_distribution",
    ),
    Slider(
        "calf_fat",
        "Calf fat",
        "Wadenfett",
        "slim calves",
        "soft calves",
        "thick calves",
        "exaggerated calves",
        "fat_distribution",
    ),
    Slider(
        "face_fat",
        "Face fat",
        "Gesichtsfett",
        "lean defined face",
        "soft cheeks",
        "round chubby face",
        "exaggerated round face",
        "fat_distribution",
    ),
    Slider(
        "neck_fat",
        "Neck / double chin",
        "Hals / Doppelkinn",
        "slim neck, no double chin",
        "soft neck",
        "double chin",
        "exaggerated double chin",
        "fat_distribution",
    ),
    # Thick / slim weighting for models and LoRAs
    Slider(
        "thick_weight",
        "Thick weighting",
        "Thick-Gewichtung",
        "slim weighting",
        "balanced thick/slim",
        "strong thick weighting",
        "extreme thick weighting",
        "thick_slim",
    ),
    Slider(
        "slim_weight",
        "Slim weighting",
        "Slim-Gewichtung",
        "thick weighting",
        "balanced slim/thick",
        "strong slim weighting",
        "extreme slim weighting",
        "thick_slim",
    ),
    Slider(
        "curvy_weight",
        "Curvy weighting",
        "Curvy-Gewichtung",
        "straight silhouette",
        "curvy silhouette",
        "very curvy hourglass",
        "exaggerated hourglass",
        "thick_slim",
    ),
    Slider(
        "petite_weight",
        "Petite weighting",
        "Petite-Gewichtung",
        "tall large frame",
        "petite frame",
        "very petite small frame",
        "tiny exaggerated frame",
        "thick_slim",
    ),
    Slider(
        "bbw_weight",
        "BBW weighting",
        "BBW-Gewichtung",
        "not BBW",
        "chubby / plumper",
        "BBW / SSBBW",
        "exaggerated SSBBW",
        "thick_slim",
    ),
    Slider(
        "athletic_weight",
        "Athletic weighting",
        "Athletik-Gewichtung",
        "soft non-athletic",
        "athletic",
        "very athletic muscular",
        "exaggerated athlete",
        "thick_slim",
    ),
    # Ribs, abs, feminine vs fat belly
    Slider(
        "rib_visibility",
        "Rib visibility",
        "Rippen sichtbar",
        "ribs not visible",
        "slight rib definition",
        "clearly visible ribs",
        "extremely visible ribcage",
        "torso_definition",
    ),
    Slider(
        "sixpack",
        "Sixpack / abs",
        "Sixpack / Bauchmuskeln",
        "no visible abs, soft belly",
        "female ab line definition",
        "clear sixpack abs",
        "exaggerated carved sixpack",
        "torso_definition",
    ),
    Slider(
        "ab_line",
        "Ab line",
        "Bauchlinie",
        "no ab line",
        "soft feminine ab line",
        "strong center ab line",
        "extreme ab line",
        "torso_definition",
    ),
    Slider(
        "obliques",
        "Obliques",
        "Seitliche Bauchmuskeln",
        "no obliques",
        "slight obliques",
        "defined obliques",
        "exaggerated obliques",
        "torso_definition",
    ),
    Slider(
        "belly_type",
        "Belly type feminine to fat",
        "Bauchtyp weiblich bis fett",
        "flat athletic belly",
        "soft feminine belly",
        "fat belly",
        "huge fat belly",
        "torso_definition",
    ),
    Slider(
        "hip_bone_visibility",
        "Hip bone visibility",
        "Hüftknochen sichtbar",
        "hip bones hidden",
        "slight hip bones",
        "prominent hip bones",
        "extremely prominent hip bones",
        "torso_definition",
    ),
    Slider(
        "collarbone_visibility",
        "Collarbone visibility",
        "Schlüsselbein sichtbar",
        "collarbones hidden",
        "defined collarbones",
        "very prominent collarbones",
        "exaggerated collarbones",
        "torso_definition",
    ),
    # Butt detailed
    Slider(
        "butt_size",
        "Butt size",
        "Po-Größe",
        "almost no butt, flat small bony butt",
        "round feminine butt",
        "huge full butt, cheeks press together standing",
        "gigantic exaggerated butt",
        "butt",
    ),
    Slider(
        "butt_fat",
        "Butt fat",
        "Po-Fett",
        "lean bony butt, no fat",
        "soft butt fat",
        "very fat full butt",
        "exaggerated butt fat",
        "butt",
    ),
    Slider(
        "butt_fullness",
        "Butt fullness",
        "Po-Fülle",
        "empty flat butt",
        "full round cheeks",
        "overflowing huge fullness",
        "unrealistic overflowing fullness",
        "butt",
    ),
    Slider(
        "butt_width",
        "Butt width",
        "Po-Breite",
        "narrow small butt",
        "wide hips and butt",
        "extremely wide butt",
        "unrealistically wide butt",
        "butt",
    ),
    Slider(
        "butt_projection",
        "Butt projection",
        "Po-Hervorstehen",
        "flat butt, no projection",
        "projecting round butt",
        "huge projecting shelf butt",
        "exaggerated shelf butt",
        "butt",
    ),
    Slider(
        "butt_cheek_press",
        "Cheeks press together",
        "Backen pressen aneinander",
        "cheeks far apart, gap between cheeks",
        "cheeks touch lightly",
        "cheeks press tightly together standing",
        "cheeks squeezed together exaggerated",
        "butt",
    ),
    Slider(
        "thigh_gap",
        "Thigh gap",
        "Beinlücke",
        "thighs touch, no gap",
        "small thigh gap",
        "large thigh gap, stick-like legs",
        "huge exaggerated thigh gap",
        "butt",
    ),
    Slider(
        "butt_bone_visibility",
        "Butt bone visibility",
        "Po-Knochen sichtbar",
        "no bones visible, soft",
        "slight bony structure",
        "small bony stick-like butt, bones visible",
        "extremely bony butt",
        "butt",
    ),
    Slider(
        "butt_fold",
        "Butt fold definition",
        "Po-Falte",
        "smooth transition butt to legs, no fold",
        "natural butt fold",
        "clear sharp separation fold butt/legs",
        "deep exaggerated butt fold",
        "butt",
    ),
    Slider(
        "butt_leg_transition",
        "Butt-leg transition",
        "Übergang Po-Beine",
        "seamless smooth transition",
        "natural transition",
        "clear separation, defined crease",
        "sharp exaggerated separation",
        "butt",
    ),
    Slider(
        "butt_muscle",
        "Butt muscle",
        "Po-Muskeln",
        "no butt muscle, soft/flat",
        "toned glute muscle",
        "strong muscular glutes",
        "exaggerated glute muscles",
        "butt",
    ),
    Slider(
        "butt_lift",
        "Butt lift vs sag",
        "Po hoch vs hängt",
        "sagging hanging butt",
        "natural lifted butt",
        "high perky lifted butt",
        "extremely high perky butt",
        "butt",
    ),
    Slider(
        "butt_sag",
        "Butt sag",
        "Po hängt",
        "no sag, firm",
        "slight natural sag",
        "heavy sagging butt",
        "exaggerated hanging butt",
        "butt",
    ),
    Slider(
        "butt_firmness",
        "Butt firmness",
        "Po-Festigkeit",
        "very soft jiggly butt",
        "firm soft butt",
        "hard muscular butt",
        "rock-hard exaggerated butt",
        "butt",
    ),
    Slider(
        "butt_dimples",
        "Butt dimples",
        "Po-Grübchen",
        "no dimples",
        "slight Venus dimples",
        "deep butt dimples",
        "exaggerated dimples",
        "butt",
    ),
    Slider(
        "cellulite_butt",
        "Cellulite butt/thighs",
        "Cellulite Po/Beine",
        "smooth skin, no cellulite",
        "slight cellulite",
        "clear cellulite texture",
        "exaggerated cellulite",
        "butt",
    ),
    Slider(
        "hip_dips",
        "Hip dips",
        "Hip Dips",
        "no hip dips, smooth hips",
        "slight hip dips",
        "deep hip dips",
        "exaggerated hip dips",
        "butt",
    ),
)

CHECKBOX_GROUPS = {
    "fat_distribution": (
        "lean",
        "slim",
        "skinny",
        "petite",
        "athletic",
        "curvy",
        "thick",
        "chubby",
        "plumper",
        "BBW",
        "SSBBW",
        "hourglass",
        "pear",
        "apple",
    ),
    "belly": (
        "flat belly",
        "soft feminine belly",
        "fat belly",
        "belly folds sitting",
        "visible ribs",
        "sixpack",
        "ab line",
        "lower belly pouch",
    ),
    "butt": (
        "almost no butt",
        "small bony butt",
        "round butt",
        "huge full butt",
        "cheeks press together",
        "large thigh gap",
        "butt fold clear",
        "smooth transition",
        "muscular glutes",
        "sagging butt",
        "high perky butt",
    ),
    "thick_slim_lora": (
        "thick LoRA support",
        "slim LoRA support",
        "curvy LoRA support",
        "BBW LoRA support",
        "petite LoRA support",
        "muscle LoRA support",
        "slider LoRA Krea2",
        "slider LoRA MOSS",
        "slider LoRA Wan",
    ),
}

ACTIONS = (
    {
        "id": "slider.body_fat_list",
        "ui": True,
        "cli": True,
        "mcp": True,
        "api": True,
        "safety": "read",
    },
    {
        "id": "slider.body_fat_plan",
        "ui": True,
        "cli": True,
        "mcp": True,
        "api": True,
        "safety": "read",
    },
    {
        "id": "slider.body_fat_apply",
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
            "fat distribution individual, independent of overall weight",
            "belly folds sitting possible without overall fat",
            "thick/slim are model/LoRA weightings, not only body size",
            "butt fold transition vs clear separation are separate sliders",
            "sag vs lift are separate sliders",
        ],
    }


def self_test() -> dict:
    checks = []
    keys = {s.key for s in SLIDERS}
    checks.append(("belly folds sitting", "belly_folds_sitting" in keys))
    checks.append(("thick slim", {"thick_weight", "slim_weight"} <= keys))
    checks.append(("ribs sixpack", {"rib_visibility", "sixpack"} <= keys))
    checks.append(("butt press gap", {"butt_cheek_press", "thigh_gap"} <= keys))
    checks.append(
        ("butt fold transition", {"butt_fold", "butt_leg_transition"} <= keys)
    )
    checks.append(("sag lift muscle", {"butt_sag", "butt_lift", "butt_muscle"} <= keys))
    p = plan({"belly_fat": 25, "butt_size": 2, "thigh_gap": 28})
    checks.append(("plan items", len(p["items"]) == 3 and not p["unknown"]))
    checks.append(("seed42", p["seed"] == 42))
    checks.append(
        ("anime extreme", phrase(SLIDERS[0], 45, True) == SLIDERS[0].anime_extreme)
    )
    checks.append(
        (
            "actions parity",
            all(a["ui"] and a["cli"] and a["mcp"] and a["api"] for a in ACTIONS),
        )
    )
    return {
        "passed": sum(1 for _, ok in checks if ok),
        "total": len(checks),
        "checks": checks,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("command", choices=["list", "plan", "self-test"])
    ap.add_argument("--animated", action="store_true")
    args = ap.parse_args()
    if args.command == "list":
        print(json.dumps([asdict(s) for s in SLIDERS], ensure_ascii=False, indent=2))
    elif args.command == "plan":
        print(
            json.dumps(
                plan(
                    {
                        "belly_folds_sitting": 20,
                        "thick_weight": 24,
                        "butt_size": 28,
                        "butt_cheek_press": 27,
                    },
                    args.animated,
                ),
                ensure_ascii=False,
                indent=2,
            )
        )
    else:
        print(json.dumps(self_test(), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
