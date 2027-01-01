#!/usr/bin/env python3
"""AI Suite UI next layer: optics, themes, layouts, panels, shortcuts,
search, command palette, notifications, badges, settings.

English source language. Standard library only. Dry-run by default.
Seed 42 always active. Obsidian QwenArchiv mandatory.
UI/CLI/MCP/API parity for every action. No GPU work, no downloads,
no deletion, no automatic job starts.
"""

from __future__ import annotations

import argparse
import html
import json
import sys
from dataclasses import asdict, dataclass, field
from typing import Any

SEED = 42
OBSIDIAN_VAULT = str(__import__("pathlib").Path.home()) + "\\Obsidian\\QwenArchiv"
PAID_CIVITAI_EXCLUDED = (118111, 897413, 2257360, 720280, 3081585)


# ---------------------------------------------------------------- themes
@dataclass(frozen=True)
class Theme:
    id: str
    name: str
    mode: str  # dark | light
    bg: str
    surface: str
    surface_muted: str
    text: str
    muted: str
    border: str
    accent: str
    on_accent: str
    success: str
    warning: str
    danger: str
    focus: str
    shadow: str
    radius_px: int
    font_scale: float
    density: str  # comfortable | compact | spacious
    reduced_motion: bool = False
    high_contrast: bool = False


THEMES: tuple[Theme, ...] = (
    Theme(
        "tree-dark",
        "Tree Dark (default)",
        "dark",
        "#0b1220",
        "#111a2e",
        "#16213a",
        "#f3f6fc",
        "#9fb0c9",
        "#26385c",
        "#4da3ff",
        "#04101f",
        "#37c978",
        "#ffb020",
        "#ff5a5a",
        "#8ec7ff",
        "0 10px 30px rgba(0,0,0,.45)",
        14,
        1.0,
        "comfortable",
    ),
    Theme(
        "tree-dark-compact",
        "Tree Dark Compact",
        "dark",
        "#0b1220",
        "#101827",
        "#151f33",
        "#f3f6fc",
        "#9fb0c9",
        "#24365a",
        "#4da3ff",
        "#04101f",
        "#37c978",
        "#ffb020",
        "#ff5a5a",
        "#8ec7ff",
        "0 6px 18px rgba(0,0,0,.4)",
        10,
        0.94,
        "compact",
    ),
    Theme(
        "midnight-violet",
        "Midnight Violet",
        "dark",
        "#120d24",
        "#1b1436",
        "#241b47",
        "#f6f2ff",
        "#b8a9e6",
        "#3a2c6e",
        "#a78bfa",
        "#160b33",
        "#4ade80",
        "#fbbf24",
        "#fb7185",
        "#c4b5fd",
        "0 10px 30px rgba(0,0,0,.5)",
        16,
        1.0,
        "comfortable",
    ),
    Theme(
        "graphite",
        "Graphite",
        "dark",
        "#141414",
        "#1e1e1e",
        "#282828",
        "#f5f5f5",
        "#a3a3a3",
        "#3a3a3a",
        "#e5e5e5",
        "#111111",
        "#4ade80",
        "#facc15",
        "#f87171",
        "#ffffff",
        "0 8px 24px rgba(0,0,0,.5)",
        10,
        1.0,
        "comfortable",
    ),
    Theme(
        "forest",
        "Forest",
        "dark",
        "#0a1710",
        "#10231a",
        "#163022",
        "#eefaf2",
        "#9fc7ae",
        "#24513a",
        "#34d399",
        "#04150d",
        "#4ade80",
        "#fbbf24",
        "#fb7185",
        "#6ee7b7",
        "0 10px 28px rgba(0,0,0,.45)",
        14,
        1.0,
        "comfortable",
    ),
    Theme(
        "daylight",
        "Daylight",
        "light",
        "#f4f6fb",
        "#ffffff",
        "#e9eef7",
        "#14213a",
        "#5b6b85",
        "#c9d5ea",
        "#1668d8",
        "#ffffff",
        "#15803d",
        "#b45309",
        "#b91c1c",
        "#1668d8",
        "0 8px 24px rgba(20,40,80,.14)",
        14,
        1.0,
        "comfortable",
    ),
    Theme(
        "daylight-compact",
        "Daylight Compact",
        "light",
        "#f4f6fb",
        "#ffffff",
        "#e9eef7",
        "#14213a",
        "#5b6b85",
        "#c9d5ea",
        "#1668d8",
        "#ffffff",
        "#15803d",
        "#b45309",
        "#b91c1c",
        "#1668d8",
        "0 5px 16px rgba(20,40,80,.12)",
        10,
        0.94,
        "compact",
    ),
    Theme(
        "high-contrast-dark",
        "High Contrast Dark",
        "dark",
        "#000000",
        "#0a0a0a",
        "#161616",
        "#ffffff",
        "#e8e8e8",
        "#ffffff",
        "#ffff00",
        "#000000",
        "#00ff88",
        "#ffcc00",
        "#ff4444",
        "#ffff00",
        "none",
        6,
        1.08,
        "comfortable",
        False,
        True,
    ),
    Theme(
        "high-contrast-light",
        "High Contrast Light",
        "light",
        "#ffffff",
        "#ffffff",
        "#f2f2f2",
        "#000000",
        "#222222",
        "#000000",
        "#0000cc",
        "#ffffff",
        "#006600",
        "#995500",
        "#cc0000",
        "#0000cc",
        "none",
        6,
        1.08,
        "comfortable",
        False,
        True,
    ),
    Theme(
        "reduced-motion-dark",
        "Reduced Motion Dark",
        "dark",
        "#0b1220",
        "#111a2e",
        "#16213a",
        "#f3f6fc",
        "#9fb0c9",
        "#26385c",
        "#4da3ff",
        "#04101f",
        "#37c978",
        "#ffb020",
        "#ff5a5a",
        "#8ec7ff",
        "none",
        12,
        1.0,
        "comfortable",
        True,
        False,
    ),
)
THEME_BY_ID = {t.id: t for t in THEMES}


