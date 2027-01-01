#!/usr/bin/env python3
"""Strong pussy muscle dialer for the Slider Character Editor (AI Suite).

Independent axes, deliberately not coupled:
- pussy muscle strength / pelvic-floor tension: an innie can tense,
  press the vagina outward and bulge just as strongly as any other
  anatomy type. Muscle strength implies neither gaping, nor meaty
  flesh, nor meat curtains.
- anatomy type (innie / outie / meaty / meat curtains): unchanged by
  the muscle dialer.
- gaping: unchanged by the muscle dialer.
- clitoris arousal: own dialer.
- regional blood flow (Durchblutung): own dialer, drives flush,
  colour depth and engorgement of the whole region.

Seed 42 always active, Obsidian QwenArchiv mandatory, dry-run default.
English source language; German labels only as UI label data.
"""

from __future__ import annotations

import argparse
import json
import sys

SEED_DEFAULT = 42
OBSIDIAN_VAULT = str(__import__("pathlib").Path.home()) + "\\Obsidian\\QwenArchiv"
PAID_CIVITAI_IDS_EXCLUDED = (118111, 897413, 2257360, 720280, 3081585)

ANATOMY_TYPES = {
    "innie": "neat innie, labia tucked inside, smooth closed slit",
    "outie": "outie, inner labia protruding",
    "meaty": "meaty full labia",
    "meat_curtains": "long meat curtains hanging down",
}

SLIDERS = {
    "pussy_muscle": (
        "Strong pussy muscle",
        "relaxed soft pelvic floor",
        "toned tensing vaginal muscles",
        "very strong pussy muscles, powerful pelvic-floor tension",
    ),
    "muscle_contraction": (
        "Muscle contraction",
        "no contraction",
        "rhythmic vaginal contractions",
        "hard rhythmic contractions gripping and squeezing",
    ),
    "outward_bulge": (
        "Outward bulge",
        "flat relaxed mound",
        "vagina pressing outward, slight bulge",
        "vagina pressed outward, strong bulging of the vaginal musculature, muscle structures visible around the vagina",
    ),
    "pelvic_floor_lift": (
        "Pelvic floor lift",
        "pelvic floor relaxed",
        "pelvic floor lifted and tense",
        "pelvic floor pulled up hard, whole region tense and raised",
    ),
    "clitoris_arousal": (
        "Clitoris arousal",
        "clitoris soft and hidden",
        "aroused clitoris peeking out",
        "fully erect swollen clitoris protruding from its hood",
    ),
    "blood_flow": (
        "Regional blood flow",
        "pale fresh region, low blood flow",
        "warm flushed region, increased blood flow",
        "strongly engorged region, deep flush, blood-filled swollen tissue",
    ),
    "region_flush": (
        "Region flush colour",
        "natural pale skin tone",
        "pink flushed skin around the vagina",
        "deep red-purple flush spreading over the whole region",
    ),
    "labia_engorgement": (
        "Labia engorgement",
        "labia soft and unswollen",
        "labia plump and engorged",
        "labia strongly swollen and blood-filled",
    ),
}

# Presets set only muscle/clitoris/blood-flow axes; anatomy and gaping
# are never touched by a preset.
PRESETS = {
    "relaxed": {
        "pussy_muscle": 2,
        "muscle_contraction": 0,
        "outward_bulge": 0,
        "clitoris_arousal": 3,
        "blood_flow": 4,
    },
    "toned": {
        "pussy_muscle": 14,
        "muscle_contraction": 8,
        "outward_bulge": 8,
        "clitoris_arousal": 12,
        "blood_flow": 14,
    },
    "strong": {
        "pussy_muscle": 24,
        "muscle_contraction": 18,
        "outward_bulge": 20,
        "clitoris_arousal": 20,
        "blood_flow": 22,
    },
    "orgasmic_grip": {
        "pussy_muscle": 30,
        "muscle_contraction": 30,
        "outward_bulge": 28,
        "pelvic_floor_lift": 26,
        "clitoris_arousal": 28,
        "blood_flow": 28,
        "region_flush": 24,
        "labia_engorgement": 24,
    },
}


def slider_phrase(name: str, value: int) -> str:
    value = max(0, min(30, int(value)))
    _label, low, mid, high = SLIDERS[name]
    if value <= 3:
        return low
    if value <= 18:
        return mid
    return f"({high}:{1 + (value - 18) / 40:.2f})"


