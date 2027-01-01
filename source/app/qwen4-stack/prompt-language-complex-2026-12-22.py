"""Complex prompt language: context diluters, standalone tags, reinforcement.

English source language. Static planning/registry module only: no GPU work,
no downloads, no deletion, no program start, no web fetch. Runtime generation
stays a confirmed Suite action behind the GPU lock.

Rules requested by user:
1. Diluters are context-dependent. "beautiful", "perfect body", "elegant"
   fit a high-class escort, but must NOT soften a prostitute, ugly, fat or
   used-up context. In those contexts the raw/degrading wording wins.
2. Diluters that no longer fit into the sentence without diluting the
   concrete details are appended as standalone tags instead of being woven
   into the text.
3. "woman", "adult" and the age appear exactly once, in the subject token
   at the start. Later descriptors never repeat them ("adult face" and
   similar generalisations are stripped, they only water the category down).
4. Degrading language (fat, used up, worn out, ...) and virgin/unused
   details are first-class synonym families with their own slots.
5. The language is much more complex: subordinate clauses, participial
   phrases, appositions, contrast constructions and metaphors as ADDITIONAL
   reinforcement, never as the first/only wording. Concrete synonyms first,
   paraphrase/metaphor second, standalone tag last.
6. Category once at the start, then reinforced with synonyms at several
   places, derived from slider values. Youth synonyms never enter a
   MILF/mature prompt and vice versa. Every character is 18-99; "teen"
   always expands to the 18-year-old subject token, "college teen" to
   18-to-22, MILF to 35, granny to 50.
"""

from __future__ import annotations

import argparse
import json
import re

SEED_DEFAULT = 42
OBSIDIAN_REQUIRED = True
REAL_RANGE = (0, 30)
ANIMATED_RANGE = (-10, 50)

# ---------------------------------------------------------------------------
# Subject tokens: age / woman / adult exactly once, here and nowhere else.
# ---------------------------------------------------------------------------
SUBJECT_TOKENS = {
    "teen": "18-year-old teen",
    "college_teen": "18-to-22-year-old college teen",
    "young": "22-year-old woman",
    "woman": "25-year-old woman",
    "milf": "35-year-old MILF",
    "mature": "42-year-old mature woman",
    "granny": "50-year-old granny",
    "senior": "65-year-old senior woman",
}
YOUTH_CATEGORIES = {"teen", "college_teen", "young"}
MATURE_CATEGORIES = {"milf", "mature", "granny", "senior"}

# Words that may only occur in the subject token. Any later occurrence in a
# descriptor is stripped so the category is not widened/watered down.
SINGLE_USE_WORDS = ("woman", "women", "adult", "female")
AGE_PATTERN = re.compile(r"\b\d{2}(?:-to-\d{2})?-year-old\b", re.IGNORECASE)

# Vague generalisations that dilute concrete details; removed and reported.
VAGUE_GENERALISATIONS = (
    "beautiful body",
    "nice figure",
    "attractive body",
    "pretty body",
    "good body",
    "nice body",
    "sexy body",
    "hot body",
    "lovely figure",
)