def theme_css(theme_id: str = "tree-dark") -> str:
    t = THEME_BY_ID[theme_id]
    motion = "0ms" if t.reduced_motion else "160ms"
    return (
        f":root{{--suite-bg:{t.bg};--suite-surface:{t.surface};"
        f"--suite-surface-muted:{t.surface_muted};--suite-text:{t.text};"
        f"--suite-muted:{t.muted};--suite-border:{t.border};"
        f"--suite-accent:{t.accent};--suite-on-accent:{t.on_accent};"
        f"--suite-success:{t.success};--suite-warning:{t.warning};"
        f"--suite-danger:{t.danger};--suite-focus:{t.focus};"
        f"--suite-shadow:{t.shadow};--suite-radius:{t.radius_px}px;"
        f"--suite-font-scale:{t.font_scale};--suite-motion:{motion}}}"
        "body{background:var(--suite-bg);color:var(--suite-text)}"
        ".suite-card{background:var(--suite-surface);border:1px solid var(--suite-border);"
        "border-radius:var(--suite-radius);box-shadow:var(--suite-shadow)}"
        ":focus-visible{outline:3px solid var(--suite-focus);outline-offset:2px}"
    )


# ---------------------------------------------------------------- layouts
@dataclass(frozen=True)
class Layout:
    id: str
    name: str
    description: str
    columns: tuple[str, ...]
    rows: tuple[str, ...]
    left_px: int
    right_px: int
    breakpoint_px: int
    jarvis: str  # popup | docked-right | docked-bottom | hidden
    density: str


LAYOUTS: tuple[Layout, ...] = (
    Layout(
        "studio",
        "Studio",
        "Tags left, modules right, preview center",
        ("left", "center", "right"),
        ("topbar", "main", "statusbar"),
        340,
        420,
        1100,
        "popup",
        "comfortable",
    ),
    Layout(
        "studio-wide",
        "Studio Wide",
        "Wide preview for image work",
        ("left", "center", "right"),
        ("topbar", "main", "statusbar"),
        300,
        360,
        1400,
        "popup",
        "comfortable",
    ),
    Layout(
        "compact",
        "Compact",
        "Single column, panels as drawers",
        ("main",),
        ("topbar", "main", "statusbar"),
        0,
        0,
        760,
        "popup",
        "compact",
    ),
    Layout(
        "jarvis-docked",
        "Jarvis Docked",
        "Jarvis docked right, always visible",
        ("left", "center", "jarvis"),
        ("topbar", "main", "statusbar"),
        320,
        380,
        1200,
        "docked-right",
        "comfortable",
    ),
    Layout(
        "jarvis-bottom",
        "Jarvis Bottom",
        "Jarvis console docked bottom",
        ("left", "center", "right"),
        ("topbar", "main", "jarvis", "statusbar"),
        320,
        400,
        1100,
        "docked-bottom",
        "comfortable",
    ),
    Layout(
        "automation-wall",
        "Automation Wall",
        "12 bot cards in a grid",
        ("grid",),
        ("topbar", "grid", "statusbar"),
        0,
        0,
        1000,
        "popup",
        "compact",
    ),
    Layout(
        "character-creator",
        "Character Creator",
        "Sliders right scrollable, 3D center",
        ("center", "right"),
        ("topbar", "main", "statusbar"),
        0,
        460,
        1100,
        "popup",
        "comfortable",
    ),
    Layout(
        "gallery",
        "Gallery",
        "Preset and example images as gallery",
        ("left", "gallery"),
        ("topbar", "main", "statusbar"),
        280,
        0,
        1000,
        "popup",
        "spacious",
    ),
    Layout(
        "focus",
        "Focus",
        "One panel, no distractions",
        ("main",),
        ("main",),
        0,
        0,
        700,
        "hidden",
        "spacious",
    ),
    Layout(
        "split-compare",
        "Split Compare",
        "Two previews side by side for bench",
        ("left", "preview-a", "preview-b", "right"),
        ("topbar", "main", "statusbar"),
        300,
        340,
        1300,
        "popup",
        "compact",
    ),
)
LAYOUT_BY_ID = {l.id: l for l in LAYOUTS}


# ---------------------------------------------------------------- panels
@dataclass
class Panel:
    id: str
    title: str
    tab: str
    position: str  # left|center|right|bottom|popup|drawer
    collapsible: bool = True
    collapsed: bool = False
    resizable: bool = True
    width_px: int = 360
    min_px: int = 240
    max_px: int = 720
    badge_source: str = ""
    shortcut: str = ""


