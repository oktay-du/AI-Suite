"""AI Suite UI menus: tabs, Jarvis, automation, slider, prefill, objects,
media and system. English source. Dry-run by default, no GPU work, no deletion.

This module is the menu/navigation contract for the Gradio AI Suite. It does
not start models itself; every action is registered once and exposed with
UI / CLI / MCP / API parity, seed 42 by default and Obsidian mandatory.
"""

from __future__ import annotations

import argparse
import html
import json
from dataclasses import dataclass, field

SEED_DEFAULT = 42
OBSIDIAN_VAULT = str(__import__("pathlib").Path.home()) + "\\Obsidian\\QwenArchiv"
INTERFACES = ["ui", "cli", "mcp", "api"]
PAID_CIVITAI_EXCLUDED = [118111, 897413, 2257360, 720280, 3081585]

# ---------------------------------------------------------------- tabs/menus
# Order is the visible tab order. Each tab: label, icon text, sections,
# primary actions. ArtCraft/Blender are embedded in Media, not extra tabs.
TABS = [
    {
        "id": "start",
        "label": "Start",
        "sections": [
            "Jarvis popup",
            "AI Modes OMP/LU/Stop All",
            "active jobs + ETA",
            "GPU/RAM/VRAM",
            "notifications badge",
            "open items",
        ],
    },
    {
        "id": "jarvis",
        "label": "Jarvis",
        "sections": [
            "small chat (iGPU router)",
            "status/ETA",
            "cancel on user command",
            "tool recommendation",
            "memory hits (mnemopi + Obsidian)",
            "open OMP Studio for coding/workspaces",
        ],
    },
    {
        "id": "tags",
        "label": "Tags",
        "sections": [
            "Visual Studio Installer layout",
            "workloads left",
            "installation details right",
            "conflict popup + override",
            "best-package deselect warning",
            "single-module toggle",
        ],
    },
    {
        "id": "slider_character",
        "label": "Slider Character",
        "sections": [
            "3D mannequin / GLB morph viewer",
            "camera front/side/back/top/bottom",
            "zoom breasts/butt/mons/full body",
            "sliders 0-30 -> 15 steps",
            "animated sliders -10..50",
            "body-hair zones",
            "country + mix dropdown",
            "graphical character cards",
            "save preset (real vs animated)",
        ],
    },
    {
        "id": "character_training",
        "label": "Character Training",
        "sections": [
            "Locally Uncensored creator",
            "Unsloth Studio trainer",
            "dataset adults 18-99",
            "manual training behind GPU lock",
            "handover to Slider Character as module",
        ],
    },
    {
        "id": "prefill",
        "label": "Prefill",
        "sections": [
            "Character",
            "Pose",
            "Location/Scene",
            "Practice",
            "Artstyle",
            "image import",
            "name search",
            "tag chips + tag search",
            "prompt -> Prefill tags",
            "new-details quarantine",
        ],
    },
    {
        "id": "objects",
        "label": "Objects",
        "sections": [
            "vehicles (Porsche)",
            "toys",
            "accessories (collar)",
            "clothing (dress)",
            "food/household (banana)",
            "animals as prop",
            "exact description",
            "direct cutout insert",
            "reference inpaint",
            "prompt fallback",
        ],
    },
    {
        "id": "image",
        "label": "Image",
        "sections": [
            "prompt builder",
            "chain stages anchor/delta/preserve",
            "native 1024x1536 seed 42",
            "anatomy/hand fix",
            "MuScaler/tile",
            "DLSS/downsample/RePixel",
            "final preview good/bad feedback",
        ],
    },
    {
        "id": "media",
        "label": "Media Studio",
        "sections": [
            "Realistic / Animation / Manga / Adult (Hentai, BDSM)",
            "image",
            "video/animation",
            "3D models/textures (Blender 5.3 MPFB)",
            "audio/voice (voice copying, one point)",
            "documents",
            "ArtCraft apps embedded per medium",
        ],
    },
    {
        "id": "automation",
        "label": "Automation",
        "sections": [
            "12 categories, separate bots",
            "manual start only",
            "own changelog/console/gallery/ETA per category",
            "CPU 3 / iGPU 1 / NVIDIA 1 slots",
            "GPU-lock queue",
            "reminders badge only, never auto-start",
        ],
    },
    {
        "id": "presets",
        "label": "Presets",
        "sections": [
            "120 model presets",
            "task presets",
            "combination bench plans",
            "rollback to baseline",
            "presets never deleted",
            "24 locations / 20 lighting example gallery",
        ],
    },
    {
        "id": "programs",
        "label": "Programs",
        "sections": [
            "AI Suite manager",
            "OMP Studio (part of Suite)",
            "Locally Uncensored",
            "llama.cpp router OMP/LU profiles",
            "orchestrator auto :8091",
            "ComfyUI",
            "ArtCraft 20 apps",
            "Blender newest + migration",
            "Unsloth Studio",
            "Obsidian",
        ],
    },
    {
        "id": "system",
        "label": "System Assistant",
        "sections": [
            "discovery",
            "health",
            "updates",
            "migration",
            "self-config from link",
            "repair",
            "cleanup inventory only",
            "portable installer",
            "missing-capability offer (e.g. gaping)",
        ],
    },
    {
        "id": "archive",
        "label": "Archive",
        "sections": [
            "Obsidian QwenArchiv (mandatory)",
            "hybrid search BM25+embedding+rerank",
            "model knowledge",
            "image categories",
            "learning evidence",
            "reports",
        ],
    },
    {
        "id": "settings",
        "label": "Settings",
        "sections": [
            "seed always active, default 42",
            "languages de/tr/fa/ar + RTL",
            "accessibility",
            "gamepad",
            "API token",
            "audit log",
            "GPU lock",
            "sleep-idle 30 s",
        ],
    },
]

