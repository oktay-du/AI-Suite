"""Slider face details: double chin, dimples, blush, lipstick, lashes, eyes.

English source language. Static planning/registry module only:
no GPU work, no downloads, no deletion, no program start.
Real sliders 0-30 mapped to 15 steps; animated -10 to 50.
Seed 42 default, Obsidian mandatory.
"""

from __future__ import annotations

import argparse
import json
from dataclasses import dataclass


@dataclass(frozen=True)
class Slider:
    key: str
    label_de: str
    label_en: str
    low: str
    mid: str
    high: str
    extreme: str = ""


SLIDERS = (
    Slider(
        "double_chin",
        "Doppelkinn",
        "double chin",
        "no double chin, clean jawline",
        "slight double chin",
        "clear double chin, soft under-chin fold",
        "very pronounced double chin",
    ),
    Slider(
        "under_chin_fat",
        "Unterkinn-Fett",
        "under-chin fat",
        "firm under chin",
        "soft under chin",
        "full under-chin fat pad",
        "heavy under-chin pad",
    ),
    Slider(
        "dimples",
        "Grübchen",
        "dimples",
        "no dimples",
        "soft cheek dimples when smiling",
        "deep cute dimples",
        "very deep anime dimples",
    ),
    Slider(
        "chin_dimple",
        "Kinngrübchen",
        "chin dimple",
        "smooth chin",
        "slight chin dimple",
        "clear chin cleft dimple",
        "deep chin cleft",
    ),
    Slider(
        "blushed_cheeks",
        "Gerötete Bäckchen",
        "blushed cheeks",
        "no blush",
        "natural rosy cheeks",
        "strongly blushed cheeks",
        "intense anime blush across cheeks and nose",
    ),
    Slider(
        "blush_intensity",
        "Blush-Intensität",
        "blush intensity",
        "no blush makeup",
        "soft pink blush",
        "vivid pink blush",
        "extreme stylized blush",
    ),
    Slider(
        "blush_spread",
        "Blush-Ausbreitung",
        "blush spread",
        "tiny blush spot",
        "blush on cheek apples",
        "blush across cheeks and nose bridge",
        "full-face blush",
    ),
    Slider(
        "lipstick_intensity",
        "Lippenstift-Intensität",
        "lipstick intensity",
        "natural bare lips",
        "soft lipstick color",
        "strong saturated lipstick",
        "glossy dramatic lipstick",
    ),
    Slider(
        "lipstick_gloss",
        "Lippenstift-Glanz",
        "lipstick gloss",
        "matte lips",
        "satin lipstick",
        "glossy wet-look lipstick",
        "mirror gloss lips",
    ),
    Slider(
        "lipstick_color_depth",
        "Lippenstift-Farbtiefe",
        "lipstick color depth",
        "pale nude lips",
        "rose lipstick",
        "deep red lipstick",
        "dark dramatic lipstick",
    ),
    Slider(
        "lip_fullness",
        "Lippenfülle",
        "lip fullness",
        "thin lips",
        "full natural lips",
        "very full plump lips",
        "extreme plump lips",
    ),
    Slider(
        "eyelash_length",
        "Wimpernlänge",
        "eyelash length",
        "short natural lashes",
        "long eyelashes",
        "very long dramatic eyelashes",
        "extremely long anime lashes",
    ),
    Slider(
        "eyelash_volume",
        "Wimpernvolumen",
        "eyelash volume",
        "sparse lashes",
        "full lashes",
        "thick voluminous lashes",
        "false-lash volume",
    ),
    Slider(
        "eyelash_curl",
        "Wimpern-Schwung",
        "eyelash curl",
        "straight lashes",
        "curled lashes",
        "strongly curled doll lashes",
        "extreme curled lashes",
    ),
    Slider(
        "eye_size",
        "Augengröße / Rehaugen",
        "eye size / doe eyes",
        "small narrow eyes",
        "large doe eyes",
        "very large round doe eyes, innocent gaze",
        "huge anime doe eyes",
    ),
    Slider(
        "eye_roundness",
        "Augen-Rundheit",
        "eye roundness",
        "almond eyes",
        "round eyes",
        "very round doe eyes",
        "perfectly round anime eyes",
    ),
    Slider(
        "iris_size",
        "Irisgröße",
        "iris size",
        "small iris",
        "large iris",
        "very large iris, little sclera",
        "huge anime iris",
    ),
    Slider(
        "eye_sparkle",
        "Augen-Glanz",
        "eye sparkle",
        "matte eyes",
        "bright sparkling eyes",
        "wet sparkling doe eyes",
        "starry anime eye highlights",
    ),
    Slider(
        "eyelid_fold",
        "Lidfalte",
        "eyelid fold",
        "monolid",
        "soft double eyelid",
        "defined double eyelid",
        "deep stylized eyelid crease",
    ),
    Slider(
        "under_eye_puffiness",
        "Augenringe / Tränensäcke",
        "under-eye puffiness",
        "fresh under eyes",
        "slight under-eye shadow",
        "clear eye bags",
        "heavy tired eye bags",
    ),
)

