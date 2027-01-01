#!/usr/bin/env python3
"""Health-bar effects, swelling, insertion depth and anatomy details.

English source language. Standard library only. Dry-run planning module:
it builds prompt fragments and action plans, it never generates images,
downloads, deletes or loads models by itself.

Core idea (user, 2026-12-22):
- The health dial (0..100) is the STRENGTH of the state/effects.
- Moving the dial dynamically pre-checks effect checkboxes.
- Afterwards every checkbox can be switched on/off freely, at full or at
  low health, and the dial stays exactly where it is. The dial controls
  how strong the enabled effects are, the checkboxes control which
  effects are shown at all.
- Swelling / wear sliders for genitals, lips and breasts have their own
  dials (pussy pump, arousal) that move without activating other effects.
- Insertion depth up to balls deep / full fist / wrist / elbow deep,
  full object insertion and birthing-object effects.
- Detailed anatomy: cervix visible, spongy G-spot area, vaginal canal
  visible/open, tense or orgasm contraction with ridges, virgin hymen
  stretched and clearly visible, penetrative virgin = broken hymen,
  optionally with blood.
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import dataclass, field

SEED_DEFAULT = 42
OBSIDIAN_VAULT = str(__import__("pathlib").Path.home()) + "\\Obsidian\\QwenArchiv"
PAID_CIVITAI_IDS_EXCLUDED = (118111, 897413, 2257360, 720280, 3081585)

# ---------------------------------------------------------------- health bar
# Dial 0..100 = strength of state. 100 = full health, nothing visible,
# calm, no fear, no pain in face/gesture/posture. 0 = completely injured,
# almost torn apart, collapsed. The dial pre-checks checkboxes, but every
# checkbox stays freely switchable afterwards at any dial value.
HEALTH_EFFECTS = (
    # key, label_en, label_de, auto-on at health <= threshold, prompt at full strength
    ("scratches", "Scratches", "Kratzer", 80, "visible scratches on skin"),
    ("bruises_blue", "Blue bruises", "Blaue Flecken", 75, "blue bruises"),
    (
        "bruises_yellow",
        "Yellow bruises",
        "Gelbe Flecken",
        55,
        "yellow-green fading bruises",
    ),
    ("bruises_black", "Black bruises", "Schwarze Flecken", 40, "dark black bruises"),
    ("blood", "Blood", "Blut", 45, "visible blood"),
    (
        "torn_clothing",
        "Torn clothing",
        "Zerrissene Kleidung",
        65,
        "torn ripped clothing",
    ),
    (
        "fear",
        "Fearful expression",
        "Ängstliche Mimik",
        70,
        "fearful anxious expression",
    ),
    (
        "pain_face",
        "Pain in face",
        "Schmerz im Gesicht",
        60,
        "pain visible in facial expression",
    ),
    (
        "pain_gesture",
        "Pain in gesture",
        "Schmerz in Gestik",
        60,
        "pained gestures, hands clutching",
    ),
    (
        "collapsed_posture",
        "Collapsed posture",
        "Zusammenfallende Haltung",
        35,
        "collapsed slumped posture",
    ),
    ("tears", "Tears", "Tränen", 50, "tears running down cheeks"),
    (
        "smeared_makeup",
        "Smeared makeup",
        "Verschmiertes Make-up",
        65,
        "smeared lipstick and eye makeup",
    ),
    ("rope_marks", "Rope marks", "Seilspuren", 70, "rope marks on wrists and body"),
    ("redness", "Skin redness", "Hautrötung", 85, "reddened skin"),
    (
        "swelling_face",
        "Swollen face/lips",
        "Geschwollenes Gesicht/Lippen",
        45,
        "swollen lips and face",
    ),
)
HEALTH_EFFECT_KEYS = tuple(e[0] for e in HEALTH_EFFECTS)


def auto_checkboxes(health: int) -> dict[str, bool]:
    """Dynamic pre-check when the dial moves. Pure suggestion state."""
    health = max(0, min(100, int(health)))
    if health >= 95:
        return {k: False for k in HEALTH_EFFECT_KEYS}
    return {k: health <= thr for k, _en, _de, thr, _p in HEALTH_EFFECTS}


@dataclass
class HealthState:
    """Dial = strength, checkboxes = which effects show. Independent."""

    health: int = 100
    checkboxes: dict[str, bool] = field(default_factory=lambda: auto_checkboxes(100))
    _dial_touched: bool = False

    def set_dial(self, health: int) -> dict[str, bool]:
        """Moving the dial dynamically re-checks boxes (user can override after)."""
        self.health = max(0, min(100, int(health)))
        self.checkboxes = auto_checkboxes(self.health)
        self._dial_touched = True
        return dict(self.checkboxes)

    def toggle(self, key: str, on: bool | None = None) -> bool:
        """Switch one effect on/off. The dial stays exactly as it is."""
        if key not in HEALTH_EFFECT_KEYS:
            raise KeyError(key)
        self.checkboxes[key] = (not self.checkboxes[key]) if on is None else bool(on)
        return self.checkboxes[key]

    @property
    def strength(self) -> float:
        """0.0 at full health .. 1.0 at health 0. Scales enabled effects."""
        return (100 - self.health) / 100.0

    def prompt_fragments(self) -> list[str]:
        frags: list[str] = []
        if self.health >= 95 and not any(self.checkboxes.values()):
            return [
                "uninjured, calm relaxed expression, no fear, no pain, upright posture"
            ]
        for key, _en, _de, _thr, prompt in HEALTH_EFFECTS:
            if self.checkboxes.get(key):
                # Enabled at full health = light hint; low health = full strength.
                w = 0.35 + 0.65 * self.strength
                frags.append(f"({prompt}:{w:.2f})")
        if self.health <= 5:
            frags.append("(completely injured, almost torn apart, collapsed:1.3)")
        return frags


# ------------------------------------------------- swelling / wear / freshness
SWELLING_AREAS = ("genitals", "lips", "breasts", "anus", "face")
SWELLING_COLORS = ("fresh_natural", "pink", "red", "purple", "dark_purple")
# Own dials: move without activating any other effect.
INDEPENDENT_DIALS = {
    "pussy_pump": "Pussy pump swelling (own dial, no other effects)",
    "arousal": "Arousal (own dial, no other effects)",
    "genital_swelling": "Genital swelling / swollen",
    "lip_swelling": "Lip swelling / swollen lips",
    "breast_swelling": "Breast swelling",
    "wear_loose": "Wear / loose (loose pussy)",
    "freshness": "Fresh and untouched vs used",
}


@dataclass
class SwellingState:
    dials: dict[str, int] = field(
        default_factory=lambda: {k: 0 for k in INDEPENDENT_DIALS}
    )
    color: str = "fresh_natural"  # fresh_natural|pink|red|purple|dark_purple

    def set_dial(self, key: str, value: int) -> int:
        """Independent: setting one dial never touches the others."""
        if key not in INDEPENDENT_DIALS:
            raise KeyError(key)
        self.dials[key] = max(0, min(30, int(value)))
        return self.dials[key]

    def prompt_fragments(self) -> list[str]:
        frags = []
        d = self.dials
        if d["pussy_pump"] > 0:
            frags.append(
                f"(pumped swollen pussy, engorged labia:{0.6 + d['pussy_pump'] / 30:.2f})"
            )
        if d["arousal"] > 0:
            frags.append(f"(highly aroused, engorged:{0.6 + d['arousal'] / 30:.2f})")
        if d["genital_swelling"] > 0:
            frags.append("(swollen genitals, puffy labia)")
        if d["lip_swelling"] > 0:
            frags.append("(swollen lips)")
        if d["breast_swelling"] > 0:
            frags.append("(swollen breasts, puffy areolae)")
        if d["wear_loose"] > 0:
            frags.append(f"(loose used pussy:{0.6 + d['wear_loose'] / 30:.2f})")
        if d["freshness"] > 0:
            frags.append("(fresh untouched, pristine)")
        color_map = {
            "pink": "pink inner flesh",
            "red": "red flushed inner flesh",
            "purple": "purple engorged inner flesh",
            "dark_purple": "dark purple deeply engorged inner flesh",
        }
        if self.color in color_map:
            frags.append(f"({color_map[self.color]})")
        return frags


# ---------------------------------------------------------- insertion depth
INSERTION_DEPTHS = (
    ("none", "None"),
    ("tip", "Tip only"),
    ("half", "Halfway"),
    ("deep", "Deep"),
    ("balls_deep", "Balls deep (toys/objects to the stop)"),
    ("full_insertion", "Full object insertion (completely inside)"),
    ("full_fist", "Full fist inside"),
    ("wrist_deep", "Wrist deep"),
    ("elbow_deep", "Elbow deep"),
    ("birthing", "Birthing object (object emerging)"),
)
INSERTION_KEYS = tuple(k for k, _ in INSERTION_DEPTHS)


@dataclass
class InsertionState:
    depth: str = "none"
    gripping: int = 0  # gripping pussy slider 0..30
    belly_bulge: int = 0  # belly bulge slider 0..30
    object_name: str = ""  # toy/object being inserted
    panties_inside: bool = False  # panties stuffed inside, parts visible
    birthing_object: str = ""

    def prompt_fragments(self) -> list[str]:
        frags = []
        obj = self.object_name or "object"
        depth_map = {
            "tip": f"tip of {obj} just entering",
            "half": f"{obj} halfway inserted",
            "deep": f"{obj} inserted deep",
            "balls_deep": f"({obj} balls deep, pushed in to the very stop:1.3)",
            "full_insertion": f"({obj} fully inserted, completely inside, only base visible:1.3)",
            "full_fist": "(full fist inside, fisting, wrist at entrance:1.3)",
            "wrist_deep": "(fist wrist deep inside:1.35)",
            "elbow_deep": "(arm elbow deep inside:1.4)",
            "birthing": f"(birthing {self.birthing_object or obj}, object emerging from vagina:1.3)",
        }
        if self.depth in depth_map:
            frags.append(depth_map[self.depth])
        if self.gripping > 0:
            frags.append(
                f"(gripping pussy, vaginal walls clenching tightly around {obj}:"
                f"{0.7 + self.gripping / 30:.2f})"
            )
        if self.belly_bulge > 0:
            frags.append(
                f"(visible belly bulge from deep insertion:"
                f"{0.7 + self.belly_bulge / 30:.2f})"
            )
        if self.panties_inside:
            frags.append(
                "(panties stuffed inside vagina, parts of the panties "
                "still visible hanging out:1.2)"
            )
        return frags


# ------------------------------------------------------------------ anatomy
ANATOMY_TOGGLES = {
    "cervix_visible": "cervix visible deep inside the open vaginal canal",
    "gspot_spongy": "spongy fleshy G-spot area on the front vaginal wall",
    "canal_visible": "vaginal canal interior clearly visible",
    "canal_fully_open": "vaginal canal completely open and spread wide",
    "canal_tense": "vagina tense and contracted, walls gripping",
    "orgasm_contraction": (
        "orgasm contraction, vaginal walls clenching in waves, "
        "flesh and ridges of the vaginal structure clearly visible, "
        "no clear view through to the cervix"
    ),
    "vaginal_ridges": "detailed ridges and folds of the vaginal walls (rugae)",
    "inner_flesh_detail": "detailed inner flesh texture, moist glistening walls",
}


@dataclass
class AnatomyState:
    toggles: dict[str, bool] = field(
        default_factory=lambda: {k: False for k in ANATOMY_TOGGLES}
    )
    virgin: bool = False
    penetrative: bool = False  # something penetrative present
    virgin_blood: bool = True  # broken hymen optionally with blood

    def prompt_fragments(self) -> list[str]:
        frags = [
            f"({p}:1.2)" for k, p in ANATOMY_TOGGLES.items() if self.toggles.get(k)
        ]
        if self.virgin and not self.penetrative:
            # Virgin: no open canal/cervix view, hymen stretched and visible.
            frags = [f for f in frags if "cervix" not in f and "canal" not in f]
            frags.append(
                "(virgin, hymen stretched taut and clearly visible "
                "when spread, intact hymen membrane:1.3)"
            )
        if self.virgin and self.penetrative:
            frags.append("(broken hymen, torn hymen remnants visible:1.3)")
            if self.virgin_blood:
                frags.append("(small amount of blood from broken hymen)")
        return frags


# ------------------------------------------------------------------- actions
ACTIONS = (
    "health.set_dial",
    "health.toggle_effect",
    "health.snapshot",
    "swelling.set_dial",
    "swelling.set_color",
    "insertion.set_depth",
    "insertion.set_gripping",
    "insertion.set_belly_bulge",
    "anatomy.toggle",
    "anatomy.set_virgin",
    "prompt.build",
    "preset.save",
)


def action_registry() -> list[dict]:
    return [
        {
            "action": a,
            "ui": True,
            "cli": True,
            "mcp": True,
            "api": True,
            "safety": "read"
            if a.endswith("snapshot") or a == "prompt.build"
            else "confirm",
            "seed": SEED_DEFAULT,
            "obsidian": OBSIDIAN_VAULT,
        }
        for a in ACTIONS
    ]


def build_prompt(
    health: HealthState,
    swelling: SwellingState,
    insertion: InsertionState,
    anatomy: AnatomyState,
) -> str:
    parts = (
        health.prompt_fragments()
        + swelling.prompt_fragments()
        + insertion.prompt_fragments()
        + anatomy.prompt_fragments()
    )
    return ", ".join(parts)


def self_test() -> int:
    checks = []

    def check(name, cond):
        checks.append((name, bool(cond)))

    h = HealthState()
    check("full health calm", "uninjured" in h.prompt_fragments()[0])
    h.set_dial(30)
    check("dial pre-checks blood", h.checkboxes["blood"] is True)
    check("dial pre-checks fear", h.checkboxes["fear"] is True)
    h.toggle("blood", False)
    check("checkbox off, dial stays", h.health == 30 and h.checkboxes["blood"] is False)
    h.set_dial(100)
    check("full health boxes off", not any(h.checkboxes.values()))
    h.toggle("scratches", True)
    check(
        "effect at full health allowed", "scratches" in " ".join(h.prompt_fragments())
    )
    check("dial still 100", h.health == 100)
    h.set_dial(0)
    check("zero almost torn", "almost torn apart" in " ".join(h.prompt_fragments()))

    s = SwellingState()
    s.set_dial("pussy_pump", 25)
    check("pump independent", s.dials["arousal"] == 0 and s.dials["wear_loose"] == 0)
    check("pump prompt", "pumped swollen" in " ".join(s.prompt_fragments()))
    s.color = "purple"
    check("purple flesh", "purple engorged" in " ".join(s.prompt_fragments()))
    s2 = SwellingState()
    s2.set_dial("freshness", 20)
    check("fresh", "fresh untouched" in " ".join(s2.prompt_fragments()))

    i = InsertionState(
        depth="balls_deep",
        object_name="dildo",
        gripping=20,
        belly_bulge=15,
        panties_inside=True,
    )
    ip = " ".join(i.prompt_fragments())
    check("balls deep", "balls deep" in ip)
    check("gripping", "gripping pussy" in ip)
    check("belly bulge", "belly bulge" in ip)
    check("panties inside visible", "panties stuffed inside" in ip)
    for depth in (
        "full_fist",
        "wrist_deep",
        "elbow_deep",
        "full_insertion",
        "birthing",
    ):
        check(f"depth {depth}", bool(InsertionState(depth=depth).prompt_fragments()))

    a = AnatomyState()
    a.toggles["cervix_visible"] = True
    a.toggles["gspot_spongy"] = True
    a.toggles["orgasm_contraction"] = True
    ap = " ".join(a.prompt_fragments())
    check("cervix visible", "cervix visible" in ap)
    check("gspot spongy", "spongy fleshy G-spot" in ap)
    check("orgasm ridges", "ridges of the vaginal structure" in ap)

    v = AnatomyState(virgin=True)
    v.toggles["cervix_visible"] = True
    vp = " ".join(v.prompt_fragments())
    check("virgin hymen stretched", "hymen stretched taut" in vp)
    check("virgin no cervix view", "cervix visible" not in vp)
    v2 = AnatomyState(virgin=True, penetrative=True, virgin_blood=True)
    v2p = " ".join(v2.prompt_fragments())
    check("broken hymen", "broken hymen" in v2p)
    check("virgin blood", "blood from broken hymen" in v2p)

    reg = action_registry()
    check(
        "parity all surfaces",
        all(r["ui"] and r["cli"] and r["mcp"] and r["api"] for r in reg),
    )
    check("seed 42", all(r["seed"] == 42 for r in reg))
    check("paid excluded", 118111 in PAID_CIVITAI_IDS_EXCLUDED)

    failed = [n for n, ok in checks if not ok]
    print(f"self-test {len(checks) - len(failed)}/{len(checks)} passed")
    if failed:
        print("FAILED:", failed)
        return 1
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--self-test", action="store_true")
    ap.add_argument("--health", type=int, default=100)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    if args.self_test:
        return self_test()
    h = HealthState()
    h.set_dial(args.health)
    out = {
        "health": h.health,
        "checkboxes": h.checkboxes,
        "prompt": build_prompt(h, SwellingState(), InsertionState(), AnatomyState()),
        "actions": action_registry(),
        "seed": SEED_DEFAULT,
        "dry_run": True,
    }
    print(json.dumps(out, indent=2, ensure_ascii=False) if args.json else out["prompt"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