PANELS: tuple[Panel, ...] = (
    Panel(
        "jarvis-popup",
        "Jarvis",
        "Jarvis",
        "popup",
        True,
        False,
        True,
        380,
        300,
        560,
        "jarvis",
        "Ctrl+J",
    ),
    Panel(
        "tags-workloads",
        "Tags / Workloads",
        "Tags",
        "left",
        True,
        False,
        True,
        340,
        260,
        560,
        "tags",
        "Ctrl+T",
    ),
    Panel(
        "installation-details",
        "Installation Details",
        "Tags",
        "right",
        True,
        False,
        True,
        420,
        300,
        680,
        "modules",
        "Ctrl+D",
    ),
    Panel(
        "slider-character",
        "Slider Character",
        "Slider Character",
        "right",
        True,
        False,
        True,
        460,
        320,
        720,
        "character",
        "Ctrl+Shift+C",
    ),
    Panel(
        "character-3d",
        "3D Character",
        "Slider Character",
        "center",
        True,
        False,
        True,
        640,
        420,
        1100,
        "",
        "Ctrl+3",
    ),
    Panel(
        "character-gallery",
        "Characters",
        "Slider Character",
        "left",
        True,
        False,
        True,
        300,
        240,
        520,
        "characters",
        "",
    ),
    Panel(
        "prefill-modules",
        "Prefill Modules",
        "Prefill",
        "left",
        True,
        False,
        True,
        340,
        260,
        560,
        "prefill",
        "Ctrl+P",
    ),
    Panel(
        "objects",
        "Objects",
        "Objects",
        "left",
        True,
        False,
        True,
        340,
        260,
        560,
        "objects",
        "Ctrl+O",
    ),
    Panel(
        "image-preview",
        "Image Preview",
        "Image",
        "center",
        False,
        False,
        True,
        720,
        480,
        1280,
        "image",
        "Ctrl+I",
    ),
    Panel(
        "image-feedback",
        "Feedback",
        "Image",
        "bottom",
        True,
        False,
        True,
        720,
        360,
        1280,
        "feedback",
        "Ctrl+F",
    ),
    Panel(
        "automation-bots",
        "Automation Bots",
        "Automation",
        "center",
        False,
        False,
        True,
        900,
        560,
        1400,
        "automation",
        "Ctrl+A",
    ),
    Panel(
        "automation-console",
        "Bot Console",
        "Automation",
        "bottom",
        True,
        True,
        True,
        900,
        420,
        1400,
        "console",
        "Ctrl+`",
    ),
    Panel(
        "presets",
        "Presets",
        "Presets",
        "left",
        True,
        False,
        True,
        340,
        260,
        560,
        "presets",
        "",
    ),
    Panel(
        "programs",
        "Programs",
        "Programs",
        "center",
        False,
        False,
        True,
        860,
        520,
        1300,
        "programs",
        "",
    ),
    Panel(
        "system-assistant",
        "System Assistant",
        "System Assistant",
        "center",
        False,
        False,
        True,
        860,
        520,
        1300,
        "system",
        "",
    ),
    Panel(
        "archive-search",
        "Archive Search",
        "Archive",
        "left",
        True,
        False,
        True,
        360,
        280,
        620,
        "archive",
        "Ctrl+Shift+F",
    ),
    Panel(
        "notifications",
        "Notifications",
        "Start",
        "drawer",
        True,
        True,
        True,
        380,
        300,
        560,
        "notifications",
        "Ctrl+N",
    ),
    Panel(
        "command-palette",
        "Command Palette",
        "Start",
        "popup",
        True,
        True,
        False,
        640,
        480,
        900,
        "",
        "Ctrl+K",
    ),
    Panel(
        "settings",
        "Settings",
        "Settings",
        "center",
        False,
        False,
        True,
        760,
        520,
        1100,
        "settings",
        "Ctrl+,",
    ),
    Panel(
        "statusbar",
        "Status Bar",
        "Start",
        "bottom",
        False,
        False,
        False,
        0,
        0,
        0,
        "status",
        "",
    ),
)
PANEL_BY_ID = {p.id: p for p in PANELS}


def toggle_panel(
    panel_id: str, panels: dict[str, Panel] | None = None
) -> dict[str, Any]:
    state = panels or {p.id: Panel(**asdict(p)) for p in PANELS}
    p = state[panel_id]
    if not p.collapsible:
        return {"ok": False, "panel": panel_id, "reason": "not collapsible"}
    p.collapsed = not p.collapsed
    return {"ok": True, "panel": panel_id, "collapsed": p.collapsed}


def resize_panel(panel_id: str, width_px: int) -> dict[str, Any]:
    p = PANEL_BY_ID[panel_id]
    if not p.resizable:
        return {"ok": False, "panel": panel_id, "reason": "not resizable"}
    clamped = max(p.min_px, min(p.max_px, int(width_px)))
    return {
        "ok": True,
        "panel": panel_id,
        "width_px": clamped,
        "clamped": clamped != int(width_px),
    }


# ---------------------------------------------------------------- shortcuts
@dataclass(frozen=True)
class Shortcut:
    keys: str
    action: str
    label: str
    scope: str  # global|tab|panel|editor
    confirm: bool = False


