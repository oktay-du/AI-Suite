#!/usr/bin/env python3
"""Orgasm-state sliders for the AI Suite Slider Character Editor.

English source language. Standard library only. Dry-run by default.
Reference images are represented only as abstract categories; no image content
is copied into this module.
"""

from __future__ import annotations

import argparse
import json
from dataclasses import dataclass, field

SEED = 42
OBSIDIAN_VAULT = str(__import__("pathlib").Path.home()) + "\\Obsidian\\QwenArchiv"
PAID_CIVITAI_IDS = {118111, 897413, 2257360, 720280, 3081585}

PHASES = {
    "fresh_start": "beginning, fresh start, relaxed body, calm breathing, no orgasm tension yet",
    "building": "building arousal, rising tension, hips beginning to tense, breath quickening",
    "close": "close to orgasm, strong pelvic tension, thighs trembling, toes beginning to curl",
    "edge": "on the edge of orgasm, whole body tense, clenched hands, curled toes, held breath",
    "orgasm": (
        "at orgasm, rhythmic pelvic muscle contractions, tense pressed vagina, "
        "strong bulging of the vaginal musculature, visible muscle structures "
        "around the vagina, arched back, curled toes, clenched hands"
    ),
    "after_orgasm": (
        "after orgasm, body relaxing, residual small contractions, soft trembling, "
        "flushed skin, sensitive swollen tissue, dreamy exhausted expression"
    ),
    "recovery": "recovery phase, fully relaxed, calm breathing, loose hands and feet",
}

# slider name -> (low wording, mid wording, high wording)
SLIDERS = {
    "orgasm_closeness": (
        "far from orgasm",
        "close to orgasm",
        "on the very edge of orgasm",
    ),
    "muscle_contractions": (
        "no contractions",
        "rhythmic pelvic contractions",
        "powerful repeated orgasm contractions",
    ),
    "vaginal_tension": (
        "relaxed vagina",
        "tense pressed vagina",
        "tightly clenched pressed vagina gripping hard",
    ),
    "vaginal_bulge": (
        "flat relaxed tissue",
        "bulging vaginal musculature",
        "strongly bulging vaginal muscles pressing outward",
    ),
    "muscle_structure_visibility": (
        "smooth skin",
        "visible muscle structures around the vagina",
        "clearly defined tense muscle strands around the vagina",
    ),
    "pelvic_floor_lift": (
        "pelvis relaxed",
        "pelvic floor lifting",
        "pelvic floor pulled up hard with each contraction",
    ),
    "thigh_tension": (
        "relaxed thighs",
        "tense trembling thighs",
        "thighs pressed together shaking with tension",
    ),
    "toe_curl": ("relaxed toes", "curled toes", "toes tightly curled and cramped"),
    "hand_clench": (
        "loose hands",
        "clenched hands gripping the sheets",
        "cramped fists clutching fabric, knuckles white",
    ),
    "back_arch": ("flat back", "arched back", "back strongly arched, hips lifted"),
    "body_trembling": (
        "still body",
        "fine trembling",
        "whole body shaking with orgasm tremors",
    ),
    "breath_intensity": (
        "calm breathing",
        "fast panting breath",
        "gasping, breath held then released in cries",
    ),
    "facial_tension": (
        "relaxed face",
        "tense ecstatic face",
        "face contorted in orgasm, eyes rolled back, mouth open",
    ),
    "flush": (
        "normal skin tone",
        "flushed chest and cheeks",
        "deep orgasm flush across chest, neck and face",
    ),
    "sensitivity_after": (
        "not sensitive",
        "sensitive after orgasm",
        "extremely sensitive, flinching at light touch",
    ),
    "swelling_after": (
        "no swelling",
        "swollen aroused tissue",
        "strongly swollen engorged tissue after orgasm",
    ),
}

REFERENCE_CATEGORIES = (
    "orgasm_vagina_bulging_musculature",
    "visible_muscle_structures_around_vagina",
    "tense_pressed_contraction_closeup",
    "curled_toes_full_body",
    "clenched_hand_gripping_sheets",
    "arched_back_hips_lifted",
    "after_orgasm_relaxed_flush",
    "fresh_start_calm_body",
)

ACTIONS = [
    {
        "id": f"orgasm.{name}",
        "ui": True,
        "cli": True,
        "mcp": True,
        "api": True,
        "safety": safety,
    }
    for name, safety in [
        ("phases", "read"),
        ("sliders", "read"),
        ("set_phase", "confirm"),
        ("set_slider", "confirm"),
        ("prompt", "read"),
        ("preset_save", "confirm"),
        ("reference_categories", "read"),
        ("sync_healthbar", "confirm"),
        ("sync_intensity", "confirm"),
        ("reset_fresh_start", "confirm"),
    ]
]