# ---------------------------------------------------------------------------
# Diluters: softening/glamour words. Context decides whether they may appear.
# tier: how strongly the word glamourises. contexts: where it fits.
# ---------------------------------------------------------------------------
DILUTERS = {
    "beautiful": {
        "tier": 3,
        "contexts": {"glamour", "escort", "model", "elegant", "romantic"},
    },
    "gorgeous": {"tier": 3, "contexts": {"glamour", "escort", "model", "elegant"}},
    "stunning": {"tier": 3, "contexts": {"glamour", "escort", "model", "elegant"}},
    "breathtaking": {"tier": 3, "contexts": {"glamour", "escort", "model", "romantic"}},
    "perfect body": {"tier": 3, "contexts": {"glamour", "escort", "model", "athletic"}},
    "flawless skin": {"tier": 3, "contexts": {"glamour", "escort", "model", "elegant"}},
    "elegant": {"tier": 2, "contexts": {"escort", "elegant", "business", "romantic"}},
    "sophisticated": {"tier": 2, "contexts": {"escort", "elegant", "business"}},
    "classy": {"tier": 2, "contexts": {"escort", "elegant", "business"}},
    "refined": {"tier": 2, "contexts": {"escort", "elegant", "romantic"}},
    "graceful": {"tier": 2, "contexts": {"elegant", "romantic", "athletic"}},
    "radiant": {"tier": 2, "contexts": {"glamour", "romantic", "elegant"}},
    "glowing": {"tier": 1, "contexts": {"glamour", "romantic", "natural", "youth"}},
    "pretty": {
        "tier": 1,
        "contexts": {"romantic", "natural", "youth", "girl_next_door"},
    },
    "cute": {"tier": 1, "contexts": {"youth", "natural", "girl_next_door"}},
    "lovely": {"tier": 1, "contexts": {"romantic", "natural", "elegant"}},
    "soft": {"tier": 1, "contexts": {"natural", "romantic", "youth", "soft"}},
    "fresh": {"tier": 1, "contexts": {"youth", "natural", "romantic"}},
    "pure": {"tier": 2, "contexts": {"virgin", "romantic", "youth"}},
    "innocent look": {"tier": 2, "contexts": {"virgin", "youth", "romantic"}},
    "untouched look": {"tier": 2, "contexts": {"virgin"}},
    "expensive look": {"tier": 2, "contexts": {"escort", "glamour", "business"}},
    "luxury styling": {"tier": 2, "contexts": {"escort", "glamour", "business"}},
    "polished": {"tier": 2, "contexts": {"escort", "business", "elegant", "model"}},
    "immaculate": {"tier": 3, "contexts": {"escort", "glamour", "model"}},
    "pristine": {"tier": 2, "contexts": {"virgin", "glamour", "model"}},
}

# Contexts where glamour diluters are forbidden: they would contradict the
# requested raw/degrading/ugly look and dilute it.
RAW_CONTEXTS = {
    "prostitute",
    "ugly",
    "fat",
    "used_up",
    "degrading",
    "amateur_raw",
    "street",
}

# ---------------------------------------------------------------------------
# Archetype/context profiles: which diluter contexts fit, which raw families
# reinforce, and which words are hard-blocked.
# ---------------------------------------------------------------------------
CONTEXT_PROFILES = {
    "high_class_escort": {
        "diluter_contexts": {"escort", "glamour", "elegant", "business"},
        "reinforce": (
            "expensive styling",
            "luxury hotel setting",
            "designer dress",
            "immaculate makeup",
            "confident poised posture",
        ),
        "blocked": ("cheap", "street", "used up", "worn out", "fat", "ugly"),
    },
    "prostitute": {
        "diluter_contexts": set(),
        "reinforce": (
            "cheap street styling",
            "heavy smeared makeup",
            "tired street look",
            "worn cheap clothes",
            "hard street expression",
        ),
        "blocked": (
            "beautiful",
            "elegant",
            "classy",
            "perfect body",
            "flawless skin",
            "sophisticated",
            "refined",
            "immaculate",
            "expensive look",
        ),
    },
    "ugly": {
        "diluter_contexts": set(),
        "reinforce": (
            "plain unattractive face",
            "awkward proportions",
            "dull skin",
            "unflattering styling",
            "crooked teeth",
        ),
        "blocked": (
            "beautiful",
            "gorgeous",
            "stunning",
            "pretty",
            "cute",
            "perfect body",
            "flawless skin",
            "radiant",
        ),
    },
    "fat": {
        "diluter_contexts": set(),
        "reinforce": (
            "fat body",
            "heavy belly",
            "thick fat thighs",
            "double chin",
            "rolls of fat",
            "built like a fridge",
        ),
        "blocked": ("perfect body", "flawless skin", "slim", "petite", "athletic"),
    },
    "used_up": {
        "diluter_contexts": set(),
        "reinforce": (
            "used up look",
            "worn out body",
            "tired worn face",
            "loose worn look",
            "exhausted expression",
        ),
        "blocked": (
            "beautiful",
            "perfect body",
            "flawless skin",
            "pure",
            "innocent look",
            "untouched look",
            "pristine",
            "fresh",
        ),
    },
    "virgin": {
        "diluter_contexts": {"virgin", "romantic", "youth"},
        "reinforce": (
            "virgin look",
            "unused untouched look",
            "shy inexperienced expression",
            "tight unused look",
            "nervous innocent styling",
        ),
        "blocked": ("used up", "worn out", "experienced look", "loose worn look"),
    },
    "model": {
        "diluter_contexts": {"model", "glamour", "elegant"},
        "reinforce": ("runway posture", "studio lighting", "editorial styling"),
        "blocked": ("ugly", "used up", "cheap"),
    },
    "girl_next_door": {
        "diluter_contexts": {"natural", "romantic", "girl_next_door", "youth"},
        "reinforce": ("natural makeup", "casual home styling", "warm smile"),
        "blocked": ("expensive look", "used up", "degrading"),
    },
    "businesswoman": {
        "diluter_contexts": {"business", "elegant"},
        "reinforce": ("tailored suit", "office setting", "confident posture"),
        "blocked": ("cheap", "used up"),
    },
}