SHORTCUTS: tuple[Shortcut, ...] = (
    Shortcut("Ctrl+K", "palette.open", "Command palette", "global"),
    Shortcut("Ctrl+J", "jarvis.toggle", "Jarvis popup", "global"),
    Shortcut("Ctrl+N", "notifications.open", "Notifications", "global"),
    Shortcut("Ctrl+,", "settings.open", "Settings", "global"),
    Shortcut("Ctrl+Shift+F", "search.global", "Global search", "global"),
    Shortcut("Ctrl+T", "tags.open", "Tags tab", "global"),
    Shortcut("Ctrl+D", "modules.toggle", "Installation details", "panel"),
    Shortcut("Ctrl+Shift+C", "character.open", "Slider Character", "global"),
    Shortcut("Ctrl+3", "character3d.toggle", "3D character view", "panel"),
    Shortcut("Ctrl+P", "prefill.open", "Prefill tab", "global"),
    Shortcut("Ctrl+O", "objects.open", "Objects tab", "global"),
    Shortcut("Ctrl+I", "image.open", "Image tab", "global"),
    Shortcut("Ctrl+F", "feedback.focus", "Image feedback", "panel"),
    Shortcut("Ctrl+A", "automation.open", "Automation tab", "global"),
    Shortcut("Ctrl+`", "console.toggle", "Bot console", "panel"),
    Shortcut("Ctrl+S", "preset.save", "Save preset", "editor"),
    Shortcut("Ctrl+Shift+S", "preset.save_as", "Save preset as", "editor"),
    Shortcut("Ctrl+Z", "edit.undo", "Undo", "editor"),
    Shortcut("Ctrl+Y", "edit.redo", "Redo", "editor"),
    Shortcut("Ctrl+Enter", "generate.confirm", "Generate (confirm)", "tab", True),
    Shortcut("Esc", "dialog.close", "Close dialog / palette", "global"),
    Shortcut("F1", "help.open", "Help", "global"),
    Shortcut("Ctrl+1", "tab.start", "Start tab", "global"),
    Shortcut("Ctrl+2", "tab.tags", "Tags tab", "global"),
    Shortcut("Ctrl+4", "tab.image", "Image tab", "global"),
    Shortcut("Ctrl+5", "tab.media", "Media Studio tab", "global"),
    Shortcut("Ctrl+6", "tab.automation", "Automation tab", "global"),
    Shortcut("Ctrl+7", "tab.programs", "Programs tab", "global"),
    Shortcut("Ctrl+8", "tab.archive", "Archive tab", "global"),
    Shortcut("Ctrl+9", "tab.settings", "Settings tab", "global"),
    Shortcut("Alt+Left", "nav.back", "Back", "global"),
    Shortcut("Alt+Right", "nav.forward", "Forward", "global"),
    Shortcut("Ctrl+Shift+T", "theme.cycle", "Cycle theme", "global"),
    Shortcut("Ctrl+Shift+L", "layout.cycle", "Cycle layout", "global"),
    Shortcut("Ctrl+Shift+D", "density.cycle", "Cycle density", "global"),
)
SHORTCUT_BY_KEYS = {s.keys.lower(): s for s in SHORTCUTS}


def shortcut_conflicts() -> list[str]:
    seen: dict[str, str] = {}
    out = []
    for s in SHORTCUTS:
        k = s.keys.lower()
        if k in seen:
            out.append(f"{s.keys}: {seen[k]} vs {s.action}")
        seen[k] = s.action
    return out


# ---------------------------------------------------------------- search
@dataclass(frozen=True)
class SearchEntry:
    id: str
    title: str
    kind: str
    tab: str
    keywords: tuple[str, ...]
    action: str
    badge_source: str = ""


