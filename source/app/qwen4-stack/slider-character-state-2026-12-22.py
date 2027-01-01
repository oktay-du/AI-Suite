#!/usr/bin/env python3
"""Character state sliders for the AI Suite Slider Character Editor.

English source language. Standard library only. Dry-run by default.
Covers wetness/arousal fluids, hands/feet cleanliness, nails, nipple
arousal, goosebumps, a BDSM/anime health-bar dialer, and awake/asleep.
Seed 42 always active. Obsidian QwenArchiv mandatory.
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import dataclass, field

SEED = 42
OBSIDIAN_VAULT = str(__import__("pathlib").Path.home()) + "\\Obsidian\\QwenArchiv"
PAID_CIVITAI_EXCLUDED = {118111, 897413, 2257360, 720280, 3081585}

# --- Wetness / arousal fluids ---------------------------------------------
# kind: creamy, moist, wet, squirting, sticky; color: white, clear, yellow, red
FLUID_KINDS = {
    "dry": "dry",
    "moist": "moist, lightly damp",
    "creamy": "creamy white arousal fluid",
    "wet": "wet, glistening arousal fluid",
    "dripping": "dripping wet, fluid running down",
    "squirting": "squirting, spraying fluid",
    "sticky": "sticky, stringy fluid strands",
}
FLUID_COLORS = {
    "clear": "clear transparent fluid",
    "white": "milky white fluid",
    "yellow": "yellowish fluid",
    "red": "reddish fluid",
    "pink": "pale pink fluid",
}
FLUID_CONSISTENCY = ["watery", "thin", "creamy", "thick", "sticky", "stringy"]


@dataclass
class Wetness:
    arousal: int = 0  # 0..30 real, -10..50 animated
    wetness: int = 0
    kind: str = "dry"
    color: str = "clear"
    consistency: str = "thin"
    squirting: bool = False
    sticky_strands: bool = False
    amount: int = 0  # 0 none .. 30 soaked


# --- Hands / feet / nails ---------------------------------------------------
CLEANLINESS = [
    "spotless clean",
    "clean",
    "slightly dusty",
    "dirty",
    "very dirty",
    "muddy",
    "sooty black",
]
NAIL_FINISH = [
    "bare natural",
    "clear polish",
    "manicured glossy",
    "colored polish",
    "french manicure",
    "gel nails",
    "acrylic long nails",
    "chipped polish",
]
NAIL_SHAPE = [
    "short neatly cut",
    "medium oval",
    "long almond",
    "long stiletto",
    "crooked uneven",
    "broken edges",
    "bitten nails, nail biting",
    "torn cuticles",
]


@dataclass
class HandsFeet:
    hands_clean: int = 0  # 0 spotless .. 30 filthy
    feet_clean: int = 0
    soles_dirty: int = 0
    nail_finish: str = "bare natural"
    nail_shape: str = "short neatly cut"
    nail_length: int = 10
    dirt_under_nails: int = 0
    nail_biting: bool = False
    broken_nails: int = 0
    crooked_nails: int = 0
    toenail_finish: str = "bare natural"
    toenail_length: int = 8


# --- Arousal body signs -----------------------------------------------------
@dataclass
class BodySigns:
    nipples_erect: int = 0  # 0 soft .. 30 hard erect
    goosebumps: int = 0
    blush_arousal: int = 0
    sweat: int = 0
    trembling: int = 0


# --- Health bar (BDSM / anime) ----------------------------------------------
# 100 = full: nothing visible, no fear/pain in expression, gesture, posture.
# low = fearful, injured. 0 = completely injured, almost torn apart.
@dataclass
class HealthBar:
    health: int = 100  # 0..100 dialer
    bruises: int = 0  # auto from health unless overridden
    blood: int = 0
    blue_marks: int = 0
    yellow_marks: int = 0
    black_marks: int = 0
    scratches: int = 0
    torn_clothing: int = 0
    fear_expression: int = 0
    pain_expression: int = 0
    posture_collapse: int = 0
    auto: bool = True


def health_derived(health: int) -> dict:
    """Map health 100..0 to visible injury / fear / pain levels 0..30."""
    h = max(0, min(100, health))
    dmg = (100 - h) / 100.0

    def s(x):
        return round(30 * min(1.0, x))

    return {
        "bruises": s(dmg * 1.2),
        "blood": s(max(0.0, dmg - 0.35) * 1.6),
        "blue_marks": s(dmg * 1.1),
        "yellow_marks": s(max(0.0, dmg - 0.2) * 1.0),
        "black_marks": s(max(0.0, dmg - 0.55) * 2.0),
        "scratches": s(dmg * 1.3),
        "torn_clothing": s(max(0.0, dmg - 0.25) * 1.4),
        "fear_expression": s(dmg * 1.25),
        "pain_expression": s(dmg * 1.25),
        "posture_collapse": s(max(0.0, dmg - 0.3) * 1.5),
        "stage": (
            "full, uninjured, calm, no fear, no pain"
            if h >= 95
            else "light marks, slight unease"
            if h >= 70
            else "bruised, fearful, hurting"
            if h >= 40
            else "badly injured, very fearful, pain in face gesture posture"
            if h > 0
            else "completely injured, almost torn apart, collapsed"
        ),
    }


# --- Awake / asleep -----------------------------------------------------------
AWAKE_STATES = {
    "awake": "awake, alert, eyes open",
    "drowsy": "drowsy, heavy eyelids",
    "sleeping": "sleeping peacefully, eyes closed",
    "deep_sleep": "deep sleep, completely relaxed, limp",
    "unconscious": "unconscious, limp body, eyes closed",
}


@dataclass
class CharacterState:
    wetness: Wetness = field(default_factory=Wetness)
    hands_feet: HandsFeet = field(default_factory=HandsFeet)
    signs: BodySigns = field(default_factory=BodySigns)
    health: HealthBar = field(default_factory=HealthBar)
    awake: str = "awake"
    kind: str = "real"  # real | animated (preset axis)


def _tier(v: int) -> str:
    return (
        "none"
        if v <= 0
        else "slight"
        if v <= 8
        else "clear"
        if v <= 16
        else "strong"
        if v <= 24
        else "extreme"
    )


def prompt_parts(st: CharacterState) -> list[str]:
    p: list[str] = []
    w = st.wetness
    if w.wetness > 0 or w.kind != "dry":
        p.append(
            f"{_tier(w.wetness)} {FLUID_KINDS[w.kind]}, {FLUID_COLORS[w.color]}, {w.consistency} consistency"
        )
        if w.squirting:
            p.append("squirting fluid spraying")
        if w.sticky_strands:
            p.append("sticky stringy strands between labia")
        if w.amount >= 20:
            p.append("soaked, fluid dripping down thighs")
    if w.arousal > 0:
        p.append(f"{_tier(w.arousal)} aroused")
    hf = st.hands_feet
    p.append(f"hands {CLEANLINESS[min(6, hf.hands_clean // 5)]}")
    p.append(f"feet {CLEANLINESS[min(6, hf.feet_clean // 5)]}")
    if hf.soles_dirty > 8:
        p.append("dirty soles")
    p.append(f"fingernails {hf.nail_finish}, {hf.nail_shape}")
    if hf.dirt_under_nails > 5:
        p.append("dirt under fingernails")
    if hf.nail_biting:
        p.append("bitten fingernails from nail biting")
    if hf.broken_nails > 5:
        p.append("broken nail edges")
    if hf.crooked_nails > 5:
        p.append("crooked uneven nails")
    p.append(f"toenails {hf.toenail_finish}")
    s = st.signs
    if s.nipples_erect > 5:
        p.append(f"{_tier(s.nipples_erect)} erect hard nipples")
    if s.goosebumps > 5:
        p.append(f"{_tier(s.goosebumps)} goosebumps on skin")
    if s.sweat > 5:
        p.append("glistening sweat")
    if s.trembling > 5:
        p.append("trembling body")
    hb = st.health
    d = (
        health_derived(hb.health)
        if hb.auto
        else {
            "bruises": hb.bruises,
            "blood": hb.blood,
            "blue_marks": hb.blue_marks,
            "yellow_marks": hb.yellow_marks,
            "black_marks": hb.black_marks,
            "scratches": hb.scratches,
            "torn_clothing": hb.torn_clothing,
            "fear_expression": hb.fear_expression,
            "pain_expression": hb.pain_expression,
            "posture_collapse": hb.posture_collapse,
            "stage": health_derived(hb.health)["stage"],
        }
    )
    if hb.health >= 95:
        p.append("uninjured, calm expression, relaxed posture, no fear, no pain")
    else:
        p.append(d["stage"])
        for key, label in [
            ("bruises", "bruises"),
            ("blood", "blood"),
            ("blue_marks", "blue marks"),
            ("yellow_marks", "yellow marks"),
            ("black_marks", "black marks"),
            ("scratches", "scratches"),
            ("torn_clothing", "torn ripped clothing"),
            ("fear_expression", "fearful expression"),
            ("pain_expression", "pain in face and gestures"),
            ("posture_collapse", "collapsed posture"),
        ]:
            if d[key] > 3:
                p.append(f"{_tier(d[key])} {label}")
    p.append(AWAKE_STATES[st.awake])
    return p


SLIDERS = {
    "arousal": (0, 30),
    "wetness": (0, 30),
    "fluid_amount": (0, 30),
    "hands_clean": (0, 30),
    "feet_clean": (0, 30),
    "soles_dirty": (0, 30),
    "nail_length": (0, 30),
    "dirt_under_nails": (0, 30),
    "broken_nails": (0, 30),
    "crooked_nails": (0, 30),
    "toenail_length": (0, 30),
    "nipples_erect": (0, 30),
    "goosebumps": (0, 30),
    "blush_arousal": (0, 30),
    "sweat": (0, 30),
    "trembling": (0, 30),
    "health": (0, 100),
    "bruises": (0, 30),
    "blood": (0, 30),
    "blue_marks": (0, 30),
    "yellow_marks": (0, 30),
    "black_marks": (0, 30),
    "scratches": (0, 30),
    "torn_clothing": (0, 30),
    "fear_expression": (0, 30),
    "pain_expression": (0, 30),
    "posture_collapse": (0, 30),
}
TOGGLES = ["squirting", "sticky_strands", "nail_biting", "awake_asleep", "health_auto"]
ACTIONS = [
    {
        "id": f"state.{n}",
        "ui": True,
        "cli": True,
        "mcp": True,
        "api": True,
        "safety": "read",
    }
    for n in (
        "sliders",
        "wetness",
        "hands_feet",
        "nails",
        "signs",
        "healthbar",
        "awake",
        "prompt",
        "preset_save",
        "preset_load",
    )
]


def self_test() -> int:
    checks = []

    def check(name, cond):
        checks.append((name, bool(cond)))

    check("seed 42", SEED == 42)
    check("fluid kinds", {"creamy", "wet", "squirting", "sticky"} <= set(FLUID_KINDS))
    check("fluid colors", {"white", "clear", "yellow", "red"} <= set(FLUID_COLORS))
    check("health full calm", "no fear" in health_derived(100)["stage"])
    check("health zero torn", "torn apart" in health_derived(0)["stage"])
    check("health low fear", health_derived(30)["fear_expression"] > 15)
    check(
        "health blood late",
        health_derived(90)["blood"] == 0 and health_derived(10)["blood"] > 10,
    )
    st = CharacterState(
        wetness=Wetness(
            arousal=25,
            wetness=28,
            kind="creamy",
            color="white",
            consistency="sticky",
            sticky_strands=True,
            amount=26,
        ),
        health=HealthBar(health=35),
        awake="sleeping",
    )
    parts = " ".join(prompt_parts(st))
    check("prompt creamy white", "creamy" in parts and "milky white" in parts)
    check("prompt bruises torn", "bruises" in parts and "torn" in parts)
    check("prompt sleeping", "sleeping" in parts)
    st2 = CharacterState(health=HealthBar(health=100))
    check("prompt full no fear", "no fear" in " ".join(prompt_parts(st2)))
    check("nails options", any("bitten" in n for n in NAIL_SHAPE))
    check(
        "actions parity",
        all(a["ui"] and a["cli"] and a["mcp"] and a["api"] for a in ACTIONS),
    )
    check("paid excluded", 118111 in PAID_CIVITAI_EXCLUDED)
    failed = [n for n, ok in checks if not ok]
    print(f"self-test {len(checks) - len(failed)}/{len(checks)} passed")
    if failed:
        print("failed:", failed)
    return 0 if not failed else 1


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--self-test", action="store_true")
    ap.add_argument("--health", type=int, default=100)
    ap.add_argument("--awake", choices=list(AWAKE_STATES), default="awake")
    args = ap.parse_args(argv)
    if args.self_test:
        return self_test()
    st = CharacterState(health=HealthBar(health=args.health), awake=args.awake)
    print(
        json.dumps(
            {
                "seed": SEED,
                "obsidian": OBSIDIAN_VAULT,
                "prompt_parts": prompt_parts(st),
                "health_derived": health_derived(args.health),
                "dry_run": True,
            },
            indent=2,
            ensure_ascii=False,
        )
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