# ---------------------------------------------------------------------------
# Degrading / raw families and virgin/unused families, per slot.
# Concrete wording first; metaphors are additional reinforcement only.
# ---------------------------------------------------------------------------
DEGRADING_FAMILIES = {
    "fat": {
        "body": (
            "fat body",
            "obese heavy body",
            "massively overweight figure",
            "huge fat belly hanging over",
            "rolls of fat at the waist",
        ),
        "face": ("fat round face", "heavy double chin", "puffy fat cheeks"),
        "butt": (
            "huge fat ass",
            "wide fat butt cheeks pressing together",
            "sagging fat butt",
            "ass wide like a fridge door",
        ),
        "thighs": (
            "thick fat thighs rubbing together",
            "thighs thick like truck tires",
        ),
        "metaphor": (
            "built like a fridge",
            "built like a double-door fridge",
            "wide-load figure",
            "dump truck ass",
            "backed up like a truck",
            "body like a beach ball",
            "built like a brick house",
        ),
    },
    "used_up": {
        "body": ("used up body", "worn out loose body", "tired sagging figure"),
        "face": (
            "worn out tired face",
            "used up exhausted expression",
            "heavy tired eyes",
            "smeared makeup",
        ),
        "anatomy": ("loose worn look", "stretched used look", "gaping worn look"),
        "skin": ("dull worn skin", "stretch marks and loose skin"),
        "metaphor": ("worn out like an old mattress", "used up and tired looking"),
    },
    "cheap": {
        "styling": (
            "cheap tacky clothes",
            "cheap plastic heels",
            "gaudy cheap jewelry",
        ),
        "makeup": ("cheap heavy makeup", "smeared lipstick", "overdone cheap eyeliner"),
        "setting": ("cheap motel room", "dim street corner light"),
    },
    "ugly": {
        "face": (
            "ugly plain face",
            "unattractive crooked features",
            "dull lifeless eyes",
        ),
        "body": ("awkward ungainly body", "unflattering proportions"),
        "skin": ("bad skin with blemishes", "rough uneven skin"),
    },
}

VIRGIN_UNUSED_FAMILIES = {
    "virgin": {
        "face": (
            "virgin innocent face",
            "shy untouched expression",
            "nervous pure look",
        ),
        "body": ("unused untouched body", "tight firm unused figure"),
        "anatomy": (
            "tight unused look",
            "small tight untouched look",
            "closed tight look",
        ),
        "styling": ("modest innocent styling", "plain untouched styling"),
        "metaphor": ("fresh like morning dew", "untouched like fresh snow"),
    },
    "unused": {
        "body": ("unused pristine body", "never touched look"),
        "skin": ("pristine untouched skin", "flawless unused skin"),
        "expression": ("inexperienced shy expression", "hesitant unused look"),
    },
}

# Standalone tags: appended as single tags when weaving them into the text
# would dilute the concrete details or break the word budget.
STANDALONE_TAGS = (
    "perfect body",
    "beautiful",
    "flawless skin",
    "hourglass figure",
    "dump truck ass",
    "built like a fridge",
    "virgin look",
    "unused look",
    "used up look",
    "fat",
    "thick",
    "petite",
    "doe eyes",
    "long eyelashes",
    "double chin",
    "blushed cheeks",
    "dental braces",
    "nose piercing",
)

