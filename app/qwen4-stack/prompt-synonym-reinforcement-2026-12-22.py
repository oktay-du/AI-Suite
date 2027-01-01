"""Prompt synonym reinforcement: repeat wanted features with synonyms.

English source language. Static planning module only: no GPU work,
no downloads, no deletion, no program start. Seed 42 default,
Obsidian mandatory.

Rule from user (2026-12-22), correcting the earlier age-rules module:
- A category stated once at the start (e.g. "18-year-old teen" or
  "thick") is REINFORCED later in the prompt with synonyms at several
  places, wherever the feature must really come through:
  teen -> "young face", later "youthful butt", later "fresh soft skin";
  thick -> later "big butt", later "enormous breasts", "wide hips".
- The reinforcing synonyms are DERIVED FROM THE SLIDERS: a high
  butt_size slider produces big/huge/enormous butt wording, a high
  breast_size slider produces huge/enormous/gigantic breasts wording,
  a high youth slider produces young/youthful/fresh wording per slot.
  The stronger the slider, the stronger the synonym tier, the higher
  the prompt weight, and the more slots repeat the feature.
- Work with synonyms at multiple places, never with the identical
  phrase copied three times and never with generalizations or limits
  that dilute the feature. "adult" is such a diluting limit word:
  "adult face" / "adult butt" says nothing concrete and washes the
  category out, so it is removed everywhere. Vague generalizers
  ("beautiful body", "nice figure", "attractive", "sexy body") are
  removed for the same reason; concrete synonyms replace them.
- Synonyms must match the selected category: youth synonyms only for
  teen / college teen / young presets, never inside a MILF / older
  prompt (no young details leaking into an older character), and
  MILF synonyms never inside a teen prompt. Thick and slim synonyms
  conflict; the stronger slider wins and the weaker side is reported
  as suppressed instead of both being written into the prompt.
"""

from __future__ import annotations

import argparse
import json
import re

SEED_DEFAULT = 42
MIN_AGE_YEARS = 18

# Category token: stated once at the start, reinforced later by synonyms.
CATEGORY_TOKENS = {
    "teen_18": {"age_years": 18, "token": "18-year-old teen", "family": "youth"},
    "college_teen": {
        "age_years": 20,
        "token": "18-to-22-year-old college teen",
        "family": "youth",
    },
    "young_25": {
        "age_years": 25,
        "token": "25-year-old young woman",
        "family": "youth",
    },
    "woman_30": {"age_years": 30, "token": "30-year-old woman", "family": None},
    "milf_35": {"age_years": 35, "token": "35-year-old MILF", "family": "milf"},
    "granny_50": {"age_years": 50, "token": "50-year-old granny", "family": "milf"},
}

# Diluting generalizations / limits: removed, never written.
# "adult" is the main one: it limits instead of describing.
DILUTERS = (
    "adult",
    "beautiful body",
    "nice figure",
    "attractive",
    "sexy body",
    "gorgeous body",
    "perfect body",
    "nice body",
    "good figure",
    "beautiful woman",
    "pretty woman",
    "normal body",
    "average body",
)