MENUS = {
    "file": [
        "import image",
        "import object",
        "save preset",
        "export config",
        "open Obsidian note",
    ],
    "edit": [
        "prefill tags from prompt",
        "undo tag toggle",
        "reset sliders",
        "rollback preset",
    ],
    "view": ["tree view", "jarvis popup", "console", "changelog", "gallery"],
    "run": ["dry-run plan", "start (confirm)", "enqueue", "dispatch", "stop"],
    "help": ["manufacturer page", "Obsidian knowledge", "diagnostics"],
}

AUTOMATION_CATEGORIES = [
    "image-feedback-learning",
    "preset-experiments",
    "obsidian-model-knowledge",
    "lora-interaction-learning",
    "daily-report",
    "archive-import",
    "bench-chains",
    "self-config-from-link",
    "batch-prompt-encoding",
    "preset-bench",
    "cpu-vulkan-bench",
    "moss-b2-bench",
]
SLOTS = {"cpu": 3, "igpu": 1, "nvidia": 1}

PREFILL_MODULES = ["character", "pose", "location", "practice", "artstyle", "objects"]
# Cross-module contamination is rejected: a location image contributes only
# the location, a pose image only the pose, an object image only the object.
ISOLATION = {
    "character": [
        "identity",
        "age",
        "country",
        "body",
        "face",
        "hair",
        "anatomy",
        "skin",
        "archetype",
        "clothing",
    ],
    "pose": ["pose", "limbs", "gaze"],
    "location": ["location", "lighting", "background"],
    "practice": ["practice", "toy", "object", "food", "bdsm"],
    "artstyle": ["style", "amateur/studio", "aspect", "lens", "grading"],
    "objects": ["object", "exact description", "interaction"],
}

MEDIA_CATEGORIES = {
    "realistic": {"adult": False},
    "animation": {"adult": False},
    "manga": {"adult": False},
    "adult": {"adult": True, "sub": ["hentai", "bdsm"]},
}
LOCATIONS_24 = 24
LIGHTING_20 = 20

# ------------------------------------------------- Visual Studio Installer
# Left: workloads/tags. Right: installation details, included checked,
# optional unchecked. Anatomy and genital state are separate dimensions;
# only same-dimension values conflict.
TAG_DIMENSIONS = [
    "person",
    "archetype",
    "body",
    "anatomy",
    "genital_state",
    "pose_action",
    "solo_position",
    "solo_practice",
    "toy",
    "object",
    "food",
    "clothing",
    "scene_location",
    "lighting_camera",
    "skin_quality",
    "face",
    "grooming",
    "hair",
    "accessory",
    "framing",
    "sliders",
    "bdsm",
]


@dataclass
class Module:
    id: str
    dimension: str
    label: str
    included: bool = True
    optional: bool = False
    package: str = ""


@dataclass
class TagSelection:
    modules: list = field(default_factory=list)
    checked: set = field(default_factory=set)

    def toggle(self, module_id: str, override: bool = False) -> dict:
        mod = next(m for m in self.modules if m.id == module_id)
        if module_id in self.checked:
            self.checked.discard(module_id)
            warning = ""
            if mod.package:
                warning = (
                    "best results used the whole package together; "
                    "package kept, deselect allowed"
                )
            return {"checked": sorted(self.checked), "warning": warning}
        conflicts = [
            m
            for m in self.modules
            if m.id in self.checked
            and m.dimension == mod.dimension
            and m.id != module_id
        ]
        popup = ""
        if conflicts and not override:
            for c in conflicts:  # weaker same-dimension module auto-unchecks
                self.checked.discard(c.id)
            popup = (
                f"conflict in dimension {mod.dimension}: "
                f"{[c.id for c in conflicts]} unchecked; "
                "override keeps both"
            )
        self.checked.add(module_id)
        return {"checked": sorted(self.checked), "popup": popup}

    def details_right(self) -> list:
        return [
            {
                "id": m.id,
                "label": m.label,
                "dimension": m.dimension,
                "checked": m.id in self.checked,
                "optional": m.optional,
            }
            for m in self.modules
        ]


