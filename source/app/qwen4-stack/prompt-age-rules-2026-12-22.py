"""Prompt age rules: age category once, then plain descriptions only.

English source language. Static planning module only: no GPU work,
no downloads, no deletion, no program start. Seed 42 default,
Obsidian mandatory.

Rule from user (2026-12-22):
- Age / adult / teen / MILF is stated ONCE, at the very beginning of
  the prompt (the subject token). It is never repeated on body parts:
  no "adult face", no "adult butt", no "very soft youthful adult face".
  Repeating the category on every part confuses the model, enlarges
  the category, and can pull a wrong category (e.g. MILF) in from
  memory even when teen / 18 was selected.
- After the subject token, only the important descriptions remain:
  "very soft face, full soft cheeks, bright sparkling eyes" -- the
  concrete traits carry the effect, not repeated restrictions.
- The reverse also holds: if MILF / 35 / older is selected, no
  "youthful face" and no young details are written into the prompt,
  otherwise young traits leak into an older character.
- Memory / Obsidian hits whose age category contradicts the selected
  preset are rejected, never merged in.
- Strong youth imprint still works: subject token once + concrete
  soft/fresh traits with weights + teen LoRA strength + config.
  It does not need the word "adult" or "youthful" on every part.
"""

from __future__ import annotations

import argparse
import json
import re

SEED_DEFAULT = 42
MIN_AGE_YEARS = 18

# The age category lives ONLY in this subject token, once, at the start.
AGE_TOKENS = {
    "teen_18": {"age_years": 18, "token": "18-year-old teen", "young": True},
    "college_teen": {
        "age_years": 20,
        "token": "18-to-22-year-old college teen",
        "young": True,
    },
    "young_adult_25": {"age_years": 25, "token": "25-year-old woman", "young": True},
    "adult_30": {"age_years": 30, "token": "30-year-old woman", "young": False},
    "milf_35": {"age_years": 35, "token": "35-year-old MILF", "young": False},
    "granny_50": {"age_years": 50, "token": "50-year-old granny", "young": False},
    "senior_65": {"age_years": 65, "token": "65-year-old senior woman", "young": False},
}

# Category words that must never appear again after the subject token.
CATEGORY_WORDS = (
    "adult",
    "teen",
    "teenager",
    "milf",
    "granny",
    "middle-aged",
    "mature",
    "youthful",
    "young-looking",
    "young adult",
    "college girl",
    "older woman",
    "senior",
)
# Extra young-detail words stripped for older presets (MILF/35+).
YOUNG_DETAIL_WORDS = (
    "young",
    "youth",
    "fresh-faced",
    "innocent-looking",
    "baby face",
    "dental braces",
    "college",
)

_AGE_RE = re.compile(r"\b\d{1,3}\s*-\s*(?:to\s*-\s*\d{1,3}\s*-\s*)?year-old\b", re.I)
_WEIGHT_RE = re.compile(r"^\((.+):([\d.]+)\)$")


def clean_descriptor(text: str, young: bool) -> str:
    """Strip age-category words from one descriptor, keep the description.

    "very soft youthful adult face" -> "very soft face"
    "firm youthful adult butt"      -> "firm butt"
    Weighted phrases keep their weight: "(soft youthful face:1.3)"
    -> "(soft face:1.3)".
    For older presets young-detail words are removed as well, so no
    young traits leak into a MILF / older character.
    """
    weight = None
    m = _WEIGHT_RE.match(text.strip())
    if m:
        text, weight = m.group(1), m.group(2)
    text = _AGE_RE.sub("", text)
    words = list(CATEGORY_WORDS) + ([] if young else list(YOUNG_DETAIL_WORDS))
    for w in sorted(words, key=len, reverse=True):
        text = re.sub(r"\b" + re.escape(w) + r"\b", "", text, flags=re.I)
    text = re.sub(r"\s+", " ", text).strip(" ,")
    if not text:
        return ""
    return f"({text}:{weight})" if weight else text


def build_prompt(age_preset: str, descriptors, seed: int = SEED_DEFAULT) -> dict:
    """Subject age token once at the start, then cleaned descriptions."""
    preset = AGE_TOKENS.get(age_preset, AGE_TOKENS["teen_18"])
    young = preset["young"]
    cleaned, dropped = [], []
    for d in descriptors or ():
        c = clean_descriptor(str(d), young)
        if c:
            if c not in cleaned:
                cleaned.append(c)
        else:
            dropped.append(d)
    positive = ", ".join([preset["token"], *cleaned])
    return {
        "seed": seed,
        "age_preset": age_preset,
        "age_years": max(MIN_AGE_YEARS, preset["age_years"]),
        "age_token": preset["token"],
        "positive": positive,
        "descriptors": cleaned,
        "dropped_category_only": dropped,
        "rules": [
            "age/adult/teen/MILF only once, in the subject token at the start",
            "no adult face / adult butt / youthful adult face repetitions",
            "after the token only important descriptions, no restrictions",
            "MILF/35/older: no youthful face, no young details",
            "category is never enlarged by descriptors or memory hits",
        ],
    }