# Synonym families per category. Each family repeats its feature with
# DIFFERENT wording in several slots (face / body / breasts / butt /
# skin / hair), tiered by intensity 1..3 from the driving slider.
SYNONYM_FAMILIES = {
    "youth": {
        "driver_slider": "youth_imprint",
        "slots": {
            "face": ["young face", "youthful face", "very young youthful face"],
            "body": ["youthful body", "young firm body", "very youthful tight body"],
            "butt": ["youthful butt", "young firm butt", "very youthful butt"],
            "skin": ["fresh skin", "youthful glowing skin", "very fresh elastic skin"],
            "hair": [
                "glossy young hair",
                "thick youthful hair",
                "very glossy full hair",
            ],
        },
    },
    "milf": {
        "driver_slider": "milf_imprint",
        "slots": {
            "face": ["womanly face", "mature feminine face", "very womanly face"],
            "body": [
                "womanly curves",
                "mature voluptuous body",
                "very womanly full body",
            ],
            "breasts": [
                "full mature breasts",
                "heavy womanly breasts",
                "very full heavy breasts",
            ],
            "butt": ["full womanly butt", "mature wide butt", "very full womanly butt"],
        },
    },
    "thick": {
        "driver_slider": "thick_weighting",
        "slots": {
            "body": ["thick body", "curvy thick figure", "very thick voluptuous body"],
            "hips": ["wide hips", "very wide thick hips", "enormous wide hips"],
            "thighs": [
                "thick thighs",
                "very thick plump thighs",
                "enormous thick thighs",
            ],
            "belly": ["soft thick belly", "plump soft belly", "very soft thick belly"],
        },
    },
    "slim": {
        "driver_slider": "slim_weighting",
        "slots": {
            "body": ["slim body", "slender slim figure", "very slim petite body"],
            "waist": ["narrow waist", "very narrow slim waist", "tiny waist"],
            "belly": ["flat belly", "very flat toned belly", "flat tight belly"],
            "legs": ["slim legs", "long slender legs", "very slim long legs"],
        },
    },
    "athletic": {
        "driver_slider": "muscle",
        "slots": {
            "body": [
                "athletic body",
                "toned athletic figure",
                "very athletic muscular body",
            ],
            "belly": [
                "toned belly",
                "defined sixpack abs",
                "very defined ripped sixpack",
            ],
            "arms": ["toned arms", "defined arm muscles", "very muscular arms"],
            "butt": [
                "firm athletic butt",
                "muscular round butt",
                "very firm muscular butt",
            ],
        },
    },
    "bbw": {
        "driver_slider": "bbw_weighting",
        "slots": {
            "body": ["BBW body", "plump BBW figure", "very fat BBW body"],
            "belly": ["big soft belly", "huge plump belly", "enormous soft belly"],
            "butt": ["huge BBW butt", "enormous fat butt", "gigantic BBW butt"],
            "breasts": [
                "huge BBW breasts",
                "enormous heavy breasts",
                "gigantic BBW breasts",
            ],
        },
    },
}

# Slider -> concrete synonym tiers. Thresholds on the 0..30 slider
# (animated may exceed 30; tier 3 then also raises the weight).
# This is where "thick" later becomes "big butt" / "enormous breasts".
SLIDER_SYNONYMS = {
    "breast_size": (
        "breasts",
        [
            (12, "big breasts"),
            (20, "huge breasts"),
            (26, "enormous breasts"),
            (30, "gigantic breasts"),
        ],
    ),
    "butt_size": (
        "butt",
        [
            (12, "big butt"),
            (20, "huge butt"),
            (26, "enormous butt"),
            (30, "gigantic butt"),
        ],
    ),
    "hips": (
        "hips",
        [(14, "wide hips"), (22, "very wide hips"), (28, "enormous hips")],
    ),
    "thighs": (
        "thighs",
        [(14, "thick thighs"), (22, "very thick thighs"), (28, "enormous thighs")],
    ),
    "belly": (
        "belly",
        [(14, "soft belly"), (22, "big soft belly"), (28, "huge plump belly")],
    ),
    "waist": (
        "waist",
        [(0, "tiny waist"), (6, "very narrow waist"), (12, "narrow waist")],
    ),  # low value = narrow
    "mons_pubis_size": (
        "anatomy",
        [
            (14, "prominent mons pubis"),
            (22, "big puffy mons pubis"),
            (28, "enormous puffy mons pubis"),
        ],
    ),
    "labia_majora_size": (
        "anatomy",
        [(14, "meaty labia"), (22, "big meaty labia"), (28, "enormous meaty labia")],
    ),
    "labia_minora_size": (
        "anatomy",
        [
            (14, "visible inner labia"),
            (22, "long inner labia"),
            (28, "very long meat curtains"),
        ],
    ),
    "clit_size": (
        "anatomy",
        [(14, "big clit"), (22, "very big clit"), (28, "enormous clit")],
    ),
    "cameltoe": (
        "clothing",
        [(14, "visible cameltoe"), (22, "clear cameltoe"), (28, "pronounced cameltoe")],
    ),
    "eye_size": (
        "face",
        [(14, "big eyes"), (22, "big doe eyes"), (28, "very big round doe eyes")],
    ),
    "eyelash_length": (
        "face",
        [
            (14, "long eyelashes"),
            (22, "very long eyelashes"),
            (28, "extremely long eyelashes"),
        ],
    ),
    "hair_length": (
        "hair",
        [(14, "long hair"), (22, "very long hair"), (28, "extremely long hair")],
    ),
    "double_chin": (
        "face",
        [
            (14, "soft double chin"),
            (22, "clear double chin"),
            (28, "pronounced double chin"),
        ],
    ),
    "blushed_cheeks": (
        "face",
        [(14, "rosy cheeks"), (22, "blushed cheeks"), (28, "strongly blushed cheeks")],
    ),
}
LOW_VALUE_SLIDERS = {"waist"}  # phrase chosen by low value, not high