def demo_selection() -> TagSelection:
    mods = [
        Module("innie", "anatomy", "Innie", package="best"),
        Module("meaty_labia", "anatomy", "Meaty labia"),
        Module("open", "genital_state", "Open", package="best"),
        Module("closed", "genital_state", "Closed"),
        Module("ebony", "person", "Ebony", package="best"),
    ]
    return TagSelection(mods, {"innie", "open", "ebony"})


# ------------------------------------------------------------------- actions
def _action(aid, safety):
    return {
        "id": aid,
        "safety": safety,
        "interfaces": list(INTERFACES),
        "seed": SEED_DEFAULT,
        "obsidian_required": True,
    }


ACTIONS = (
    [_action(f"ui.tab_{t['id']}", "read") for t in TABS]
    + [_action(f"ui.menu_{m}", "read") for m in MENUS]
    + [
        _action("jarvis.snapshot", "read"),
        _action("jarvis.intent", "read"),
        _action("jarvis.cancel", "confirm"),
        _action("automation.plan", "read"),
        _action("automation.start", "confirm"),
        _action("automation.enqueue", "confirm"),
        _action("automation.dispatch", "confirm"),
        _action("automation.stop", "confirm"),
        _action("tags.toggle", "read"),
        _action("tags.details", "read"),
        _action("slider.prefill", "read"),
        _action("slider.save_preset", "confirm"),
        _action("prefill.plan", "read"),
        _action("objects.plan", "read"),
        _action("objects.insert", "confirm+gpu_lock"),
        _action("media.plan", "read"),
        _action("media.run", "confirm+gpu_lock"),
        _action("system.discover", "read"),
        _action("system.self_config", "confirm"),
        _action("archive.search", "read"),
        _action("settings.seed", "confirm"),
    ]
)


def parity_audit() -> dict:
    gaps = [a["id"] for a in ACTIONS if sorted(a["interfaces"]) != sorted(INTERFACES)]
    return {"actions": len(ACTIONS), "gaps": gaps, "interfaces": INTERFACES}


# --------------------------------------------------------------------- plans
def tab_plan(tab_id: str) -> dict:
    tab = next((t for t in TABS if t["id"] == tab_id), None)
    if tab is None:
        raise ValueError(f"unknown tab: {tab_id}")
    return {
        "tab": tab,
        "seed": SEED_DEFAULT,
        "dry_run": True,
        "obsidian_vault": OBSIDIAN_VAULT,
        "obsidian_required": True,
    }


def jarvis_snapshot(active_jobs=(), gpu_locked=False) -> dict:
    return {
        "popup": True,
        "always_on": True,
        "chat": "iGPU router",
        "escalation": "orchestrator auto :8091 -> Qwen4",
        "active_jobs": list(active_jobs),
        "gpu_locked": gpu_locked,
        "never_auto_cancel": True,
        "cancel_only_on_user_command": True,
        "memory": ["mnemopi", "Obsidian QwenArchiv"],
        "seed": SEED_DEFAULT,
        "obsidian_required": True,
    }


def automation_plan(category: str, device: str = "cpu") -> dict:
    if category not in AUTOMATION_CATEGORIES:
        raise ValueError(f"unknown category: {category}")
    if device not in SLOTS:
        raise ValueError(f"unknown device: {device}")
    return {
        "category": category,
        "device": device,
        "slots": SLOTS,
        "manual_start_only": True,
        "auto_start": False,
        "own": ["changelog", "console", "gallery", "eta", "badge"],
        "gpu_lock": "nvidia queued, cpu/igpu continue",
        "seed": SEED_DEFAULT,
        "obsidian_required": True,
    }


def prefill_plan(module: str) -> dict:
    if module not in PREFILL_MODULES:
        raise ValueError(f"unknown prefill module: {module}")
    return {
        "module": module,
        "owns": ISOLATION[module],
        "inputs": [
            "image import",
            "name search",
            "tag chips",
            "tag search",
            "prompt prefill",
        ],
        "search_order": [
            "Obsidian QwenArchiv",
            "installed LoRAs",
            "mnemopi",
            "internet manufacturer first",
        ],
        "isolation": "cross-module details rejected",
        "new_details": "quarantine registry, core lists unchanged",
        "seed": SEED_DEFAULT,
        "obsidian_required": True,
        "paid_civitai_excluded": PAID_CIVITAI_EXCLUDED,
    }