def filter_memory_hits(age_preset: str, hits) -> dict:
    """Reject memory/Obsidian hits of a contradicting age category.

    Teen selected -> MILF/mature/35 hits are not integrated.
    MILF/older selected -> teen/youth hits are not integrated.
    """
    preset = AGE_TOKENS.get(age_preset, AGE_TOKENS["teen_18"])
    young = preset["young"]
    banned = (
        ("milf", "mature", "middle-aged", "granny", "35-year", "50-year")
        if young
        else ("teen", "youthful", "young-looking", "18-year", "college")
    )
    kept, rejected = [], []
    for h in hits or ():
        low = str(h).lower()
        (rejected if any(b in low for b in banned) else kept).append(h)
    return {"age_preset": age_preset, "kept": kept, "rejected": rejected}


ACTIONS = (
    {
        "id": "prompt.age_rules_build",
        "ui": True,
        "cli": True,
        "mcp": True,
        "api": True,
        "safety": "read",
    },
    {
        "id": "prompt.age_rules_filter_memory",
        "ui": True,
        "cli": True,
        "mcp": True,
        "api": True,
        "safety": "read",
    },
)


def self_test() -> dict:
    checks = []

    def check(name, cond):
        checks.append({"name": name, "ok": bool(cond)})

    teen = build_prompt(
        "teen_18",
        [
            "very soft youthful adult face",
            "full soft cheeks",
            "firm youthful adult butt",
            "18-year-old adult woman",
            "bright sparkling eyes",
            "adult",
            "glossy healthy hair",
        ],
    )
    check(
        "age token once at start",
        teen["positive"].startswith("18-year-old teen,")
        and teen["positive"].count("18-year-old") == 1
        and teen["positive"].count("teen") == 1,
    )
    check("no adult face/butt repetition", "adult" not in teen["positive"])
    check("no youthful repetition", "youthful" not in teen["positive"])
    check(
        "important descriptions kept",
        "very soft face" in teen["positive"]
        and "firm butt" in teen["positive"]
        and "bright sparkling eyes" in teen["positive"],
    )
    check("category-only parts dropped", "adult" in teen["dropped_category_only"])

    weighted = build_prompt("teen_18", ["(very soft youthful adult face:1.3)"])
    check(
        "weight kept, category stripped", "(very soft face:1.3)" in weighted["positive"]
    )

    milf = build_prompt(
        "milf_35",
        [
            "very soft youthful adult face",
            "well-rounded body",
            "young fresh skin",
            "dental braces",
            "full breasts",
        ],
    )
    check(
        "milf token once at start",
        milf["positive"].startswith("35-year-old MILF,")
        and milf["positive"].count("MILF") == 1,
    )
    check(
        "no youthful/young details for milf",
        "youthful" not in milf["positive"]
        and "young" not in milf["positive"]
        and "teen" not in milf["positive"]
        and "braces" not in milf["positive"],
    )
    check(
        "milf descriptions kept",
        "well-rounded body" in milf["positive"]
        and "very soft face" in milf["positive"],
    )

    mem_teen = filter_memory_hits(
        "teen_18", ["ebony chain", "MILF preset 35-year-old", "mature look"]
    )
    check(
        "milf memory not integrated for teen",
        mem_teen["kept"] == ["ebony chain"] and len(mem_teen["rejected"]) == 2,
    )
    mem_milf = filter_memory_hits(
        "milf_35", ["well-rounded chain", "teen LoRA", "youthful face"]
    )
    check(
        "teen memory not integrated for milf",
        mem_milf["kept"] == ["well-rounded chain"] and len(mem_milf["rejected"]) == 2,
    )

    check("seed 42", teen["seed"] == 42)
    check("age clamped min 18", all(p["age_years"] >= 18 for p in AGE_TOKENS.values()))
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


def main() -> None:
    ap = argparse.ArgumentParser(description="Prompt age rules (static plan only)")
    ap.add_argument(
        "command", choices=("self-test", "plan"), nargs="?", default="self-test"
    )
    ap.add_argument("--preset", default="teen_18")
    args = ap.parse_args()
    if args.command == "self-test":
        print(json.dumps(self_test(), indent=2, ensure_ascii=False))
    else:
        young = AGE_TOKENS.get(args.preset, AGE_TOKENS["teen_18"])["young"]
        demo = (
            [
                "very soft youthful adult face",
                "full soft cheeks",
                "bright sparkling eyes",
                "firm butt",
                "glossy healthy hair",
            ]
            if young
            else ["well-rounded body", "full breasts", "glossy hair"]
        )
        print(json.dumps(build_prompt(args.preset, demo), indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