# Complex sentence constructions. {core} = concrete synonym phrase,
# {extra} = additional reinforcement (metaphor/apposition), never the lead.
COMPLEX_TEMPLATES = (
    "{core}, {extra}",
    "{core} framed by {extra}",
    "{core}, with {extra} completing the look",
    "{core} while {extra} stays clearly visible",
    "{core}, the kind of look that reads as {extra}",
    "{core} set against {extra}",
    "{core}, accentuated by {extra}",
    "{core} and, beyond that, {extra}",
    "{core}, almost {extra} in effect",
    "{core}, {extra} from every angle",
)
CONTRAST_TEMPLATES = (
    "{core} yet {contrast}",
    "{core} despite {contrast}",
    "{core}, softened only by {contrast}",
    "{core} in sharp contrast to {contrast}",
)

# Slider -> concrete synonym tiers (value thresholds on the 0-30 real scale).
SLIDER_TIERS = {
    "breast_size": (
        (26, "gigantic breasts"),
        (20, "enormous breasts"),
        (12, "big breasts"),
        (6, "full breasts"),
    ),
    "butt_size": (
        (26, "gigantic butt"),
        (20, "enormous butt"),
        (12, "big butt"),
        (6, "full butt"),
    ),
    "hips": ((20, "enormous wide hips"), (12, "wide hips")),
    "thighs": ((20, "enormous thick thighs"), (12, "thick thighs")),
    "belly": ((24, "huge fat belly"), (16, "big soft belly"), (8, "soft belly")),
    "weight": ((24, "fat heavy body"), (16, "thick heavy body")),
    "mons": ((20, "huge puffy mons pubis"), (12, "full mons pubis")),
    "labia": ((20, "huge meat curtains"), (12, "big labia")),
    "clit_size": ((20, "huge protruding clit"), (12, "big clit")),
    "cameltoe": ((20, "pronounced cameltoe"), (12, "visible cameltoe")),
    "eye_size": ((20, "huge doe eyes"), (12, "big doe eyes")),
    "eyelash_length": ((20, "extremely long eyelashes"), (12, "long eyelashes")),
    "double_chin": ((20, "heavy double chin"), (12, "visible double chin")),
    "blushed_cheeks": ((20, "deeply blushed cheeks"), (12, "blushed cheeks")),
    "hair_length": ((24, "extremely long hair"), (16, "very long hair")),
}
# Low-value sliders: small value is the feature.
SLIDER_LOW_TIERS = {
    "waist": ((4, "tiny pinched waist"), (8, "narrow waist")),
    "height": ((4, "very short petite stature"), (8, "short stature")),
    "breast_size": ((3, "flat chest"),),
    "butt_size": ((3, "almost no butt, flat bony butt"),),
}

YOUTH_SYNONYMS = (
    "young face",
    "youthful face",
    "fresh glowing skin",
    "glossy young hair",
    "youthful butt",
    "firm young body",
    "bright sparkling eyes",
    "full soft cheeks",
)
MATURE_SYNONYMS = (
    "womanly face",
    "womanly curves",
    "full womanly butt",
    "mature confident expression",
    "heavy full breasts",
)

ACTIONS = (
    {
        "id": "prompt.build_complex",
        "safety": "read",
        "surfaces": ["ui", "cli", "mcp", "api"],
    },
    {
        "id": "prompt.check_diluters",
        "safety": "read",
        "surfaces": ["ui", "cli", "mcp", "api"],
    },
    {
        "id": "prompt.standalone_tags",
        "safety": "read",
        "surfaces": ["ui", "cli", "mcp", "api"],
    },
)


def clamp_age(age: int) -> int:
    return max(18, min(99, int(age)))


def strip_single_use(text: str, subject: str) -> tuple[str, list[str]]:
    """Remove repeated woman/adult/age and vague generalisations."""
    removed: list[str] = []
    out = text
    for vague in VAGUE_GENERALISATIONS:
        if vague in out.lower():
            out = re.sub(re.escape(vague), "", out, flags=re.IGNORECASE)
            removed.append(vague)
    # Age may only live in the subject token.
    for match in AGE_PATTERN.findall(out):
        if match.lower() not in subject.lower():
            out = out.replace(match, "")
            removed.append(match)
    for word in SINGLE_USE_WORDS:
        # Keep the single occurrence inside the subject token only.
        pattern = re.compile(rf"\b{word}\b\s*", re.IGNORECASE)
        if pattern.search(out):
            out = pattern.sub("", out)
            removed.append(word)
    out = re.sub(r"\s{2,}", " ", out).strip(" ,;")
    out = re.sub(r",\s*,", ",", out)
    return out, removed