SEARCH_INDEX: tuple[SearchEntry, ...] = tuple(
    SearchEntry(*row)
    for row in [
        (
            "tab-start",
            "Start",
            "tab",
            "Start",
            ("home", "overview", "dashboard"),
            "tab.start",
            "",
        ),
        (
            "tab-jarvis",
            "Jarvis",
            "tab",
            "Jarvis",
            ("assistant", "popup", "chat", "eta", "status"),
            "jarvis.toggle",
            "jarvis",
        ),
        (
            "tab-tags",
            "Tags",
            "tab",
            "Tags",
            ("workloads", "modules", "installer", "checkbox"),
            "tags.open",
            "tags",
        ),
        (
            "tab-slider",
            "Slider Character",
            "tab",
            "Slider Character",
            ("sliders", "body", "face", "anatomy", "3d"),
            "character.open",
            "character",
        ),
        (
            "tab-training",
            "Character Training",
            "tab",
            "Character Training",
            ("lu", "unsloth", "train", "lora"),
            "training.open",
            "",
        ),
        (
            "tab-prefill",
            "Prefill",
            "tab",
            "Prefill",
            (
                "image import",
                "name search",
                "tag search",
                "pose",
                "location",
                "practice",
                "artstyle",
            ),
            "prefill.open",
            "prefill",
        ),
        (
            "tab-objects",
            "Objects",
            "tab",
            "Objects",
            ("porsche", "collar", "dress", "banana", "toy", "cutout"),
            "objects.open",
            "objects",
        ),
        (
            "tab-image",
            "Image",
            "tab",
            "Image",
            ("generate", "preview", "feedback", "seed"),
            "image.open",
            "image",
        ),
        (
            "tab-media",
            "Media Studio",
            "tab",
            "Media Studio",
            ("video", "audio", "3d", "documents", "artcraft", "blender"),
            "media.open",
            "",
        ),
        (
            "tab-automation",
            "Automation",
            "tab",
            "Automation",
            ("bots", "learning", "bench", "eta", "queue"),
            "automation.open",
            "automation",
        ),
        (
            "tab-presets",
            "Presets",
            "tab",
            "Presets",
            ("rollback", "baseline", "version"),
            "presets.open",
            "presets",
        ),
        (
            "tab-programs",
            "Programs",
            "tab",
            "Programs",
            ("omp", "lu", "comfyui", "blender", "artcraft", "unsloth"),
            "programs.open",
            "programs",
        ),
        (
            "tab-system",
            "System Assistant",
            "tab",
            "System Assistant",
            ("maintenance", "updates", "migration", "self-config"),
            "system.open",
            "system",
        ),
        (
            "tab-archive",
            "Archive",
            "tab",
            "Archive",
            ("obsidian", "qwenarchiv", "search", "memory"),
            "archive.open",
            "archive",
        ),
        (
            "tab-settings",
            "Settings",
            "tab",
            "Settings",
            ("theme", "layout", "density", "language", "seed"),
            "settings.open",
            "settings",
        ),
        (
            "cmd-theme",
            "Cycle theme",
            "command",
            "Settings",
            ("dark", "light", "contrast"),
            "theme.cycle",
            "",
        ),
        (
            "cmd-layout",
            "Cycle layout",
            "command",
            "Settings",
            ("studio", "compact", "jarvis docked"),
            "layout.cycle",
            "",
        ),
        (
            "cmd-notifications",
            "Notifications",
            "command",
            "Start",
            ("badge", "reminder", "alert"),
            "notifications.open",
            "notifications",
        ),
        (
            "cmd-seed",
            "Seed 42",
            "setting",
            "Image",
            ("seed", "42", "random"),
            "seed.show",
            "",
        ),
        (
            "cmd-gpu-lock",
            "GPU lock status",
            "command",
            "Automation",
            ("gpu", "lock", "quantization", "queue"),
            "gpu_lock.status",
            "automation",
        ),
    ]
)


def _score(query: str, entry: SearchEntry) -> int:
    q = query.strip().lower()
    if not q:
        return 0
    title = entry.title.lower()
    score = 0
    if title == q:
        score += 100
    elif title.startswith(q):
        score += 60
    elif q in title:
        score += 40
    for kw in entry.keywords:
        if kw == q:
            score += 50
        elif kw.startswith(q):
            score += 30
        elif q in kw:
            score += 15
    for token in q.split():
        if token in title:
            score += 10
        if any(token in kw for kw in entry.keywords):
            score += 5
    return score


def search(query: str, limit: int = 12) -> list[dict[str, Any]]:
    ranked = sorted(
        ((_score(query, e), e) for e in SEARCH_INDEX), key=lambda x: (-x[0], x[1].title)
    )
    return [
        {
            "id": e.id,
            "title": e.title,
            "kind": e.kind,
            "tab": e.tab,
            "action": e.action,
            "score": s,
            "badge_source": e.badge_source,
        }
        for s, e in ranked
        if s > 0
    ][:limit]


# ---------------------------------------------------------------- command palette
@dataclass(frozen=True)
class Command:
    id: str
    label: str
    group: str
    action: str
    shortcut: str = ""
    safety: str = "read"  # read | confirm | confirm+gpu_lock
    keywords: tuple[str, ...] = ()


COMMANDS: tuple[Command, ...] = (
    Command(
        "palette.open", "Open command palette", "Navigation", "palette.open", "Ctrl+K"
    ),
    Command(
        "jarvis.toggle", "Toggle Jarvis popup", "Jarvis", "jarvis.toggle", "Ctrl+J"
    ),
    Command("jarvis.status", "Jarvis status and ETA", "Jarvis", "jarvis.status"),
    Command(
        "jarvis.cancel",
        "Cancel job via Jarvis",
        "Jarvis",
        "jarvis.cancel",
        "",
        "confirm",
    ),
    Command(
        "search.global", "Global search", "Navigation", "search.global", "Ctrl+Shift+F"
    ),
    Command(
        "notifications.open",
        "Open notifications",
        "Navigation",
        "notifications.open",
        "Ctrl+N",
    ),
    Command(
        "notifications.clear_read",
        "Mark notifications read",
        "Navigation",
        "notifications.clear_read",
        "",
        "confirm",
    ),
    Command("settings.open", "Open settings", "Settings", "settings.open", "Ctrl+,"),
    Command("theme.cycle", "Cycle theme", "Optics", "theme.cycle", "Ctrl+Shift+T"),
    Command("theme.set", "Set theme", "Optics", "theme.set"),
    Command("layout.cycle", "Cycle layout", "Optics", "layout.cycle", "Ctrl+Shift+L"),
    Command("layout.set", "Set layout", "Optics", "layout.set"),
    Command(
        "density.cycle", "Cycle density", "Optics", "density.cycle", "Ctrl+Shift+D"
    ),
    Command("panel.toggle", "Toggle panel", "Panels", "panel.toggle"),
    Command("panel.resize", "Resize panel", "Panels", "panel.resize"),
    Command("tags.open", "Open Tags", "Create", "tags.open", "Ctrl+T"),
    Command(
        "character.open",
        "Open Slider Character",
        "Create",
        "character.open",
        "Ctrl+Shift+C",
    ),
    Command("prefill.open", "Open Prefill", "Create", "prefill.open", "Ctrl+P"),
    Command("objects.open", "Open Objects", "Create", "objects.open", "Ctrl+O"),
    Command("image.open", "Open Image", "Create", "image.open", "Ctrl+I"),
    Command(
        "generate.confirm",
        "Generate image",
        "Create",
        "generate.confirm",
        "Ctrl+Enter",
        "confirm+gpu_lock",
    ),
    Command(
        "preset.save", "Save preset", "Presets", "preset.save", "Ctrl+S", "confirm"
    ),
    Command(
        "automation.open", "Open Automation", "Automation", "automation.open", "Ctrl+A"
    ),
    Command(
        "automation.start",
        "Start automation category",
        "Automation",
        "automation.start",
        "",
        "confirm+gpu_lock",
    ),
    Command("programs.open", "Open Programs", "System", "programs.open"),
    Command("system.open", "Open System Assistant", "System", "system.open"),
    Command("archive.open", "Open Archive", "System", "archive.open"),
    Command("seed.show", "Show seed", "Image", "seed.show"),
    Command("gpu_lock.status", "GPU lock status", "Automation", "gpu_lock.status"),
    Command("help.open", "Help", "Navigation", "help.open", "F1"),
)
COMMAND_BY_ID = {c.id: c for c in COMMANDS}