CHECKBOX_GROUPS = {
    "face_details": (
        "double chin",
        "dimples",
        "blushed cheeks",
        "lipstick",
        "doe eyes",
        "long lashes",
    ),
    "makeup": (
        "natural makeup",
        "soft glam",
        "full glam",
        "no makeup",
        "red lipstick",
        "pink lipstick",
        "nude lipstick",
        "glossy lips",
        "matte lips",
    ),
    "eyes": (
        "doe eyes",
        "almond eyes",
        "round eyes",
        "upturned eyes",
        "downturned eyes",
        "heterochromia",
    ),
}

PRESETS = {
    "natural": {
        "double_chin": 0,
        "dimples": 12,
        "blushed_cheeks": 10,
        "lipstick_intensity": 8,
        "eyelash_length": 14,
        "eye_size": 15,
    },
    "doe_eyes": {
        "eye_size": 26,
        "eye_roundness": 25,
        "iris_size": 24,
        "eye_sparkle": 24,
        "eyelash_length": 24,
        "blushed_cheeks": 18,
        "dimples": 18,
    },
    "glam": {
        "lipstick_intensity": 26,
        "lipstick_gloss": 20,
        "eyelash_length": 26,
        "eyelash_volume": 25,
        "blush_intensity": 18,
        "eye_size": 18,
    },
    "soft_cheeks": {
        "double_chin": 8,
        "blushed_cheeks": 22,
        "dimples": 20,
        "eye_size": 20,
        "lipstick_intensity": 12,
    },
}

ACTIONS = [
    {
        "id": "slider.face_details_plan",
        "ui": True,
        "cli": True,
        "mcp": True,
        "api": True,
        "safety": "read",
    },
    {
        "id": "slider.face_details_apply",
        "ui": True,
        "cli": True,
        "mcp": True,
        "api": True,
        "safety": "confirm+gpu_lock",
    },
    {
        "id": "slider.face_details_presets",
        "ui": True,
        "cli": True,
        "mcp": True,
        "api": True,
        "safety": "read",
    },
]


def clamp(v, kind="real"):
    lo, hi = (-10, 50) if kind == "animated" else (0, 30)
    return max(lo, min(hi, int(v)))


def step15(v, kind="real"):
    v = clamp(v, kind)
    if kind == "animated":
        return round((v + 10) / 60 * 14)
    return round(v / 30 * 14)


def phrase(slider, value, kind="real"):
    v = clamp(value, kind)
    if kind == "animated" and v > 30 and slider.extreme:
        return slider.extreme
    if v <= 7:
        return slider.low
    if v <= 20:
        return slider.mid
    return slider.high


def plan(values=None, kind="real", preset=None):
    vals = dict(PRESETS.get(preset, {}))
    if values:
        vals.update(values)
    by = {s.key: s for s in SLIDERS}
    unknown = sorted(k for k in vals if k not in by)
    prompts = {k: phrase(by[k], v, kind) for k, v in vals.items() if k in by}
    return {
        "kind": kind,
        "preset": preset,
        "seed": 42,
        "obsidian_mandatory": True,
        "values": {k: clamp(v, kind) for k, v in vals.items() if k in by},
        "steps15": {k: step15(v, kind) for k, v in vals.items() if k in by},
        "prompts": prompts,
        "unknown": unknown,
        "checkbox_groups": CHECKBOX_GROUPS,
        "actions": ACTIONS,
        "dry_run": True,
        "execution": "confirmed Suite action behind GPU lock only",
    }


def self_test():
    checks = []
    checks.append(len(SLIDERS) >= 20)
    keys = {s.key for s in SLIDERS}
    checks.append(
        {
            "double_chin",
            "dimples",
            "blushed_cheeks",
            "lipstick_intensity",
            "eyelash_length",
            "eye_size",
        }
        <= keys
    )
    p = plan(preset="doe_eyes")
    checks.append("doe eyes" in p["prompts"]["eye_size"])
    checks.append(p["seed"] == 42 and p["obsidian_mandatory"])
    checks.append(
        plan({"eye_size": 50}, kind="animated")["prompts"]["eye_size"].startswith(
            "huge"
        )
    )
    checks.append(plan({"unknown_x": 1})["unknown"] == ["unknown_x"])
    checks.append(all(a["ui"] and a["cli"] and a["mcp"] and a["api"] for a in ACTIONS))
    checks.append(step15(30) == 14 and step15(0) == 0)
    return {"passed": sum(checks), "total": len(checks), "ok": all(checks)}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "cmd", choices=["self-test", "plan"], nargs="?", default="self-test"
    )
    ap.add_argument("--preset", default="doe_eyes")
    ap.add_argument("--kind", default="real")
    a = ap.parse_args()
    print(
        json.dumps(
            self_test() if a.cmd == "self-test" else plan(preset=a.preset, kind=a.kind),
            indent=2,
            ensure_ascii=False,
        )
    )