def allowed_diluters(context: str) -> list[str]:
    profile = CONTEXT_PROFILES.get(context, {})
    contexts = profile.get("diluter_contexts", set())
    blocked = set(profile.get("blocked", ()))
    if context in RAW_CONTEXTS:
        return []
    return [
        name
        for name, spec in DILUTERS.items()
        if spec["contexts"] & contexts and name not in blocked
    ]


def check_diluters(context: str, requested: list[str]) -> dict:
    allowed = set(allowed_diluters(context))
    kept, suppressed = [], []
    for word in requested:
        (kept if word in allowed else suppressed).append(word)
    return {
        "context": context,
        "kept": kept,
        "suppressed": suppressed,
        "reason": (
            "raw context: glamour diluters would contradict and "
            "dilute the requested look"
            if context in RAW_CONTEXTS
            else "diluter must match the archetype context"
        ),
    }


def slider_phrases(sliders: dict) -> list[str]:
    phrases: list[str] = []
    for key, tiers in SLIDER_TIERS.items():
        value = sliders.get(key)
        if value is None:
            continue
        for threshold, phrase in tiers:
            if value >= threshold:
                phrases.append(phrase)
                break
    for key, tiers in SLIDER_LOW_TIERS.items():
        value = sliders.get(key)
        if value is None:
            continue
        for threshold, phrase in tiers:
            if value <= threshold:
                phrases.append(phrase)
                break
    return phrases


def build_prompt(
    category: str = "woman",
    context: str = "model",
    sliders: dict | None = None,
    traits: list[str] | None = None,
    diluters: list[str] | None = None,
    metaphors: bool = True,
    max_words: int = 90,
    variant: int = 0,
    seed: int = SEED_DEFAULT,
) -> dict:
    """Build a complex prompt. Concrete synonyms first, metaphors additional,
    overflow diluters become standalone tags. Woman/adult/age exactly once."""
    sliders = sliders or {}
    traits = list(traits or [])
    subject = SUBJECT_TOKENS.get(category, SUBJECT_TOKENS["woman"])
    profile = CONTEXT_PROFILES.get(context, {})
    blocked = set(profile.get("blocked", ()))
    suppressed: list[str] = []

    # Category reinforcement synonyms, never mixed across age categories.
    reinforce: list[str] = []
    if category in YOUTH_CATEGORIES:
        reinforce.extend(YOUTH_SYNONYMS[:4])
    elif category in MATURE_CATEGORIES:
        reinforce.extend(MATURE_SYNONYMS[:4])
    reinforce.extend(profile.get("reinforce", ()))
    reinforce.extend(slider_phrases(sliders))

    # Raw / virgin families are context traits, woven in concretely.
    for trait in traits:
        family = DEGRADING_FAMILIES.get(trait) or VIRGIN_UNUSED_FAMILIES.get(trait)
        if family:
            for slot, phrases in family.items():
                if slot == "metaphor":
                    continue
                reinforce.append(phrases[variant % len(phrases)])
            if metaphors and "metaphor" in family:
                # Metaphor only as additional reinforcement after concrete text.
                reinforce.append(family["metaphor"][variant % len(family["metaphor"])])

    # Diluters: context-checked; overflow goes to standalone tags.
    diluter_check = check_diluters(context, diluters or [])
    suppressed.extend(diluter_check["suppressed"])
    kept_diluters = [d for d in diluter_check["kept"] if d not in blocked]

    # Clean every descriptor: no repeated woman/adult/age, no vague filler,
    # no blocked context words, no cross-category youth/mature synonyms.
    cleaned: list[str] = []
    for phrase in reinforce:
        if any(b in phrase.lower() for b in blocked):
            suppressed.append(phrase)
            continue
        if category in MATURE_CATEGORIES and any(
            y in phrase.lower() for y in ("young", "youthful", "teen")
        ):
            suppressed.append(phrase)
            continue
        if category in YOUTH_CATEGORIES and any(
            m in phrase.lower() for m in ("womanly", "mature", "milf")
        ):
            suppressed.append(phrase)
            continue
        text, removed = strip_single_use(phrase, subject)
        suppressed.extend(removed)
        if text and text.lower() not in [c.lower() for c in cleaned]:
            cleaned.append(text)

    # Complex language: pair concrete phrases with additional reinforcement
    # in subordinate/participial constructions instead of a flat tag soup.
    clauses: list[str] = []
    i = 0
    while i < len(cleaned):
        core = cleaned[i]
        if i + 1 < len(cleaned):
            template = COMPLEX_TEMPLATES[(variant + i) % len(COMPLEX_TEMPLATES)]
            clauses.append(template.format(core=core, extra=cleaned[i + 1]))
            i += 2
        else:
            clauses.append(core)
            i += 1

    body = ", ".join(clauses)
    # Weave diluters in only while the word budget holds; the rest become
    # standalone tags so they cannot dilute the concrete details.
    standalone: list[str] = []
    woven: list[str] = []
    for diluter in kept_diluters:
        candidate = f"{subject}, {diluter}, {body}" if body else f"{subject}, {diluter}"
        if len(candidate.split()) <= max_words:
            woven.append(diluter)
        else:
            standalone.append(diluter)
    # Perfect-body class tags prefer standalone form when text is already rich.
    if len(body.split()) > 40:
        moved = [d for d in woven if d in STANDALONE_TAGS]
        woven = [d for d in woven if d not in moved]
        standalone.extend(moved)

    parts = [subject] + woven + ([body] if body else [])
    prompt = ", ".join(parts)
    if standalone:
        prompt = prompt + ", " + ", ".join(f"({tag})" for tag in standalone)

    return {
        "prompt": prompt,
        "subject_token": subject,
        "context": context,
        "category": category,
        "woven_diluters": woven,
        "standalone_tags": standalone,
        "suppressed": sorted(set(suppressed)),
        "seed": seed,
        "obsidian_required": OBSIDIAN_REQUIRED,
        "rules": [
            "woman/adult/age exactly once in the subject token",
            "diluters only where the context allows them",
            "overflow diluters become standalone tags, never dilute details",
            "concrete synonyms first, metaphors additional only",
            "no youth synonyms in mature prompts and vice versa",
        ],
    }