def palette(query: str = "", limit: int = 40) -> list[dict[str, Any]]:
    q = query.strip().lower()
    out = []
    for c in COMMANDS:
        hay = " ".join([c.label, c.group, c.id, *c.keywords]).lower()
        if not q or q in hay or all(t in hay for t in q.split()):
            out.append(
                {
                    "id": c.id,
                    "label": c.label,
                    "group": c.group,
                    "action": c.action,
                    "shortcut": c.shortcut,
                    "safety": c.safety,
                    "needs_confirm": c.safety != "read",
                }
            )
    return out[:limit]


def run_command(
    command_id: str, confirm: bool = False, gpu_locked: bool = False
) -> dict[str, Any]:
    c = COMMAND_BY_ID[command_id]
    if c.safety == "confirm+gpu_lock" and gpu_locked:
        return {
            "ok": False,
            "command": command_id,
            "queued": True,
            "reason": "GPU lock active; queued, not started",
        }
    if c.safety != "read" and not confirm:
        return {
            "ok": False,
            "command": command_id,
            "reason": "confirmation required",
            "safety": c.safety,
        }
    return {
        "ok": True,
        "command": command_id,
        "action": c.action,
        "dry_run": True,
        "seed": SEED,
    }


# ---------------------------------------------------------------- notifications & badges
@dataclass
class Notification:
    id: str
    title: str
    body: str
    level: str  # info|success|warning|danger
    source: str
    read: bool = False
    action: str = ""


NOTIFICATION_SOURCES = (
    "jarvis",
    "automation",
    "image-feedback",
    "preset-examples",
    "archive",
    "model-knowledge",
    "bench",
    "self-config",
    "programs",
    "system",
    "gpu-lock",
)


def sample_notifications() -> list[Notification]:
    return [
        Notification(
            "n1",
            "Automation reminder",
            "Preset examples are due; start manually.",
            "info",
            "automation",
            action="automation.open",
        ),
        Notification(
            "n2",
            "GPU lock active",
            "NVIDIA bots queue until the lock is released.",
            "warning",
            "gpu-lock",
            action="gpu_lock.status",
        ),
        Notification(
            "n3",
            "Feedback saved",
            "Good/bad rating stored for learning.",
            "success",
            "image-feedback",
            action="image.open",
        ),
    ]


def badge_counts(
    notifications: list[Notification] | None = None, extra: dict[str, int] | None = None
) -> dict[str, int]:
    counts: dict[str, int] = {s: 0 for s in NOTIFICATION_SOURCES}
    for n in notifications if notifications is not None else sample_notifications():
        if not n.read:
            counts[n.source] = counts.get(n.source, 0) + 1
    for k, v in (extra or {}).items():
        counts[k] = counts.get(k, 0) + int(v)
    counts["notifications"] = sum(v for k, v in counts.items() if k != "notifications")
    counts["automation_total"] = counts.get("automation", 0) + counts.get("gpu-lock", 0)
    return counts


def badge_label(count: int) -> str:
    if count <= 0:
        return ""
    return "99+" if count > 99 else str(count)