def build_prompt(
    anatomy: str = "innie",
    preset: str | None = None,
    overrides: dict | None = None,
    gape: int = 0,
) -> dict:
    if anatomy not in ANATOMY_TYPES:
        raise ValueError(f"unknown anatomy type: {anatomy}")
    values = {name: 0 for name in SLIDERS}
    if preset:
        if preset not in PRESETS:
            raise ValueError(f"unknown preset: {preset}")
        values.update(PRESETS[preset])
    values.update(
        {
            k: max(0, min(30, int(v)))
            for k, v in (overrides or {}).items()
            if k in SLIDERS
        }
    )
    notes = []
    # Independence rules, stated in the prompt so the model does not
    # couple muscle strength to gaping or meat curtains.
    if values["pussy_muscle"] >= 19:
        notes.append("muscle strength independent of gaping and anatomy type")
    parts = [ANATOMY_TYPES[anatomy]]
    if anatomy == "innie" and values["outward_bulge"] >= 10:
        parts.append(
            "innie tensing hard, vagina pressing outward and "
            "bulging despite the neat tucked-in labia"
        )
    parts += [slider_phrase(k, v) for k, v in values.items() if v > 0]
    if gape > 0:
        parts.append("gaping open" if gape < 19 else "(deep gaping:1.20)")
    return {
        "anatomy": anatomy,
        "preset": preset,
        "values": values,
        "gape": gape,
        "notes": notes,
        "prompt": ", ".join(parts),
        "seed": SEED_DEFAULT,
        "obsidian_vault": OBSIDIAN_VAULT,
        "dry_run": True,
    }


ACTIONS = [
    {
        "id": f"muscle.{name}",
        "ui": True,
        "cli": True,
        "mcp": True,
        "api": True,
        "safety": "read",
    }
    for name in PRESETS
] + [
    {
        "id": "muscle.list_presets",
        "ui": True,
        "cli": True,
        "mcp": True,
        "api": True,
        "safety": "read",
    },
    {
        "id": "muscle.build_prompt",
        "ui": True,
        "cli": True,
        "mcp": True,
        "api": True,
        "safety": "read",
    },
]


def self_test() -> int:
    checks = []

    def check(name, cond):
        checks.append((name, bool(cond)))

    strong_innie = build_prompt("innie", "orgasmic_grip")
    check("innie bulges outward", "pressing outward" in strong_innie["prompt"])
    check("innie stays innie", "innie" in strong_innie["prompt"])
    check("no meat curtains implied", "meat curtains" not in strong_innie["prompt"])
    check("no gaping implied", "gaping" not in strong_innie["prompt"])
    check("muscle max", strong_innie["values"]["pussy_muscle"] == 30)
    check("clitoris arousal dialer", strong_innie["values"]["clitoris_arousal"] >= 19)
    check("blood flow dialer", strong_innie["values"]["blood_flow"] >= 19)
    check("blood flow phrase", "engorged" in strong_innie["prompt"])
    relaxed = build_prompt("meat_curtains", "relaxed")
    check(
        "anatomy independent of muscle",
        "meat curtains" in relaxed["prompt"] and relaxed["values"]["pussy_muscle"] <= 3,
    )
    gape_only = build_prompt("innie", None, {"pussy_muscle": 0}, gape=25)
    check(
        "gape independent of muscle",
        "gaping" in gape_only["prompt"] and gape_only["values"]["pussy_muscle"] == 0,
    )
    clit_only = build_prompt("innie", None, {"clitoris_arousal": 30})
    check(
        "clitoris independent",
        clit_only["values"]["pussy_muscle"] == 0 and "erect" in clit_only["prompt"],
    )
    check("seed 42", strong_innie["seed"] == 42)
    check("obsidian mandatory", "QwenArchiv" in strong_innie["obsidian_vault"])
    check(
        "actions parity",
        all(a["ui"] and a["cli"] and a["mcp"] and a["api"] for a in ACTIONS),
    )
    check("paid excluded", 3081585 in PAID_CIVITAI_IDS_EXCLUDED)
    failed = [n for n, ok in checks if not ok]
    print(f"self-test {len(checks) - len(failed)}/{len(checks)} passed")
    if failed:
        print("FAILED:", failed)
        return 1
    return 0


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--anatomy", choices=sorted(ANATOMY_TYPES), default="innie")
    p.add_argument("--preset", choices=sorted(PRESETS), default="strong")
    p.add_argument("--self-test", action="store_true")
    p.add_argument("--json", action="store_true")
    args = p.parse_args(argv)
    if args.self_test:
        return self_test()
    result = build_prompt(args.anatomy, args.preset)
    print(json.dumps(result, indent=2) if args.json else result["prompt"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