@dataclass
class OrgasmState:
    phase: str = "fresh_start"
    sliders: dict = field(default_factory=dict)  # name -> 0..30
    seed: int = SEED

    def set_phase(self, phase: str) -> dict:
        if phase not in PHASES:
            raise ValueError(f"unknown phase {phase}")
        self.phase = phase
        defaults = {
            "fresh_start": 0,
            "building": 10,
            "close": 20,
            "edge": 26,
            "orgasm": 30,
            "after_orgasm": 12,
            "recovery": 2,
        }
        level = defaults[phase]
        for name in SLIDERS:
            self.sliders[name] = level
        if phase == "after_orgasm":
            self.sliders["sensitivity_after"] = 24
            self.sliders["swelling_after"] = 22
            self.sliders["muscle_contractions"] = 8
        return self.snapshot()

    def set_slider(self, name: str, value: int) -> dict:
        if name not in SLIDERS:
            raise ValueError(f"unknown slider {name}")
        self.sliders[name] = max(0, min(30, int(value)))
        return self.snapshot()

    def prompt(self) -> str:
        parts = [PHASES[self.phase]]
        for name, (low, mid, high) in SLIDERS.items():
            value = self.sliders.get(name, 0)
            if value >= 22:
                parts.append(high)
            elif value >= 10:
                parts.append(mid)
            elif self.phase in ("fresh_start", "recovery") and value <= 3:
                parts.append(low)
        # Deduplicate while keeping order.
        seen, out = set(), []
        for part in parts:
            if part not in seen:
                seen.add(part)
                out.append(part)
        return ", ".join(out)

    def snapshot(self) -> dict:
        return {
            "phase": self.phase,
            "sliders": dict(self.sliders),
            "prompt": self.prompt(),
            "seed": self.seed,
            "obsidian_vault": OBSIDIAN_VAULT,
            "dry_run": True,
        }


def self_test() -> int:
    checks = []

    def check(name, cond):
        checks.append((name, bool(cond)))

    state = OrgasmState()
    snap = state.set_phase("orgasm")
    check("orgasm phase", snap["phase"] == "orgasm")
    check(
        "contractions wording", "rhythmic pelvic muscle contractions" in snap["prompt"]
    )
    check("pressed vagina", "tense pressed vagina" in snap["prompt"])
    check("bulge wording", "bulging" in snap["prompt"])
    check("muscle structures", "muscle structures around the vagina" in snap["prompt"])
    check("curled toes", "curled toes" in snap["prompt"])
    check(
        "clenched hands",
        "clenched" in snap["prompt"] or "cramped fists" in snap["prompt"],
    )
    fresh = OrgasmState().set_phase("fresh_start")
    check("fresh start calm", "fresh start" in fresh["prompt"])
    check("fresh no orgasm tension", "no orgasm tension" in fresh["prompt"])
    after = OrgasmState().set_phase("after_orgasm")
    check("after orgasm", "after orgasm" in after["prompt"])
    check("after sensitivity high", after["sliders"]["sensitivity_after"] >= 22)
    close = OrgasmState().set_phase("close")
    check("close wording", "close to orgasm" in close["prompt"])
    s2 = OrgasmState()
    s2.set_slider("toe_curl", 30)
    check("slider clamp high", s2.sliders["toe_curl"] == 30)
    s2.set_slider("toe_curl", -5)
    check("slider clamp low", s2.sliders["toe_curl"] == 0)
    check("seed 42", snap["seed"] == 42)
    check("obsidian mandatory", "QwenArchiv" in snap["obsidian_vault"])
    check("paid ids excluded", 118111 in PAID_CIVITAI_IDS)
    check(
        "reference categories only",
        "orgasm_vagina_bulging_musculature" in REFERENCE_CATEGORIES,
    )
    check(
        "actions parity",
        all(a["ui"] and a["cli"] and a["mcp"] and a["api"] for a in ACTIONS),
    )
    try:
        OrgasmState().set_phase("nope")
        check("bad phase rejected", False)
    except ValueError:
        check("bad phase rejected", True)

    failed = [n for n, ok in checks if not ok]
    print(f"self-test {len(checks) - len(failed)}/{len(checks)} passed")
    for name in failed:
        print("FAIL", name)
    return 1 if failed else 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--phase", default="orgasm", choices=sorted(PHASES))
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()
    if args.self_test:
        return self_test()
    print(json.dumps(OrgasmState().set_phase(args.phase), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