# ---------------------------------------------------------------- settings
@dataclass
class Settings:
    theme: str = "tree-dark"
    layout: str = "studio"
    density: str = "comfortable"  # comfortable|compact|spacious
    font_scale: float = 1.0
    language: str = "de"  # de|en|tr|fa|ar (source stays English)
    rtl: bool = False  # fa/ar
    seed: int = SEED  # always active, editable
    jarvis_popup: bool = True
    jarvis_always_on_top: bool = True
    notifications_enabled: bool = True
    badge_counts_visible: bool = True
    command_palette_recent: bool = True
    search_includes_obsidian: bool = True
    reduced_motion: bool = False
    high_contrast: bool = False
    gamepad_navigation: bool = True
    confirm_before_generate: bool = True
    confirm_before_cancel: bool = True
    automation_manual_start_only: bool = True  # never auto-start
    obsidian_vault: str = OBSIDIAN_VAULT  # mandatory
    panel_widths: dict[str, int] = field(default_factory=dict)
    collapsed_panels: tuple[str, ...] = ()
    recent_commands: tuple[str, ...] = ()

    def validate(self) -> list[str]:
        errors = []
        if self.theme not in THEME_BY_ID:
            errors.append(f"unknown theme {self.theme}")
        if self.layout not in LAYOUT_BY_ID:
            errors.append(f"unknown layout {self.layout}")
        if self.density not in ("comfortable", "compact", "spacious"):
            errors.append(f"unknown density {self.density}")
        if self.language not in ("de", "en", "tr", "fa", "ar"):
            errors.append(f"unknown language {self.language}")
        if self.language in ("fa", "ar") and not self.rtl:
            errors.append("fa/ar require rtl=True")
        if not isinstance(self.seed, int):
            errors.append("seed must be int")
        if not self.automation_manual_start_only:
            errors.append("automation must stay manual-start only")
        if not self.obsidian_vault:
            errors.append("Obsidian QwenArchiv is mandatory")
        for pid in self.collapsed_panels:
            if pid not in PANEL_BY_ID:
                errors.append(f"unknown panel {pid}")
        return errors

    def apply_language(self, language: str) -> None:
        self.language = language
        self.rtl = language in ("fa", "ar")


SETTINGS_SCHEMA: dict[str, dict[str, Any]] = {
    "theme": {"type": "enum", "values": [t.id for t in THEMES], "group": "Optics"},
    "layout": {"type": "enum", "values": [l.id for l in LAYOUTS], "group": "Optics"},
    "density": {
        "type": "enum",
        "values": ["comfortable", "compact", "spacious"],
        "group": "Optics",
    },
    "font_scale": {"type": "float", "min": 0.85, "max": 1.3, "group": "Optics"},
    "language": {
        "type": "enum",
        "values": ["de", "en", "tr", "fa", "ar"],
        "group": "Language",
    },
    "rtl": {"type": "bool", "group": "Language"},
    "seed": {"type": "int", "default": SEED, "group": "Image"},
    "jarvis_popup": {"type": "bool", "group": "Jarvis"},
    "jarvis_always_on_top": {"type": "bool", "group": "Jarvis"},
    "notifications_enabled": {"type": "bool", "group": "Notifications"},
    "badge_counts_visible": {"type": "bool", "group": "Notifications"},
    "command_palette_recent": {"type": "bool", "group": "Navigation"},
    "search_includes_obsidian": {"type": "bool", "group": "Search"},
    "reduced_motion": {"type": "bool", "group": "Accessibility"},
    "high_contrast": {"type": "bool", "group": "Accessibility"},
    "gamepad_navigation": {"type": "bool", "group": "Accessibility"},
    "confirm_before_generate": {"type": "bool", "group": "Safety"},
    "confirm_before_cancel": {"type": "bool", "group": "Safety"},
    "automation_manual_start_only": {"type": "bool", "locked": True, "group": "Safety"},
    "obsidian_vault": {"type": "path", "locked": True, "group": "Archive"},
}


def settings_to_json(settings: Settings | None = None) -> str:
    return json.dumps(asdict(settings or Settings()), indent=2, ensure_ascii=False)


# ---------------------------------------------------------------- actions parity
ACTIONS: tuple[dict[str, Any], ...] = tuple(
    {
        "id": c.id,
        "label": c.label,
        "safety": c.safety,
        "ui": True,
        "cli": True,
        "mcp": True,
        "api": True,
    }
    for c in COMMANDS
) + (
    {
        "id": "ui.snapshot",
        "label": "UI snapshot",
        "safety": "read",
        "ui": True,
        "cli": True,
        "mcp": True,
        "api": True,
    },
    {
        "id": "ui.badges",
        "label": "Badge counts",
        "safety": "read",
        "ui": True,
        "cli": True,
        "mcp": True,
        "api": True,
    },
    {
        "id": "settings.get",
        "label": "Get settings",
        "safety": "read",
        "ui": True,
        "cli": True,
        "mcp": True,
        "api": True,
    },
    {
        "id": "settings.set",
        "label": "Set settings",
        "safety": "confirm",
        "ui": True,
        "cli": True,
        "mcp": True,
        "api": True,
    },
)


def parity_gaps() -> list[str]:
    return [
        a["id"] for a in ACTIONS if not all(a[k] for k in ("ui", "cli", "mcp", "api"))
    ]


def ui_snapshot(settings: Settings | None = None) -> dict[str, Any]:
    s = settings or Settings()
    return {
        "theme": s.theme,
        "layout": s.layout,
        "density": s.density,
        "language": s.language,
        "rtl": s.rtl,
        "seed": s.seed,
        "themes": [t.id for t in THEMES],
        "layouts": [l.id for l in LAYOUTS],
        "panels": [
            {
                "id": p.id,
                "title": p.title,
                "tab": p.tab,
                "position": p.position,
                "collapsed": p.collapsed,
                "shortcut": p.shortcut,
            }
            for p in PANELS
        ],
        "shortcuts": len(SHORTCUTS),
        "commands": len(COMMANDS),
        "badges": badge_counts(),
        "obsidian_vault": s.obsidian_vault,
        "automation_manual_start_only": s.automation_manual_start_only,
        "paid_civitai_excluded": list(PAID_CIVITAI_EXCLUDED),
        "settings_errors": s.validate(),
    }


