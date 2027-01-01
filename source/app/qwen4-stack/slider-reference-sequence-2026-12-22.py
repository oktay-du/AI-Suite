#!/usr/bin/env python3
"""Reference-sequence states for the Slider Character Editor (AI Suite).

Abstract sequence categories derived from reference material without
copying image content, identities, filenames, or scene details:

1. fresh_closed - calm, closed, fresh starting state.
2. toy_insertion - a smooth toy being inserted.
3. lube_application - lubricant being applied before or during use.
4. open_deep_view - open view with cervix and rugae visible.
5. swollen_after - swollen, glossy after-state.
6. muscle_bulge - strong pelvic-floor tension and outward bulging.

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
REFERENCE_POLICY = (
    "abstract categories only; do not copy image content, identity, "
    "filenames, watermarks, room details, or exact poses from references"
)

SEQUENCE = (
    "fresh_closed",
    "toy_insertion",
    "lube_application",
    "open_deep_view",
    "swollen_after",
    "muscle_bulge",
)

STATES = {
    "fresh_closed": {
        "label_de": "Frisch und geschlossen",
        "phase": "beginning",
        "prompt": (
            "fresh closed starting state, calm relaxed anatomy, natural "
            "closed slit, unswollen tissue, no insertion, no gaping"
        ),
        "defaults": {
            "openness": 2,
            "insertion_depth": 0,
            "lubricant": 2,
            "cervix_visibility": 0,
            "rugae_visibility": 0,
            "swelling": 0,
            "muscle_tension": 3,
            "wetness": 3,
        },
    },
    "toy_insertion": {
        "label_de": "Toy wird eingeführt",
        "phase": "action",
        "prompt": (
            "smooth toy being inserted, controlled insertion depth, "
            "tissue stretching around the toy, hand guiding the toy, "
            "visible contact and pressure at the entrance"
        ),
        "defaults": {
            "openness": 18,
            "insertion_depth": 20,
            "lubricant": 14,
            "cervix_visibility": 0,
            "rugae_visibility": 8,
            "swelling": 10,
            "muscle_tension": 14,
            "wetness": 16,
        },
    },
    "lube_application": {
        "label_de": "Gleitgel wird aufgetragen",
        "phase": "preparation",
        "prompt": (
            "lubricant being applied, clear glossy gel on the tissue, "
            "wet reflective surface, a visible strand or droplet of gel, "
            "prepared slick entrance"
        ),
        "defaults": {
            "openness": 8,
            "insertion_depth": 0,
            "lubricant": 28,
            "cervix_visibility": 0,
            "rugae_visibility": 4,
            "swelling": 4,
            "muscle_tension": 6,
            "wetness": 28,
        },
    },
    "open_deep_view": {
        "label_de": "Offene tiefe Ansicht, Cervix und Rugae",
        "phase": "open_view",
        "prompt": (
            "open deep view inside, vaginal canal visible toward the back, "
            "cervix visible in the depth, ridged rugae and folded inner "
            "walls clearly visible, glossy inner tissue"
        ),
        "defaults": {
            "openness": 28,
            "insertion_depth": 0,
            "lubricant": 18,
            "cervix_visibility": 28,
            "rugae_visibility": 28,
            "swelling": 12,
            "muscle_tension": 8,
            "wetness": 22,
        },
    },
    "swollen_after": {
        "label_de": "Geschwollener After-State",
        "phase": "after",
        "prompt": (
            "swollen after-state, puffy engorged tissue, glossy wet "
            "surface, flushed color, relaxed opening after use, "
            "soft swollen folds"
        ),
        "defaults": {
            "openness": 16,
            "insertion_depth": 0,
            "lubricant": 16,
            "cervix_visibility": 6,
            "rugae_visibility": 16,
            "swelling": 28,
            "muscle_tension": 8,
            "wetness": 24,
        },
    },
    "muscle_bulge": {
        "label_de": "Starke Muskelanspannung und Wölbung",
        "phase": "tension",
        "prompt": (
            "strong pelvic-floor muscle tension, anatomy pressed and "
            "bulging outward, visible muscle structure around the "
            "entrance, contracted tissue, firm raised folds"
        ),
        "defaults": {
            "openness": 10,
            "insertion_depth": 0,
            "lubricant": 12,
            "cervix_visibility": 0,
            "rugae_visibility": 14,
            "swelling": 18,
            "muscle_tension": 30,
            "wetness": 18,
        },
    },
}

SLIDERS = {
    "openness": ("Openness", "closed", "partly open", "wide open deep view"),
    "insertion_depth": (
        "Insertion depth",
        "no insertion",
        "partly inserted",
        "deeply inserted",
    ),
    "lubricant": (
        "Lubricant",
        "no lubricant",
        "glossy lubricant",
        "thick clear lubricant coating",
    ),
    "cervix_visibility": (
        "Cervix visibility",
        "cervix not visible",
        "canal visible",
        "cervix clearly visible in the depth",
    ),
    "rugae_visibility": (
        "Rugae visibility",
        "smooth inner walls",
        "ridged inner walls",
        "deep rugae folds clearly visible",
    ),
    "swelling": (
        "Swelling",
        "fresh unswollen",
        "engorged",
        "strongly swollen puffy tissue",
    ),
    "muscle_tension": (
        "Muscle tension",
        "relaxed muscles",
        "tensing muscles",
        "strong contraction with outward muscle bulge",
    ),
    "wetness": ("Wetness", "dry", "wet glossy", "dripping wet"),
}

TRANSITIONS = {
    ("fresh_closed", "toy_insertion"): "insertion begins from a calm closed state",
    ("fresh_closed", "lube_application"): "lubricant is applied before insertion",
    ("lube_application", "toy_insertion"): "slick prepared tissue, then insertion",
    ("toy_insertion", "open_deep_view"): "toy removed, open deep view remains",
    (
        "toy_insertion",
        "swollen_after",
    ): "after insertion, tissue stays swollen and glossy",
    (
        "open_deep_view",
        "muscle_bulge",
    ): "open view changes into strong muscle contraction",
    ("swollen_after", "muscle_bulge"): "swollen tissue tenses and bulges outward",
    ("muscle_bulge", "fresh_closed"): "tension releases back to a calm closed state",
}


def slider_phrase(name: str, value: int) -> str:
    value = max(0, min(30, int(value)))
    _label, low, mid, high = SLIDERS[name]
    if value <= 3:
        return low
    if value <= 18:
        return mid
    return f"({high}:{1 + (value - 18) / 40:.2f})"


def build_prompt(state: str, overrides: dict | None = None) -> dict:
    if state not in STATES:
        raise ValueError(f"unknown state: {state}")
    values = dict(STATES[state]["defaults"])
    values.update({k: v for k, v in (overrides or {}).items() if k in SLIDERS})
    values = {k: max(0, min(30, int(v))) for k, v in values.items()}
    notes = []
    if state == "fresh_closed":
        values["insertion_depth"] = 0
        values["cervix_visibility"] = 0
        values["rugae_visibility"] = 0
    if state == "toy_insertion" and values["insertion_depth"] == 0:
        values["insertion_depth"] = 12
        notes.append("insertion depth raised: toy insertion needs visible insertion")
    if state == "open_deep_view":
        if values["cervix_visibility"] < 20:
            values["cervix_visibility"] = 20
            notes.append("cervix visibility raised for the deep-view category")
        if values["rugae_visibility"] < 20:
            values["rugae_visibility"] = 20
            notes.append("rugae visibility raised for the deep-view category")
    if state == "muscle_bulge" and values["muscle_tension"] < 24:
        values["muscle_tension"] = 24
        notes.append("muscle tension raised for the bulge category")
    parts = [STATES[state]["prompt"]]
    parts += [slider_phrase(k, v) for k, v in values.items()]
    return {
        "state": state,
        "phase": STATES[state]["phase"],
        "sequence_index": SEQUENCE.index(state),
        "values": values,
        "notes": notes,
        "prompt": ", ".join(parts),
        "seed": SEED_DEFAULT,
        "obsidian_vault": OBSIDIAN_VAULT,
        "reference_policy": REFERENCE_POLICY,
        "dry_run": True,
    }


def build_sequence(states: list[str] | None = None) -> dict:
    selected = list(states or SEQUENCE)
    unknown = [s for s in selected if s not in STATES]
    if unknown:
        raise ValueError(f"unknown states: {unknown}")
    steps = []
    for index, state in enumerate(selected):
        step = build_prompt(state)
        previous = selected[index - 1] if index else None
        step["transition_from_previous"] = (
            TRANSITIONS.get((previous, state), "sequence continues")
            if previous
            else "sequence start"
        )
        steps.append(step)
    return {
        "states": selected,
        "steps": steps,
        "seed": SEED_DEFAULT,
        "obsidian_vault": OBSIDIAN_VAULT,
        "reference_policy": REFERENCE_POLICY,
        "dry_run": True,
    }


ACTIONS = [
    {
        "id": f"reference_sequence.{name}",
        "ui": True,
        "cli": True,
        "mcp": True,
        "api": True,
        "safety": "read",
    }
    for name in SEQUENCE
] + [
    {
        "id": "reference_sequence.list_states",
        "ui": True,
        "cli": True,
        "mcp": True,
        "api": True,
        "safety": "read",
    },
    {
        "id": "reference_sequence.build_prompt",
        "ui": True,
        "cli": True,
        "mcp": True,
        "api": True,
        "safety": "read",
    },
    {
        "id": "reference_sequence.build_sequence",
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

    check("six categories", len(STATES) == 6 and len(SEQUENCE) == 6)
    check(
        "sequence order",
        SEQUENCE[0] == "fresh_closed" and SEQUENCE[-1] == "muscle_bulge",
    )
    fresh = build_prompt(
        "fresh_closed", {"insertion_depth": 30, "cervix_visibility": 30}
    )
    check("fresh closed no insertion", fresh["values"]["insertion_depth"] == 0)
    check("fresh closed no cervix", fresh["values"]["cervix_visibility"] == 0)
    toy = build_prompt("toy_insertion", {"insertion_depth": 0})
    check(
        "toy insertion visible", toy["values"]["insertion_depth"] >= 12 and toy["notes"]
    )
    lube = build_prompt("lube_application")
    check(
        "lube glossy",
        lube["values"]["lubricant"] >= 24 and "lubricant" in lube["prompt"],
    )
    deep = build_prompt(
        "open_deep_view", {"cervix_visibility": 0, "rugae_visibility": 0}
    )
    check("deep cervix raised", deep["values"]["cervix_visibility"] >= 20)
    check("deep rugae raised", deep["values"]["rugae_visibility"] >= 20)
    check(
        "deep prompt cervix rugae",
        "cervix" in deep["prompt"] and "rugae" in deep["prompt"],
    )
    after = build_prompt("swollen_after")
    check("swollen after", after["values"]["swelling"] >= 24)
    muscle = build_prompt("muscle_bulge", {"muscle_tension": 0})
    check("muscle bulge tension", muscle["values"]["muscle_tension"] >= 24)
    sequence = build_sequence()
    check("full sequence steps", len(sequence["steps"]) == 6)
    check("transition recorded", bool(sequence["steps"][1]["transition_from_previous"]))
    check(
        "reference policy no copy",
        "do not copy image content" in sequence["reference_policy"],
    )
    check("seed 42", sequence["seed"] == 42)
    check("obsidian mandatory", "QwenArchiv" in sequence["obsidian_vault"])
    check(
        "actions parity",
        all(a["ui"] and a["cli"] and a["mcp"] and a["api"] for a in ACTIONS),
    )
    check("paid excluded", 3081585 in PAID_CIVITAI_IDS_EXCLUDED)
    failed = [name for name, ok in checks if not ok]
    print(f"self-test {len(checks) - len(failed)}/{len(checks)} passed")
    if failed:
        print("FAILED:", failed)
        return 1
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--state", choices=sorted(STATES), default="open_deep_view")
    parser.add_argument(
        "--sequence",
        action="store_true",
        help="print the full abstract reference sequence",
    )
    parser.add_argument("--self-test", action="store_true")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    if args.self_test:
        return self_test()
    result = build_sequence() if args.sequence else build_prompt(args.state)
    if args.json:
        print(json.dumps(result, indent=2))
    elif args.sequence:
        for step in result["steps"]:
            print(f"{step['sequence_index'] + 1}. {step['state']}: {step['prompt']}")
    else:
        print(result["prompt"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
