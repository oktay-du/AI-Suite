#!/usr/bin/env python3
"""Practice hands, finger counts, intensity and emotions for AI Suite.

English source language. Standard library only. Dry-run planning module:
it builds prompt fragments and UI/CLI/MCP/API action descriptors, it does
not generate images, download models, or start GPU work.

Rules implemented:
- Finger count is selectable per opening: vaginal, oral, anal.
- "4 fingers" means ONE hand with the thumb tucked/folded in; the four
  fingers are never split across two hands.
- Two-hands gaping: 2, 3 or 4 fingers per hand from both hands.
- 5 fingers per hand for gaping is forbidden (the thumb cannot open).
- 3 fingers = index, middle, ring; thumb and little finger free/resting
  outside. 2 fingers prefer middle+ring, rest splayed away.
- 1 finger = one finger of one hand; the other hand may spread/open or
  do something else.
- Combinations across openings, e.g. mouth 2 + anal 3, vaginal 2 + anal 2.
- Toys/objects inserted one-handed or two-handed.
- Intensity dial: softly/slowly/light vs hard/forcefully/extreme/
  hardcore/mercilessly changes grip (few fingers, light contact vs both
  hands, all fingers, visible pressure against resistance/physics).
- Emotions follow intensity: hard = screaming but erotic, pain with
  arousal; soft = dreamy, drooling, smiling, seductive. Selectable
  expression tags/checkboxes: lip bite, tongue out, mouth open, eyes
  rolled back, cross-eyed, etc.
- Seed 42 always active, Obsidian QwenArchiv mandatory, paid Civitai
  IDs excluded.
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import dataclass, field

SEED = 42
OBSIDIAN_VAULT = str(__import__("pathlib").Path.home()) + "\\Obsidian\\QwenArchiv"
PAID_CIVITAI_IDS = {118111, 897413, 2257360, 720280, 3081585}

OPENINGS = ("vaginal", "oral", "anal")

# Which fingers are inserted for a given count on ONE hand.
FINGER_SETS = {
    1: ("index finger",),
    2: ("middle finger", "ring finger"),
    3: ("index finger", "middle finger", "ring finger"),
    4: ("index finger", "middle finger", "ring finger", "little finger"),
    5: ("index finger", "middle finger", "ring finger", "little finger", "thumb"),
}
FREE_FINGERS = {
    1: "the other fingers of that hand curled away, the other hand free to spread her open or do something else",
    2: "thumb, index and little finger splayed away outside",
    3: "thumb and little finger free, resting outside against her skin",
    4: "thumb tucked and folded in against the palm, not inserted",
    5: "whole hand",
}

INTENSITIES = {
    "softly": {
        "level": 1,
        "grip": "held lightly with a few fingers of one hand",
        "physics": "gentle contact, slides in easily, no visible pressure",
        "emotion": "dreamy, smiling, seductive expression",
    },
    "slowly": {
        "level": 2,
        "grip": "guided slowly with one hand, fingertips only",
        "physics": "slow easy entry, relaxed tissue, no resistance",
        "emotion": "dreamy half-closed eyes, soft smile, drooling slightly",
    },
    "lightly": {
        "level": 3,
        "grip": "one hand, loose grip with a few fingers",
        "physics": "light pressure, easy movement",
        "emotion": "seductive look, lip bite, relaxed pleasure",
    },
    "firmly": {
        "level": 5,
        "grip": "one full hand gripping firmly",
        "physics": "visible pressure, tissue stretching around it",
        "emotion": "intense pleasure, mouth open, eyes rolling back",
    },
    "hard": {
        "level": 7,
        "grip": "both hands gripping with all fingers",
        "physics": "strong visible pressure against the resistance of her body, flesh bulging and stretching",
        "emotion": "screaming with erotic pleasure, pain mixed with arousal, not repellent",
    },
    "forcefully": {
        "level": 8,
        "grip": "both hands, all fingers wrapped tight, pushing with body weight",
        "physics": "forceful pressing against physical resistance, deep stretching, gripping flesh",
        "emotion": "screaming, overwhelmed, pain and arousal together, erotic not frightening",
    },
    "extreme": {
        "level": 9,
        "grip": "both hands locked around it, knuckles white",
        "physics": "extreme pressure, maximum stretch, body pushed by the force",
        "emotion": "screaming in ecstasy, eyes rolled back, drooling, total surrender",
    },
    "hardcore": {
        "level": 10,
        "grip": "both hands, all fingers, full force",
        "physics": "hardcore pressure against resistance, flesh gripping and bulging",
        "emotion": "merciless intensity, screaming with arousal, pain as pleasure",
    },
    "mercilessly": {
        "level": 10,
        "grip": "both hands, all fingers, no pause, relentless grip",
        "physics": "relentless force, continuous pressure and stretching",
        "emotion": "overwhelmed screaming, erotic desperation, arousal through pain",
    },
}

EXPRESSION_TAGS = (
    "lip_bite",
    "tongue_out",
    "mouth_open",
    "eyes_rolled_back",
    "cross_eyed",
    "drooling",
    "screaming",
    "smiling",
    "seductive_look",
    "dreamy_eyes",
    "half_closed_eyes",
    "tears_of_pleasure",
    "flushed_cheeks",
    "gasping",
    "moaning",
    "ahegao",
    "pleading_eyes",
    "biting_finger",
)
EXPRESSION_TEXT = {
    "lip_bite": "biting her lower lip",
    "tongue_out": "tongue sticking out",
    "mouth_open": "mouth wide open",
    "eyes_rolled_back": "eyes rolled back",
    "cross_eyed": "cross-eyed from pleasure",
    "drooling": "drooling",
    "screaming": "screaming with pleasure",
    "smiling": "smiling blissfully",
    "seductive_look": "seductive look into the camera",
    "dreamy_eyes": "dreamy unfocused eyes",
    "half_closed_eyes": "half-closed eyes",
    "tears_of_pleasure": "tears of pleasure",
    "flushed_cheeks": "flushed cheeks",
    "gasping": "gasping for breath",
    "moaning": "moaning",
    "ahegao": "ahegao expression",
    "pleading_eyes": "pleading eyes",
    "biting_finger": "biting her own finger",
}


@dataclass
class OpeningPlan:
    opening: str
    fingers: int = 0  # per hand
    hands: int = 1  # 1 or 2
    gaping: bool = False
    toy: str = ""  # toy/object name, empty = fingers only
    toy_hands: int = 1  # 1 or 2 hands holding the toy

    def validate(self) -> list[str]:
        errors = []
        if self.opening not in OPENINGS:
            errors.append(f"unknown opening {self.opening}")
        if not 0 <= self.fingers <= 5:
            errors.append("fingers must be 0..5")
        if self.hands not in (1, 2):
            errors.append("hands must be 1 or 2")
        if self.gaping and self.fingers >= 5:
            errors.append(
                "5 fingers per hand cannot gape: the thumb cannot open, forbidden"
            )
        if self.gaping and self.hands == 2 and self.fingers < 2:
            errors.append("two-hands gaping needs 2, 3 or 4 fingers per hand")
        if self.toy and self.toy_hands not in (1, 2):
            errors.append("toy_hands must be 1 or 2")
        return errors

    def prompt(self) -> str:
        parts = []
        if self.fingers:
            names = " and ".join(FINGER_SETS[self.fingers])
            if self.hands == 2:
                parts.append(
                    f"{self.fingers} fingers from both hands inserted {self.opening}ly "
                    f"({names} of each hand), pulling her open and gaping her, "
                    f"{FREE_FINGERS[self.fingers]}"
                )
            elif self.fingers == 4:
                parts.append(
                    f"4 fingers of one single hand inserted {self.opening}ly, "
                    f"thumb tucked and folded in against the palm, "
                    f"never split across two hands"
                )
            elif self.fingers == 1:
                parts.append(
                    f"one single finger of one hand inserted {self.opening}ly, "
                    f"{FREE_FINGERS[1]}"
                )
            else:
                parts.append(
                    f"{self.fingers} fingers of one hand inserted {self.opening}ly "
                    f"({names}), {FREE_FINGERS[self.fingers]}"
                )
            if self.gaping and self.hands == 1:
                parts.append(
                    f"fingers spreading her {self.opening} opening wide, gaping"
                )
        if self.toy:
            grip = "one hand" if self.toy_hands == 1 else "both hands"
            parts.append(f"{self.toy} inserted {self.opening}ly, held with {grip}")
        return ", ".join(parts)


@dataclass
class PracticePlan:
    openings: list = field(default_factory=list)
    intensity: str = "firmly"
    intensity_slider: int = 15  # 0..30 slider mapped to intensity
    expressions: list = field(default_factory=list)
    seed: int = SEED

    def validate(self) -> list[str]:
        errors = []
        for plan in self.openings:
            errors += plan.validate()
        if self.intensity not in INTENSITIES:
            errors.append(f"unknown intensity {self.intensity}")
        for tag in self.expressions:
            if tag not in EXPRESSION_TAGS:
                errors.append(f"unknown expression tag {tag}")
        if self.seed != SEED:
            errors.append("seed must stay 42 unless user changes it manually")
        return errors

    def prompt(self) -> str:
        errors = self.validate()
        if errors:
            raise ValueError("; ".join(errors))
        spec = INTENSITIES[self.intensity]
        parts = [p.prompt() for p in self.openings if p.prompt()]
        parts.append(f"{self.intensity}, {spec['grip']}, {spec['physics']}")
        parts.append(spec["emotion"])
        parts += [EXPRESSION_TEXT[t] for t in self.expressions]
        return ", ".join(parts)


def intensity_from_slider(value: int) -> str:
    """Slider 0..30 -> intensity word, soft end to merciless end."""
    table = [
        (3, "softly"),
        (6, "slowly"),
        (9, "lightly"),
        (14, "firmly"),
        (19, "hard"),
        (23, "forcefully"),
        (26, "extreme"),
        (28, "hardcore"),
        (30, "mercilessly"),
    ]
    for limit, name in table:
        if value <= limit:
            return name
    return "mercilessly"


ACTIONS = [
    {
        "id": f"practice.{name}",
        "ui": True,
        "cli": True,
        "mcp": True,
        "api": True,
        "safety": safety,
    }
    for name, safety in [
        ("set_fingers", "read"),
        ("set_two_hands_gaping", "read"),
        ("set_combination", "read"),
        ("set_toy_hands", "read"),
        ("set_intensity", "read"),
        ("set_expressions", "read"),
        ("build_prompt", "read"),
        ("save_preset", "confirm"),
        ("bench_seed42", "confirm+gpu_lock"),
        ("obsidian_note", "confirm"),
    ]
]


def self_test() -> int:
    checks = []

    def check(name, cond):
        checks.append((name, bool(cond)))

    four = OpeningPlan("vaginal", fingers=4)
    check(
        "4 fingers one hand thumb tucked",
        "one single hand" in four.prompt()
        and "thumb tucked" in four.prompt()
        and "never split across two hands" in four.prompt(),
    )
    check("4 fingers oral", "orally" in OpeningPlan("oral", 4).prompt())
    check("4 fingers anal", "anally" in OpeningPlan("anal", 4).prompt())
    for n in (2, 3, 4):
        p = OpeningPlan("vaginal", fingers=n, hands=2, gaping=True)
        check(f"two hands gaping {n}", not p.validate() and "both hands" in p.prompt())
    bad = OpeningPlan("vaginal", fingers=5, hands=2, gaping=True)
    check(
        "5 finger gaping forbidden",
        any("thumb cannot open" in e for e in bad.validate()),
    )
    three = OpeningPlan("vaginal", fingers=3).prompt()
    check(
        "3 fingers index middle ring",
        "index finger" in three
        and "middle finger" in three
        and "ring finger" in three
        and "thumb and little finger free" in three,
    )
    two = OpeningPlan("anal", fingers=2).prompt()
    check(
        "2 fingers middle ring splayed",
        "middle finger" in two and "ring finger" in two and "splayed away" in two,
    )
    one = OpeningPlan("vaginal", fingers=1).prompt()
    check(
        "1 finger other hand free",
        "one single finger" in one and "other hand free" in one,
    )
    combo = PracticePlan(openings=[OpeningPlan("oral", 2), OpeningPlan("anal", 3)])
    check(
        "combo mouth2 anal3", "orally" in combo.prompt() and "anally" in combo.prompt()
    )
    combo2 = PracticePlan(openings=[OpeningPlan("vaginal", 2), OpeningPlan("anal", 2)])
    check("combo vaginal2 anal2", combo2.prompt().count("middle finger") == 2)
    toy1 = OpeningPlan("vaginal", toy="dildo", toy_hands=1).prompt()
    toy2 = OpeningPlan("vaginal", toy="dildo", toy_hands=2).prompt()
    check("toy one hand", "held with one hand" in toy1)
    check("toy two hands", "held with both hands" in toy2)
    hard = PracticePlan(
        openings=[OpeningPlan("vaginal", toy="dildo", toy_hands=2)],
        intensity="forcefully",
    ).prompt()
    check(
        "forcefully both hands pressure",
        "both hands" in hard
        and "resistance" in hard
        and "screaming" in hard
        and "arousal" in hard,
    )
    soft = PracticePlan(
        openings=[OpeningPlan("vaginal", toy="dildo", toy_hands=1)], intensity="softly"
    ).prompt()
    check("softly few fingers dreamy", "few fingers" in soft and "dreamy" in soft)
    for word in ("extreme", "hardcore", "mercilessly", "slowly"):
        check(
            f"intensity {word}",
            word
            in PracticePlan(
                openings=[OpeningPlan("vaginal", 2)], intensity=word
            ).prompt(),
        )
    expr = PracticePlan(
        openings=[OpeningPlan("oral", 2)],
        expressions=[
            "lip_bite",
            "tongue_out",
            "mouth_open",
            "eyes_rolled_back",
            "cross_eyed",
        ],
    ).prompt()
    check(
        "expression tags",
        all(
            s in expr
            for s in (
                "biting her lower lip",
                "tongue sticking out",
                "mouth wide open",
                "eyes rolled back",
                "cross-eyed",
            )
        ),
    )
    check("slider soft", intensity_from_slider(0) == "softly")
    check("slider merciless", intensity_from_slider(30) == "mercilessly")
    check(
        "actions parity",
        all(a["ui"] and a["cli"] and a["mcp"] and a["api"] for a in ACTIONS),
    )
    check("seed 42", SEED == 42)
    check("paid ids excluded", 118111 in PAID_CIVITAI_IDS)
    failed = [n for n, ok in checks if not ok]
    print(f"self-test {len(checks) - len(failed)}/{len(checks)} passed")
    for name in failed:
        print(f"FAIL {name}")
    return 1 if failed else 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "command", nargs="?", default="plan", choices=["plan", "self-test", "actions"]
    )
    parser.add_argument("--intensity", default="firmly", choices=sorted(INTENSITIES))
    args = parser.parse_args(argv)
    if args.command == "self-test":
        return self_test()
    if args.command == "actions":
        print(json.dumps(ACTIONS, indent=2))
        return 0
    demo = PracticePlan(
        openings=[
            OpeningPlan("vaginal", fingers=3, hands=2, gaping=True),
            OpeningPlan("oral", fingers=2),
        ],
        intensity=args.intensity,
        expressions=["lip_bite", "eyes_rolled_back"],
    )
    print(
        json.dumps(
            {"seed": SEED, "obsidian": OBSIDIAN_VAULT, "prompt": demo.prompt()},
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