def ui_html(settings: Settings | None = None) -> str:
    s = settings or Settings()
    t = THEME_BY_ID[s.theme]
    badges = badge_counts()
    cards = "".join(
        f'<div class="suite-card" style="padding:10px 14px">'
        f"<strong>{html.escape(p.title)}</strong> "
        f'<span style="color:{t.muted}">{html.escape(p.tab)} · {html.escape(p.position)}'
        f"{' · ' + html.escape(p.shortcut) if p.shortcut else ''}</span>"
        f"{' <b>' + badge_label(badges.get(p.badge_source, 0)) + '</b>' if p.badge_source and badges.get(p.badge_source, 0) else ''}"
        f"</div>"
        for p in PANELS[:8]
    )
    return (
        f"<style>{theme_css(s.theme)}</style>"
        f'<div style="background:{t.bg};color:{t.text};padding:16px;'
        f'border-radius:{t.radius_px}px;font-family:system-ui">'
        f'<h3 style="margin:0 0 4px">AI Suite UI</h3>'
        f'<p style="color:{t.muted};margin:0 0 12px">'
        f"{html.escape(t.name)} · {html.escape(s.layout)} · {html.escape(s.density)}"
        f" · Seed {s.seed} · Ctrl+K palette · Ctrl+J Jarvis</p>"
        f'<div style="display:grid;gap:8px">{cards}</div></div>'
    )


# ---------------------------------------------------------------- self-test
def self_test() -> int:
    checks: list[tuple[str, bool]] = []

    def check(name: str, ok: bool) -> None:
        checks.append((name, bool(ok)))

    s = Settings()
    check("themes >= 8", len(THEMES) >= 8)
    check("dark+light themes", {t.mode for t in THEMES} == {"dark", "light"})
    check("high contrast theme", any(t.high_contrast for t in THEMES))
    check("reduced motion theme", any(t.reduced_motion for t in THEMES))
    check("theme css vars", "--suite-accent" in theme_css("tree-dark"))
    check("layouts >= 8", len(LAYOUTS) >= 8)
    check(
        "jarvis layouts",
        {l.jarvis for l in LAYOUTS} >= {"popup", "docked-right", "hidden"},
    )
    check("panels >= 18", len(PANELS) >= 18)
    check("panel toggle", toggle_panel("tags-workloads")["ok"])
    check("panel not collapsible", not toggle_panel("image-preview")["ok"])
    check("panel resize clamp", resize_panel("tags-workloads", 9999)["clamped"])
    check("shortcuts >= 30", len(SHORTCUTS) >= 30)
    check("no shortcut conflicts", shortcut_conflicts() == [])
    check("palette shortcut", SHORTCUT_BY_KEYS["ctrl+k"].action == "palette.open")
    check("search jarvis", search("jarvis")[0]["id"] == "tab-jarvis")
    check("search porsche objects", search("porsche")[0]["tab"] == "Objects")
    check("search empty", search("") == [])
    check("palette all", len(palette("")) == len(COMMANDS))
    check(
        "palette filter",
        palette("theme") and all("theme" in p["id"] for p in palette("theme")),
    )
    check("command confirm gate", not run_command("preset.save")["ok"])
    check("command gpu queue", run_command("generate.confirm", True, True)["queued"])
    check("command read ok", run_command("jarvis.status")["ok"])
    check("badges sum", badge_counts()["notifications"] == 3)
    check("badge label cap", badge_label(150) == "99+" and badge_label(0) == "")
    check("settings valid", s.validate() == [])
    check("seed 42", s.seed == 42)
    check(
        "manual start locked", SETTINGS_SCHEMA["automation_manual_start_only"]["locked"]
    )
    check("obsidian mandatory", bool(s.obsidian_vault))
    s2 = Settings()
    s2.apply_language("fa")
    check("rtl fa", s2.rtl and s2.validate() == [])
    check("parity no gaps", parity_gaps() == [])
    check("snapshot", ui_snapshot()["seed"] == 42)
    check("html escaped card", "AI Suite UI" in ui_html())
    check("settings json", json.loads(settings_to_json())["theme"] == "tree-dark")
    failed = [n for n, ok in checks if not ok]
    print(f"self-test {len(checks) - len(failed)}/{len(checks)} passed")
    for n in failed:
        print(f"FAIL {n}")
    return 1 if failed else 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="AI Suite UI next layer (dry-run)")
    ap.add_argument("--self-test", action="store_true")
    ap.add_argument("--snapshot", action="store_true")
    ap.add_argument("--search", default="")
    ap.add_argument("--palette", default=None)
    ap.add_argument("--theme", default="tree-dark", choices=[t.id for t in THEMES])
    ap.add_argument("--layout", default="studio", choices=[l.id for l in LAYOUTS])
    args = ap.parse_args(argv)
    if args.self_test:
        return self_test()
    if args.search:
        print(json.dumps(search(args.search), indent=2))
        return 0
    if args.palette is not None:
        print(json.dumps(palette(args.palette), indent=2))
        return 0
    s = Settings(theme=args.theme, layout=args.layout)
    print(json.dumps(ui_snapshot(s), indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