# Slot order in the final prompt: synonyms land at several places,
# spread over the prompt instead of stacked in one block.
SLOT_ORDER = (
    "face",
    "hair",
    "skin",
    "body",
    "breasts",
    "waist",
    "belly",
    "hips",
    "thighs",
    "legs",
    "arms",
    "butt",
    "anatomy",
    "clothing",
)

CONFLICTS = (("thick", "slim"), ("bbw", "slim"), ("youth", "milf"))


def _tier(value: float) -> int:
    """Slider 0..30 -> synonym tier 0..3 (animated >30 stays tier 3)."""
    if value >= 24:
        return 3
    if value >= 16:
        return 2
    if value >= 8:
        return 1
    return 0


def _weight(value: float) -> float:
    """Stronger slider -> higher prompt weight, capped at 1.45."""
    return round(min(1.45, 1.0 + max(0.0, value - 8) * 0.02), 2)


def strip_diluters(text: str) -> tuple[str, list]:
    """Remove diluting generalizations/limits like 'adult' from a phrase.

    "very soft adult face" -> "very soft face"; the concrete synonym
    reinforcement is added separately, the limit word never returns.
    """
    removed = []
    out = text
    for d in sorted(DILUTERS, key=len, reverse=True):
        new = re.sub(r"\b" + re.escape(d) + r"\b", "", out, flags=re.I)
        if new != out:
            removed.append(d)
            out = new
    out = re.sub(r"\s+", " ", out).strip(" ,")
    return out, removed


def slider_phrase(slider: str, value: float) -> tuple[str, str] | None:
    """Derive the concrete synonym phrase for one slider value."""
    if slider not in SLIDER_SYNONYMS:
        return None
    slot, tiers = SLIDER_SYNONYMS[slider]
    if slider in LOW_VALUE_SLIDERS:
        chosen = None
        for threshold, phrase in tiers:  # ascending: last match <= value
            if value >= threshold:
                chosen = phrase
        if value >= 16:
            return None  # wide waist: no narrow-waist synonym
        return (slot, chosen) if chosen else None
    chosen = None
    for threshold, phrase in tiers:
        if value >= threshold:
            chosen = phrase
    return (slot, chosen) if chosen else None