def slider_plan(kind: str = "real") -> dict:
    if kind not in ("real", "animated"):
        raise ValueError("preset axis is real vs animated")
    return {
        "kind": kind,
        "range": [0, 30] if kind == "real" else [-10, 50],
        "steps": 15,
        "viewer": "procedural mannequin / GLB morphs",
        "training_separate": "LU/Unsloth creator is its own tab",
        "seed": SEED_DEFAULT,
        "obsidian_required": True,
    }


def media_plan(medium: str, category: str = "realistic") -> dict:
    if category not in MEDIA_CATEGORIES and category not in ("hentai", "bdsm"):
        raise ValueError(f"unknown category: {category}")
    return {
        "medium": medium,
        "category": category,
        "adult": category in ("adult", "hentai", "bdsm"),
        "locations": LOCATIONS_24,
        "lighting": LIGHTING_20,
        "seed": SEED_DEFAULT,
        "obsidian_required": True,
        "category_storage": ["Obsidian", "Learning", "Automation", "Reports"],
    }


def tree_html() -> str:
    """Dark tree-card fragment in the style user confirmed."""
    cards = "".join(
        f'<div style="border:1px solid #2b4c7e;border-radius:10px;'
        f'padding:8px 12px;margin:6px;background:#141a24;color:#fff">'
        f"<b>{html.escape(t['label'])}</b><br>"
        f'<span style="color:#9aa7b8;font-size:12px">'
        f"{html.escape(', '.join(t['sections'][:3]))}</span></div>"
        for t in TABS
    )
    return (
        f'<div style="background:#0b0f16;padding:14px;border-radius:14px">'
        f'<div style="text-align:center;color:#fff;font-weight:700">'
        f'AI Suite</div><div style="color:#5b8def;text-align:center">'
        f"↓ Tabs / Menus ↓</div>{cards}</div>"
    )


def build_gradio():  # pragma: no cover - runtime only on user PC
    import gradio as gr  # optional, not required for self-test

    with gr.Blocks(title="AI Suite") as demo:
        gr.HTML(tree_html())
        for tab in TABS:
            with gr.Tab(tab["label"]):
                gr.Markdown("\n".join(f"- {s}" for s in tab["sections"]))
                gr.Number(value=SEED_DEFAULT, label="Seed", precision=0)
    return demo


def self_test() -> dict:
    checks = []
    ids = [t["id"] for t in TABS]
    for needed in (
        "jarvis",
        "automation",
        "slider_character",
        "prefill",
        "objects",
        "media",
        "system",
        "tags",
    ):
        checks.append(needed in ids)
    checks.append(len(AUTOMATION_CATEGORIES) == 12)
    checks.append(SLOTS == {"cpu": 3, "igpu": 1, "nvidia": 1})
    checks.append(
        automation_plan("bench-chains", "nvidia")["manual_start_only"] is True
    )
    checks.append(jarvis_snapshot()["never_auto_cancel"] is True)
    sel = demo_selection()
    r = sel.toggle("closed")  # same dimension as open -> conflict popup
    checks.append(
        "closed" in r["checked"] and "open" not in r["checked"] and bool(r["popup"])
    )
    r2 = sel.toggle("meaty_labia", override=True)
    checks.append("innie" in r2["checked"])  # override keeps both
    checks.append(sel.toggle("ebony")["warning"] != "")  # package warning
    checks.append(
        prefill_plan("location")["owns"] == ["location", "lighting", "background"]
    )
    checks.append(slider_plan("animated")["range"] == [-10, 50])
    checks.append(media_plan("image", "manga")["adult"] is False)
    checks.append(media_plan("image", "hentai")["adult"] is True)
    checks.append(parity_audit()["gaps"] == [])
    checks.append(all(a["seed"] == 42 and a["obsidian_required"] for a in ACTIONS))
    checks.append("AI Suite" in tree_html())
    return {
        "ok": all(checks),
        "checks": len(checks),
        "passed": sum(checks),
        "tabs": len(TABS),
        "actions": len(ACTIONS),
    }


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--tab", default="")
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args()
    out = {
        "self_test": self_test(),
        "parity": parity_audit(),
        "tabs": [t["label"] for t in TABS],
        "menus": list(MENUS),
        "seed": SEED_DEFAULT,
        "obsidian_vault": OBSIDIAN_VAULT,
    }
    if args.tab:
        out["tab_plan"] = tab_plan(args.tab)
    print(json.dumps(out, ensure_ascii=False, indent=2))