def counts() -> dict:
    return {
        "diluters": len(DILUTERS),
        "contexts": len(CONTEXT_PROFILES),
        "degrading_phrases": sum(
            len(p) for f in DEGRADING_FAMILIES.values() for p in f.values()
        ),
        "virgin_unused_phrases": sum(
            len(p) for f in VIRGIN_UNUSED_FAMILIES.values() for p in f.values()
        ),
        "standalone_tags": len(STANDALONE_TAGS),
        "complex_templates": len(COMPLEX_TEMPLATES) + len(CONTRAST_TEMPLATES),
        "slider_phrases": sum(len(t) for t in SLIDER_TIERS.values())
        + sum(len(t) for t in SLIDER_LOW_TIERS.values()),
    }


def self_test() -> dict:
    checks: list[tuple[str, bool]] = []

    escort = build_prompt(
        "woman", "high_class_escort", diluters=["beautiful", "perfect body", "elegant"]
    )
    checks.append(("escort keeps beautiful", "beautiful" in escort["prompt"]))
    checks.append(("escort keeps perfect body", "perfect body" in escort["prompt"]))

    street = build_prompt(
        "woman", "prostitute", diluters=["beautiful", "perfect body", "elegant"]
    )
    checks.append(
        (
            "prostitute suppresses beautiful",
            "beautiful" not in street["prompt"] and "beautiful" in street["suppressed"],
        )
    )
    checks.append(
        ("prostitute suppresses perfect body", "perfect body" not in street["prompt"])
    )

    ugly = build_prompt("woman", "ugly", diluters=["beautiful", "pretty"])
    checks.append(
        (
            "ugly suppresses glamour diluters",
            "beautiful" not in ugly["prompt"] and "pretty" not in ugly["prompt"],
        )
    )

    fat = build_prompt(
        "milf",
        "fat",
        traits=["fat"],
        sliders={"belly": 28, "butt_size": 28, "weight": 28},
        diluters=["perfect body"],
    )
    checks.append(
        (
            "fat keeps degrading wording",
            "fat" in fat["prompt"] and "perfect body" not in fat["prompt"],
        )
    )
    checks.append(
        (
            "fat metaphor additional",
            "fridge" in fat["prompt"] or "truck" in fat["prompt"],
        )
    )

    used = build_prompt(
        "mature", "used_up", traits=["used_up"], diluters=["beautiful", "pure"]
    )
    checks.append(
        (
            "used up wording present, diluters suppressed",
            "used up" in used["prompt"] and "beautiful" not in used["prompt"],
        )
    )

    virgin = build_prompt(
        "teen",
        "virgin",
        traits=["virgin", "unused"],
        diluters=["pure", "innocent look"],
    )
    checks.append(
        (
            "virgin/unused details present",
            "virgin" in virgin["prompt"] and "unused" in virgin["prompt"],
        )
    )
    checks.append(
        ("teen token is 18 exactly once", virgin["prompt"].count("18-year-old") == 1)
    )

    once = build_prompt("woman", "model", sliders={"breast_size": 28, "butt_size": 28})
    checks.append(
        ("woman exactly once", len(re.findall(r"\bwoman\b", once["prompt"], re.I)) == 1)
    )
    checks.append(
        ("adult never repeated as descriptor", "adult" not in once["prompt"].lower())
    )
    checks.append(("age exactly once", len(AGE_PATTERN.findall(once["prompt"])) == 1))

    milf = build_prompt("milf", "model", sliders={"butt_size": 24})
    checks.append(
        (
            "no youth synonyms in MILF prompt",
            "young" not in milf["prompt"].lower()
            and "youthful" not in milf["prompt"].lower(),
        )
    )
    teen = build_prompt("teen", "model", sliders={"butt_size": 24})
    checks.append(
        (
            "youth synonyms reinforce teen",
            "young face" in teen["prompt"] or "youthful" in teen["prompt"],
        )
    )

    overflow = build_prompt(
        "woman",
        "high_class_escort",
        sliders={
            "breast_size": 28,
            "butt_size": 28,
            "hips": 28,
            "thighs": 28,
            "belly": 20,
            "hair_length": 28,
            "eye_size": 24,
        },
        diluters=[
            "beautiful",
            "perfect body",
            "elegant",
            "gorgeous",
            "stunning",
            "flawless skin",
        ],
        max_words=18,
    )
    checks.append(
        (
            "overflow diluters become standalone tags",
            len(overflow["standalone_tags"]) > 0
            and all(
                f"({t})" in overflow["prompt"] for t in overflow["standalone_tags"]
            ),
        )
    )

    stripped, removed = strip_single_use(
        "very soft youthful adult face, beautiful body", "18-year-old teen"
    )
    checks.append(
        (
            "adult face and vague generalisation stripped",
            "adult" not in stripped and "beautiful body" in removed,
        )
    )

    checks.append(("seed 42 default", once["seed"] == 42))
    checks.append(("age clamped to 18 minimum", clamp_age(12) == 18))
    checks.append(
        (
            "actions parity",
            all(set(a["surfaces"]) == {"ui", "cli", "mcp", "api"} for a in ACTIONS),
        )
    )

    passed = sum(1 for _, ok in checks if ok)
    return {
        "passed": passed,
        "total": len(checks),
        "checks": [{"name": n, "ok": ok} for n, ok in checks],
        "counts": counts(),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--self-test", action="store_true")
    parser.add_argument("--counts", action="store_true")
    parser.add_argument("--category", default="woman")
    parser.add_argument("--context", default="high_class_escort")
    parser.add_argument("--traits", default="")
    parser.add_argument("--diluters", default="beautiful,perfect body,elegant")
    parser.add_argument("--max-words", type=int, default=90)
    args = parser.parse_args()
    if args.self_test:
        print(json.dumps(self_test(), indent=2, ensure_ascii=False))
    elif args.counts:
        print(json.dumps(counts(), indent=2, ensure_ascii=False))
    else:
        result = build_prompt(
            category=args.category,
            context=args.context,
            traits=[t for t in args.traits.split(",") if t],
            diluters=[d.strip() for d in args.diluters.split(",") if d.strip()],
            sliders={"breast_size": 24, "butt_size": 24, "hips": 22},
            max_words=args.max_words,
        )
        print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