def build_reinforced_prompt(
    age_preset: str = "teen_18",
    tags=(),
    sliders: dict | None = None,
    descriptors=(),
    seed: int = SEED_DEFAULT,
) -> dict:
    """Category once at the start, synonyms reinforcing it everywhere.

    tags: category tags like "thick", "slim", "athletic", "bbw".
    sliders: 0..30 values; they drive synonym tier, weight and the
    concrete size wording (big butt, enormous breasts, ...).
    descriptors: free phrases; diluters like "adult" are stripped.
    """
    sliders = dict(sliders or {})
    preset = CATEGORY_TOKENS.get(age_preset, CATEGORY_TOKENS["teen_18"])
    families = []
    if preset["family"]:
        families.append(preset["family"])
    for t in tags or ():
        t = str(t).strip().lower()
        if t in SYNONYM_FAMILIES and t not in families:
            families.append(t)

    # Conflict resolution: stronger driver slider wins, weaker suppressed.
    suppressed = []
    for a, b in CONFLICTS:
        if a in families and b in families:
            va = sliders.get(SYNONYM_FAMILIES[a]["driver_slider"], 15)
            vb = sliders.get(SYNONYM_FAMILIES[b]["driver_slider"], 15)
            # Age family always wins over a contradicting tag family.
            if preset["family"] in (a, b):
                loser = b if preset["family"] == a else a
            else:
                loser = b if va >= vb else a
            families.remove(loser)
            suppressed.append(
                {"family": loser, "reason": "conflicts with stronger/selected category"}
            )

    by_slot: dict[str, list] = {}
    used = set()

    def add(slot: str, phrase: str, value: float):
        if not phrase or phrase.lower() in used:
            return
        # Near-duplicates in the SAME slot are skipped ("enormous wide
        # hips" + "very wide hips"); real synonyms in other slots or
        # for another feature ("youthful butt" + "enormous butt",
        # only the noun shared) are kept.
        words = set(phrase.lower().split()) - {"very", "extremely"}
        for existing in by_slot.get(slot, []):
            clean = re.sub(r"^\((.+):[\d.]+\)$", r"\1", existing)
            if len(words & (set(clean.lower().split()) - {"very", "extremely"})) >= 2:
                return
        used.add(phrase.lower())
        w = _weight(value)
        by_slot.setdefault(slot, []).append(f"({phrase}:{w})" if w > 1.05 else phrase)

    # 1) Category synonyms at several places, tier from driver slider.
    for fam in families:
        spec = SYNONYM_FAMILIES[fam]
        value = sliders.get(spec["driver_slider"], 18)
        tier = _tier(value)
        if tier == 0:
            continue
        # Stronger slider -> feature repeated in more slots.
        slots = list(spec["slots"].items())
        take = slots if tier >= 2 else slots[:2]
        for slot, tiers in take:
            add(slot, tiers[tier - 1], value)

    # 2) Concrete size synonyms derived from the individual sliders.
    for slider, value in sliders.items():
        got = slider_phrase(slider, float(value))
        if got:
            add(got[0], got[1], float(value))

    # 3) Free descriptors, diluters stripped, exact duplicates dropped.
    removed_diluters, extra = [], []
    for d in descriptors or ():
        cleaned, removed = strip_diluters(str(d))
        removed_diluters += removed
        if cleaned and cleaned.lower() not in used:
            used.add(cleaned.lower())
            extra.append(cleaned)

    subject = preset["token"]
    tag_tokens = [f for f in families if f != preset["family"]]
    if tag_tokens:
        subject += ", " + ", ".join(tag_tokens)
    ordered = []
    for slot in SLOT_ORDER:
        ordered += by_slot.get(slot, [])
    positive = ", ".join([subject, *ordered, *extra])
    return {
        "seed": seed,
        "age_preset": age_preset,
        "age_years": max(MIN_AGE_YEARS, preset["age_years"]),
        "subject_token": subject,
        "families": families,
        "suppressed_families": suppressed,
        "reinforcement_by_slot": by_slot,
        "removed_diluters": sorted(set(removed_diluters)),
        "positive": positive,
        "rules": [
            "category once at the start, reinforced later with synonyms",
            "synonyms at several places, different wording per slot",
            "synonym tier/weight/repetitions derived from the sliders",
            "thick later becomes big butt / enormous breasts from sliders",
            "no generalizations or limits like adult that dilute features",
            "youth synonyms never in MILF prompts, MILF never in teen",
            "thick vs slim: stronger slider wins, weaker suppressed",
        ],
    }


ACTIONS = [
    {
        "id": "prompt.synonym_reinforce",
        "ui": True,
        "cli": True,
        "mcp": True,
        "api": True,
        "safety": "read",
    },
    {
        "id": "prompt.synonym_plan",
        "ui": True,
        "cli": True,
        "mcp": True,
        "api": True,
        "safety": "read",
    },
    {
        "id": "prompt.strip_diluters",
        "ui": True,
        "cli": True,
        "mcp": True,
        "api": True,
        "safety": "read",
    },
]


