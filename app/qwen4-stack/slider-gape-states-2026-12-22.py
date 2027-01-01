#!/usr/bin/env python3
"""Gape states for the Slider Character Editor (AI Suite).

Three distinct open-view states for an adult subject:
1. orgasm_gape - orgasm moment, gaping while rhythmic contractions
   press the flesh outward/inward, bulging vaginal musculature,
   no clear view to the cervix because contracting flesh fills it.
2. unaroused_open_cervix - not aroused, relaxed open view deep
   inside, vaginal canal visible all the way back to the cervix,
   no swelling, no contraction.
3. swollen_deep_gape - the middle state: visible swelling in the
   flesh, engorged walls, and still a deep gape with depth visible.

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

STATES = {
    "orgasm_gape": {
        "label_de": "Orgasmus-Gape, Kontraktionen drücken das Fleisch",
        "prompt": (
            "open view inside at the orgasm moment, gaping while rhythmic "
            "pelvic-floor contractions press the flesh, bulging vaginal "
            "musculature, contracting walls filling the opening, ridged "
            "flesh texture, no clear view to the cervix because the "
            "contracting flesh presses into the canal"
        ),
        "defaults": {
            "gape_depth": 22,
            "contraction": 28,
            "swelling": 20,
            "cervix_visibility": 0,
            "flesh_pressing": 28,
        },
    },
    "unaroused_open_cervix": {
        "label_de": "Nicht erregt, offen bis zur Cervix sichtbar",
        "prompt": (
            "relaxed unaroused open view deep inside, vaginal canal "
            "visible all the way back to the cervix, cervix clearly "
            "visible at the back, calm smooth walls, no swelling, "
            "no contraction, fresh untouched look"
        ),
        "defaults": {
            "gape_depth": 26,
            "contraction": 0,
            "swelling": 0,
            "cervix_visibility": 30,
            "flesh_pressing": 0,
        },
    },
    "swollen_deep_gape": {
        "label_de": "Mitte: Schwellung im Fleisch, trotzdem tiefer Gape",
        "prompt": (
            "deep gaping open view with visibly swollen engorged flesh, "
            "puffy swollen vaginal walls, deep gape still visible "
            "between the swollen flesh, glossy wet interior, depth "
            "visible despite the swelling"
        ),
        "defaults": {
            "gape_depth": 26,
            "contraction": 8,
            "swelling": 26,
            "cervix_visibility": 10,
            "flesh_pressing": 12,
        },
    },
}

SLIDERS = {
    "gape_depth": ("Gaping depth", "closed", "open", "deep gaping view inside"),
    "contraction": (
        "Contraction",
        "relaxed",
        "tensing",
        "rhythmic contractions pressing the flesh",
    ),
    "swelling": (
        "Swelling",
        "fresh unswollen",
        "engorged",
        "strongly swollen puffy flesh",
    ),
    "cervix_visibility": (
        "Cervix visibility",
        "cervix not visible",
        "canal visible",
        "cervix clearly visible at the back",
    ),
    "flesh_pressing": (
        "Flesh pressing",
        "calm walls",
        "flesh bulging",
        "contracting flesh pressing into the canal",
    ),
    "wall_ridges": (
        "Wall ridges",
        "smooth walls",
        "ridged texture",
        "deep ridges and folds of the vaginal structure",
    ),
    "wetness": ("Wetness", "dry", "wet glossy", "dripping wet"),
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
    # Rules: orgasm contraction blocks cervix view; unaroused has no
    # contraction/swelling; virgin handling lives in health-effects.
    notes = []
    if state == "orgasm_gape" and values["contraction"] >= 20:
        if values["cervix_visibility"] > 0:
            notes.append("cervix view suppressed: contracting flesh fills the canal")
        values["cervix_visibility"] = 0
    if state == "unaroused_open_cervix":
        values["contraction"] = 0
        values["swelling"] = 0
    parts = [STATES[state]["prompt"]]
    parts += [slider_phrase(k, v) for k, v in values.items()]
    return {
        "state": state,
        "values": values,
        "notes": notes,
        "prompt": ", ".join(parts),
        "seed": SEED_DEFAULT,
        "obsidian_vault": OBSIDIAN_VAULT,
        "dry_run": True,
    }


ACTIONS = [
    {
        "id": f"gape.{name}",
        "ui": True,
        "cli": True,
        "mcp": True,
        "api": True,
        "safety": "read",
    }
    for name in STATES
] + [
    {
        "id": "gape.list_states",
        "ui": True,
        "cli": True,
        "mcp": True,
        "api": True,
        "safety": "read",
    },
    {
        "id": "gape.build_prompt",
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

    check("three states", len(STATES) == 3)
    org = build_prompt("orgasm_gape", {"cervix_visibility": 30})
    check(
        "orgasm cervix suppressed",
        org["values"]["cervix_visibility"] == 0 and org["notes"],
    )
    check("orgasm contraction high", org["values"]["contraction"] >= 20)
    check("orgasm flesh pressing", "press" in org["prompt"])
    un = build_prompt("unaroused_open_cervix", {"contraction": 30, "swelling": 30})
    check("unaroused no contraction", un["values"]["contraction"] == 0)
    check("unaroused no swelling", un["values"]["swelling"] == 0)
    check("unaroused cervix visible", "cervix clearly visible" in un["prompt"])
    mid = build_prompt("swollen_deep_gape")
    check("middle swelling", mid["values"]["swelling"] >= 20)
    check("middle deep gape", mid["values"]["gape_depth"] >= 20)
    check("seed 42", mid["seed"] == 42)
    check("obsidian mandatory", "QwenArchiv" in mid["obsidian_vault"])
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
    p.add_argument("--state", choices=sorted(STATES), default="swollen_deep_gape")
    p.add_argument("--self-test", action="store_true")
    p.add_argument("--json", action="store_true")
    args = p.parse_args(argv)
    if args.self_test:
        return self_test()
    result = build_prompt(args.state)
    print(json.dumps(result, indent=2) if args.json else result["prompt"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