def self_test() -> dict:
    checks = []

    def check(name, cond):
        checks.append({"name": name, "ok": bool(cond)})

    # Teen + thick, strong sliders: synonyms reinforce at several places.
    r = build_reinforced_prompt(
        "teen_18",
        tags=["thick"],
        sliders={
            "youth_imprint": 26,
            "thick_weighting": 24,
            "breast_size": 28,
            "butt_size": 27,
            "hips": 24,
        },
        descriptors=["very soft adult face", "beautiful body"],
    )
    p = r["positive"]
    check("teen token once at start", p.startswith("18-year-old teen, thick"))
    check("young face synonym", "young face" in p or "youthful face" in p)
    check("youthful butt synonym", "youthful butt" in p)
    check("thick -> enormous breasts from slider", "enormous breasts" in p)
    check("thick -> enormous butt from slider", "enormous butt" in p)
    check("synonyms in several slots", len(r["reinforcement_by_slot"]) >= 5)
    check("no adult diluter anywhere", "adult" not in p.lower())
    check("diluters reported", "adult" in r["removed_diluters"])
    check("no vague beautiful body", "beautiful body" not in p.lower())
    check("strong slider weighted", ":1." in p)
    check("no near-duplicate hips", p.count("wide hips") == 1)
    check("seed 42", r["seed"] == 42)

    # MILF: no youth synonyms leak in, womanly synonyms reinforce.
    m = build_reinforced_prompt(
        "milf_35",
        tags=["thick"],
        sliders={
            "milf_imprint": 24,
            "thick_weighting": 22,
            "breast_size": 24,
            "butt_size": 24,
        },
    )
    check("milf token", m["positive"].startswith("35-year-old MILF"))
    check("no youthful in milf", "youthful" not in m["positive"])
    check("no young face in milf", "young face" not in m["positive"])
    check("womanly synonym in milf", "womanly" in m["positive"])
    check("milf huge breasts from slider", "huge breasts" in m["positive"])

    # Thick vs slim conflict: stronger slider wins.
    c = build_reinforced_prompt(
        "woman_30",
        tags=["thick", "slim"],
        sliders={
            "thick_weighting": 26,
            "slim_weighting": 10,
            "butt_size": 25,
            "waist": 20,
        },
    )
    check(
        "thick wins conflict", "thick" in c["families"] and "slim" not in c["families"]
    )
    check(
        "slim suppressed reported",
        any(s["family"] == "slim" for s in c["suppressed_families"]),
    )
    check("no slim synonyms after suppression", "slim body" not in c["positive"])

    # Slider tiers escalate the synonym wording.
    check("butt tier big", slider_phrase("butt_size", 14)[1] == "big butt")
    check("butt tier enormous", slider_phrase("butt_size", 27)[1] == "enormous butt")
    check(
        "breast tier gigantic",
        slider_phrase("breast_size", 30)[1] == "gigantic breasts",
    )
    check("small slider no phrase", slider_phrase("butt_size", 5) is None)
    check("narrow waist from low slider", slider_phrase("waist", 3)[1] == "tiny waist")
    check("strip adult", strip_diluters("firm adult butt")[0] == "firm butt")
    check(
        "actions parity",
        all(a["ui"] and a["cli"] and a["mcp"] and a["api"] for a in ACTIONS),
    )
    return {
        "ok": all(c["ok"] for c in checks),
        "checks": checks,
        "passed": sum(c["ok"] for c in checks),
        "total": len(checks),
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument(
        "command", nargs="?", default="self-test", choices=("self-test", "plan")
    )
    ap.add_argument("--age", default="teen_18", choices=tuple(CATEGORY_TOKENS))
    ap.add_argument("--tags", default="thick")
    ap.add_argument(
        "--sliders",
        default="youth_imprint=26,thick_weighting=24,"
        "breast_size=28,butt_size=27,hips=24",
    )
    args = ap.parse_args()
    if args.command == "self-test":
        result = self_test()
        print(json.dumps(result, indent=2, ensure_ascii=False))
        return 0 if result["ok"] else 1
    sliders = {}
    for pair in args.sliders.split(","):
        if "=" in pair:
            k, v = pair.split("=", 1)
            sliders[k.strip()] = float(v)
    print(
        json.dumps(
            build_reinforced_prompt(
                args.age, tags=[t for t in args.tags.split(",") if t], sliders=sliders
            ),
            indent=2,
            ensure_ascii=False,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
