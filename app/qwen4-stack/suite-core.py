"""Shared AI Suite core.

English is the source language for code, identifiers, UI source strings, AI
instructions, MCP, CLI and API. Translations live in suite-i18n.json.

This module uses only the Python standard library. Reading registries never
starts a program, loads a model or calls a GPU endpoint.
"""

import copy
import importlib.util
import json
import os
import re
import sys
import tempfile
import threading
from datetime import UTC, datetime
from pathlib import Path

# This file is also loaded by path from legacy launchers outside sys.path.
_guard_spec = importlib.util.spec_from_file_location(
    "suite_guard", Path(__file__).with_name("suite_guard.py")
)
_guard = importlib.util.module_from_spec(_guard_spec)
_guard_spec.loader.exec_module(_guard)
_read_lock = _guard.read_gpu_lock

STACK = Path(os.environ.get("SUITE_STACK_DIR") or Path(__file__).resolve().parent)
REGISTRY_PATH = STACK / "program-registry.json"
ACTIONS_PATH = STACK / "suite-actions.json"
SETTINGS_PATH = STACK / "suite-settings.json"
CAPABILITIES_PATH = STACK / "suite-capabilities.json"
I18N_PATH = STACK / "suite-i18n.json"
OPENAPI_PATH = STACK / "suite-openapi.json"
AUDIT_PATH = STACK / "suite-audit.jsonl"
GPU_LOCK_PATH = STACK / "gpu-lock.json"
PIPELINE_PATH = STACK / "unified-image-pipeline.py"
PIPELINE_RUN_ROOT = STACK / "image-runs"
PIPELINE_PRESET_STORE = STACK / "image-presets-versioned.json"
PIPELINE_BENCH_ROOT = STACK / "image-benches"
CHAIN_PRESET_NAMES = ["noor-k9", "ebony-m8", "pipe-mk", "pipe-km"]


def chain_presets():
    return list(CHAIN_PRESET_NAMES)


OMP_PROFILE_PATH = STACK.parent / "models/llm/qwen4-35b-a3b/models-omp.ini"
LU_PROFILE_PATH = OMP_PROFILE_PATH.with_name("models-lu.ini")

CORE_IMAGE_MODELS = [
    {"id": "moody-krea2", "family": "Krea2", "role": "anatomy and skin"},
    {"id": "redmix-krea2-nvfp4", "family": "Krea2", "role": "skin and anatomy"},
    {"id": "krea18-nvfp4", "family": "Krea2", "role": "anatomy"},
    {"id": "krome-krea2-nvfp4", "family": "Krea2", "role": "anatomy"},
    {"id": "muse-yogi-krea2-nvfp4", "family": "Krea2", "role": "anatomy"},
    {"id": "jib-moss", "family": "MOSS", "role": "pose, bed and wet sheets"},
    {"id": "noctq-v4", "family": "Qwen Image", "role": "special case"},
    {"id": "flux3-klein", "family": "Flux3", "role": "special case, keep flux2-vae"},
    {
        "id": "qwen-image-2.1-nvfp4",
        "family": "Qwen Image",
        "role": "editing and generation",
    },
    {"id": "mop-insta-xl", "family": "SDXL", "role": "fast generation"},
    {"id": "dirty-realism-xl", "family": "SDXL", "role": "fast generation"},
]

TAG_RULES = {
    "wet sheets": {"chain": "ebony-m8", "prompt_add": "wet sheets"},
    "hands spreading": {"chain": "ebony-m8", "prompt_add": "both hands spreading"},
    "amateur": {"chain": "ebony-m8", "prompt_add": "amateur phone photo"},
    "flash": {"chain": "ebony-m8", "prompt_add": "harsh direct phone flash"},
    "freckles": {"chain": "ebony-m8", "prompt_add": "freckles, visible pores"},
    "real skin": {"chain": "pipe-mk", "prompt_add": "detailed natural skin"},
    "natural light": {"chain": "pipe-mk", "prompt_add": "natural light"},
    "detail enhancer": {"chain": "pipe-mk", "prompt_add": "high detail"},
    "tile control": {"chain": "pipe-mk", "prompt_add": "tile control"},
    "upscale": {"chain": "ebony-m8", "prompt_add": "upscale after generation"},
    "inpaint fix": {"chain": "fix", "prompt_add": "correct marked errors"},
}


def load_json(path, default):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8-sig"))
    except Exception as exc:
        return {**default, "error": str(exc), "path": str(path)}


def gpu_lock():
    return _read_lock(GPU_LOCK_PATH)


def require_gpu_unlocked(action):
    lock = gpu_lock()
    if lock.get("active"):
        raise RuntimeError(
            f"GPU lock active; {action} is blocked. {lock.get('reason', '')}"
        )
    return lock


def load_registry():
    return load_json(REGISTRY_PATH, {"tree": {}})


def load_actions():
    return load_json(ACTIONS_PATH, {"actions": []})


def describe_action(action_id):
    for action in load_actions().get("actions") or []:
        if action.get("id") == action_id:
            return action
    raise ValueError(f"Unknown action: {action_id}")


def load_settings():
    data = load_json(
        SETTINGS_PATH,
        {
            "language": "en",
            "source_language": "en",
            "ui_language": "en",
            "code_language": "en",
            "ai_language": "en",
            "mcp_language": "en",
            "cli_language": "en",
            "api_language": "en",
            "translation_languages": ["de", "tr", "fa", "ar"],
            "audit_log": True,
            "audit_include_content": False,
        },
    )
    return _guard.runtime_settings(data)


def shared_status():
    import runpy

    return runpy.run_path(str(Path(__file__).with_name("suite_v3.py")))["report"]()


def load_capabilities():
    data = load_json(CAPABILITIES_PATH, {"capabilities": [], "acceptance_matrix": []})
    return {**data, **shared_status()}


def load_i18n():
    return load_json(
        I18N_PATH,
        {
            "source_language": "en",
            "default_ui_language": "en",
            "translation_languages": ["de", "tr", "fa", "ar"],
            "strings": {},
        },
    )


def load_openapi():
    return load_json(OPENAPI_PATH, {"openapi": "3.1.0", "paths": {}})


def audit_action(action, status, interface="suite", error=None):
    try:
        if not load_settings().get("audit_log", True):
            return
        record = {
            "timestamp": datetime.now(UTC).isoformat(),
            "action": action,
            "interface": interface,
            "status": status,
            "gpu_lock_active": bool(gpu_lock().get("active")),
        }
        if error:
            record["error_type"] = type(error).__name__
        with AUDIT_PATH.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")
    except Exception:
        pass


def result_envelope(action, data=None, error=None, interface="cli"):
    blocked = isinstance(error, PermissionError) or bool(
        error and "GPU lock active" in str(error)
    )
    return {
        "ok": error is None,
        "status": "blocked" if blocked else ("error" if error else "ok"),
        "action": action,
        "data": data,
        "error": (
            {"type": type(error).__name__, "message": str(error)} if error else None
        ),
        "meta": {
            "timestamp": datetime.now(UTC).isoformat(),
            "gpu_lock_active": bool(gpu_lock().get("active")),
            "interface": interface,
        },
    }


def tree_lines(node, depth=0):
    if not isinstance(node, dict):
        return []
    mark = (
        "OK"
        if node.get("paths")
        and all(Path(str(v)).exists() for v in node["paths"].values())
        else ("--" if node.get("paths") else "  ")
    )
    endpoint = f" · {node['endpoint']}" if node.get("endpoint") else ""
    safety = f" · {node['safety']}" if node.get("safety") else ""
    lines = [
        f"{'  ' * depth}- [{mark}] {node.get('name', node.get('id', '?'))} ({node.get('kind', '')}){endpoint}{safety}"
    ]
    for key, value in (node.get("paths") or {}).items():
        lines.append(
            f"{'  ' * (depth + 1)}  {key}: {value} {'[exists]' if Path(str(value)).exists() else '[missing]'}"
        )
    for issue in node.get("known_issues") or []:
        lines.append(f"{'  ' * (depth + 1)}  ! {issue}")
    for child in node.get("children") or []:
        lines.extend(tree_lines(child, depth + 1))
    profiles = node.get("profiles")
    if isinstance(profiles, dict):
        for profile_id, profile in profiles.items():
            lines.append(
                f"{'  ' * (depth + 1)}- Profile {profile_id}: {profile.get('name', '')} · {profile.get('ini', '')}"
            )
            lines.append(
                f"{'  ' * (depth + 2)}  placement: {profile.get('placement', '')}"
            )
    return lines


def program_tree_text():
    registry = load_registry()
    lock = gpu_lock()
    lines = [
        f"GPU lock: {'ACTIVE' if lock.get('active') else 'inactive'}",
        str(lock.get("reason", "")),
        "",
    ]
    lines.extend(tree_lines(registry.get("tree") or {}))
    return "\n".join(lines)


def parse_llama_ini(path):
    sections = {}
    current = None
    for raw in Path(path).read_text(encoding="utf-8", errors="replace").splitlines():
        line = raw.strip()
        if not line or line.startswith(("#", ";")):
            continue
        if line.startswith("[") and line.endswith("]"):
            current = line[1:-1]
            sections[current] = {}
            continue
        if current and "=" in line:
            key, value = line.split("=", 1)
            sections[current][key.strip()] = value.strip()
    return sections


def llama_profiles_text(profile="omp"):
    path = LU_PROFILE_PATH if str(profile).lower() == "lu" else OMP_PROFILE_PATH
    roles = {}

    def collect(node):
        if isinstance(node, dict):
            if isinstance(node.get("model_roles"), dict):
                roles.update(node["model_roles"])
            for child in node.get("children") or []:
                collect(child)

    collect(load_registry().get("tree") or {})
    lines = [f"Profile: {profile}", f"INI: {path}", ""]
    try:
        parsed = parse_llama_ini(path)
    except Exception as exc:
        return "\n".join(lines + [f"ERROR: {exc}"])
    for name, cfg in parsed.items():
        flags = []
        if cfg.get("mmproj"):
            flags.append("vision/mmproj")
        if cfg.get("lora"):
            flags.append("LoRA")
        if cfg.get("spec-draft-model"):
            flags.append("MTP draft")
        if cfg.get("embedding") == "true":
            flags.append("embedding")
        if cfg.get("rerank") == "true":
            flags.append("reranker")
        lines.append(
            f"- {name}: {cfg.get('device', '?')} · ctx {cfg.get('ctx-size', '?')} · "
            f"startup {cfg.get('load-on-startup', '?')} · sleep {cfg.get('sleep-idle-seconds', '?')}s · "
            f"{', '.join(flags) or 'text'}"
        )
        lines.append(f"  role: {roles.get(name, '')}")
        lines.append(f"  model: {Path(cfg.get('model', '')).name}")
    return "\n".join(lines)


def actions_text():
    lines = []
    for action in load_actions().get("actions") or []:
        interfaces = ", ".join(
            f"{k}={v}" for k, v in (action.get("interfaces") or {}).items()
        )
        lines.append(
            f"- {action.get('id')}: {action.get('title')} · {action.get('safety')} · "
            f"confirmation={action.get('confirmation')} · gpu_lock={action.get('gpu_lock')}"
        )
        lines.append(f"  {interfaces}")
        if action.get("status"):
            lines.append(f"  status: {action['status']}")
    return "\n".join(lines)


def capabilities_text():
    data = load_capabilities()
    lines = [json.dumps(data["sharedSetupV3"], sort_keys=True)]
    for item in data.get("capabilities") or []:
        lines.append(
            f"- {item.get('area')}: {item.get('status')} · {item.get('suite')}"
        )
        lines.append(f"  reference: {item.get('reference')}")
    lines.append("")
    lines.append("Acceptance matrix:")
    for item in data.get("acceptance_matrix") or []:
        lines.append(
            f"- {item.get('feature')}: {item.get('status')} · "
            f"input={', '.join(item.get('input') or [])} · device={', '.join(item.get('device') or [])}"
        )
    return "\n".join(lines)


def build_tag_config(
    tags=None,
    characters=None,
    prompt="",
    country="",
    country_mix="",
    sliders=None,
    body=None,
    piercings=None,
    body_preset="",
    location="",
    lighting="",
    bdsm=False,
    bdsm_intensity=1,
):
    tags = [str(tag).strip() for tag in (tags or []) if str(tag).strip()]
    characters = [str(name).strip() for name in (characters or []) if str(name).strip()]
    prompt_parts = [str(prompt).strip()] if str(prompt).strip() else []
    chains = []
    for tag in tags:
        rule = TAG_RULES.get(tag.lower(), {})
        if rule.get("prompt_add"):
            prompt_parts.append(rule["prompt_add"])
        elif tag not in prompt_parts:
            prompt_parts.append(tag)
        if rule.get("chain") and rule["chain"] not in chains:
            chains.append(rule["chain"])
    prompt_parts.extend(characters)
    return {
        "tags": tags,
        "tag_details": [
            TAG_CATALOG_BY_LABEL.get(tag.lower(), {"label": tag, "category": "custom"})
            for tag in tags
        ]
        if "TAG_CATALOG_BY_LABEL" in globals()
        else [],
        "characters": characters,
        "prompt": ", ".join(prompt_parts),
        "chain_candidates": chains or ["ebony-m8", "noor-k9"],
        "loras": "auto per tag; exact LoRA mapping is verified in the bench plan",
        "package_plan": tag_package_plan(
            tags,
            characters,
            prompt,
            country=country,
            country_mix=country_mix,
            sliders=sliders,
        )
        if "tag_package_plan" in globals()
        else {},
        "execution": "config only; generation is a separate GPU action",
    }


SETTING_RULES = {
    "ui_language": {"type": str, "values": ["en", "de", "tr", "fa", "ar"]},
    "theme": {"type": str, "values": ["system", "dark", "light"]},
    "density": {"type": str, "values": ["comfortable", "compact"]},
    "font_scale": {"type": (int, float), "min": 0.85, "max": 1.35},
    "reduced_motion": {"type": str, "values": ["system", "reduce", "allow"]},
    "forced_colors": {"type": str, "values": ["system", "force"]},
    "confirm_gpu_actions": {"type": bool},
    "confirm_program_control": {"type": bool},
    "audit_log": {"type": bool},
    "mode_switch_policy": {"type": str, "values": ["manual", "automatic"]},
    "warn_open_processes": {"type": bool},
}
IMMUTABLE_SETTINGS = {
    "language",
    "source_language",
    "code_language",
    "ai_language",
    "mcp_language",
    "cli_language",
    "api_language",
    "audit_include_content",
}


_settings_mutex = threading.Lock()


def update_settings(changes, confirm=False):
    with _settings_mutex:
        return _update_settings(changes, confirm)


def _update_settings(changes, confirm):
    if confirm is not True:
        raise PermissionError("Settings update requires explicit confirmation.")
    if not isinstance(changes, dict) or not changes:
        raise ValueError("Settings changes must be a non-empty object.")
    unknown = sorted(set(changes) - set(SETTING_RULES) - IMMUTABLE_SETTINGS)
    if unknown:
        raise ValueError(f"Unknown settings: {', '.join(unknown)}")
    immutable = sorted(set(changes) & IMMUTABLE_SETTINGS)
    if immutable:
        raise ValueError(
            f"Immutable language/audit settings cannot be changed: {', '.join(immutable)}"
        )
    for key, value in changes.items():
        rule = SETTING_RULES[key]
        expected = rule["type"]
        if expected is bool and not isinstance(value, bool):
            raise ValueError(f"Setting {key} must be boolean.")
        if expected is not bool and (
            isinstance(value, bool) or not isinstance(value, expected)
        ):
            raise ValueError(f"Setting {key} has the wrong type.")
        if "values" in rule and value not in rule["values"]:
            raise ValueError(
                f"Setting {key} must be one of: {', '.join(rule['values'])}"
            )
        if "min" in rule and not rule["min"] <= float(value) <= rule["max"]:
            raise ValueError(
                f"Setting {key} must be between {rule['min']} and {rule['max']}."
            )
    if SETTINGS_PATH.exists():
        settings = json.loads(SETTINGS_PATH.read_text(encoding="utf-8-sig"))
        if not isinstance(settings, dict):
            raise ValueError("Invalid settings file. Expected an object.")
    else:
        settings = load_settings()
        settings.pop("error", None)
        settings.pop("path", None)
    settings.update(changes)
    settings["language"] = "en"
    settings["source_language"] = "en"
    settings["code_language"] = "en"
    settings["ai_language"] = "en"
    settings["mcp_language"] = "en"
    settings["cli_language"] = "en"
    settings["api_language"] = "en"
    settings["audit_include_content"] = False
    with tempfile.NamedTemporaryFile(
        dir=SETTINGS_PATH.parent, mode="w", encoding="utf-8", delete=False
    ) as handle:
        temporary = Path(handle.name)
        try:
            json.dump(settings, handle, ensure_ascii=False, indent=2, allow_nan=False)
            handle.close()
            temporary.replace(SETTINGS_PATH)
        finally:
            handle.close()
            temporary.unlink(missing_ok=True)
    audit_action("settings.update", "ok", "core")
    return settings


CHARACTER_SOURCES = [
    ("unsloth_characters", Path.home() / ".unsloth/studio/characters"),
    ("unsloth_exports", Path.home() / ".unsloth/studio/exports"),
    (
        "locally_uncensored_installed",
        STACK.parent / "models/llm/locally-uncensored/installed",
    ),
]
CHARACTER_EXTENSIONS = {".safetensors", ".gguf", ".img", ".json", ".yaml", ".yml"}


def list_characters():
    characters = []
    for source, folder in CHARACTER_SOURCES:
        if not folder.exists():
            characters.append(
                {"source": source, "path": str(folder), "exists": False, "items": []}
            )
            continue
        items = []
        for path in sorted(folder.iterdir(), key=lambda item: item.name.lower()):
            if path.is_file() and path.suffix.lower() in CHARACTER_EXTENSIONS:
                items.append(
                    {
                        "name": path.stem,
                        "file": path.name,
                        "path": str(path),
                        "size_bytes": path.stat().st_size,
                    }
                )
        characters.append(
            {"source": source, "path": str(folder), "exists": True, "items": items}
        )
    return characters


PRESETS_PATH = STACK / "chain-presets.json"


def export_presets(presets, filename="chain-presets.json"):
    target = (STACK / Path(filename).name).resolve()
    if target.parent != STACK.resolve():
        raise ValueError("Preset export must stay inside the qwen4-stack folder.")
    target.write_text(
        json.dumps(presets, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    audit_action("image.presets.export", "ok", "core")
    return {"path": str(target), "presets": sorted(presets)}


def import_presets(filename="chain-presets.json"):
    source = (STACK / Path(filename).name).resolve()
    if source.parent != STACK.resolve():
        raise ValueError("Preset import must stay inside the qwen4-stack folder.")
    data = json.loads(source.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("Preset file must contain a JSON object.")
    audit_action("image.presets.import", "ok", "core")
    return {"path": str(source), "presets": data}


def _tag(category, label, chain="ebony-m8", prompt=None):
    return {
        "category": category,
        "label": label,
        "chain": chain,
        "prompt_add": prompt or label,
    }


TAG_CATALOG = [
    _tag("pose", "cameltoe"),
    _tag("pose", "legs spread wide"),
    _tag("pose", "hands spreading"),
    _tag("pose", "masturbation"),
    _tag("pose", "fingering"),
    _tag("pose", "lying on back"),
    _tag("pose", "lying on side"),
    _tag("pose", "kneeling"),
    _tag("pose", "standing"),
    _tag("pose", "sitting on bed"),
    _tag("pose", "arched back"),
    _tag("pose", "looking at camera"),
    _tag("anatomy", "tiny"),
    _tag("anatomy", "thick"),
    _tag("anatomy", "petite frame"),
    _tag("anatomy", "thick thighs"),
    _tag("anatomy", "innie"),
    _tag("anatomy", "meaty labia"),
    _tag("anatomy", "big labia"),
    _tag("anatomy", "closed labia"),
    _tag("anatomy", "large mons pubis"),
    _tag("anatomy", "phat pussy"),
    _tag("anatomy", "detailed vulva"),
    _tag("anatomy", "saggy labia"),
    _tag("anatomy", "high mileage"),
    _tag("anatomy", "open pussy"),
    _tag("anatomy", "spread pussy"),
    _tag("anatomy", "gape vag"),
    _tag("anatomy", "gape ass"),
    _tag("anatomy", "gape both"),
    _tag("anatomy", "open anus"),
    _tag("anatomy", "areola"),
    _tag("anatomy", "stubble"),
    _tag("anatomy", "wet"),
    _tag("anatomy", "squirt"),
    _tag("anatomy", "damp patch"),
    _tag("anatomy", "vag spread"),
    _tag("anatomy", "loose"),
    _tag("anatomy", "bruises"),
    _tag("skin", "freckles"),
    _tag("skin", "real skin", "pipe-mk"),
    _tag("skin", "visible pores", "pipe-mk"),
    _tag("skin", "natural skin texture", "pipe-mk"),
    _tag("skin", "wet skin"),
    _tag("skin", "sweaty skin"),
    _tag("skin", "tan lines"),
    _tag("skin", "beauty marks"),
    _tag("skin", "body hair"),
    _tag("clothing", "completely nude"),
    _tag("clothing", "lingerie"),
    _tag("clothing", "stockings"),
    _tag("clothing", "oversized shirt"),
    _tag("clothing", "towel"),
    _tag("clothing", "wet shirt"),
    _tag("clothing", "underwear pulled aside"),
    _tag("clothing", "no makeup"),
    _tag("scene", "bed"),
    _tag("scene", "wet sheets"),
    _tag("scene", "messy bed"),
    _tag("scene", "hotel room"),
    _tag("scene", "bathroom mirror"),
    _tag("scene", "shower"),
    _tag("scene", "sofa"),
    _tag("scene", "floor"),
    _tag("scene", "window light", "pipe-mk"),
    _tag("scene", "night room"),
    _tag("light", "amateur"),
    _tag("light", "candid"),
    _tag("light", "snapshot"),
    _tag("light", "smartphone photo"),
    _tag("light", "flash"),
    _tag("light", "natural light", "pipe-mk"),
    _tag("light", "afterlight", "pipe-mk"),
    _tag("light", "soft light", "pipe-mk"),
    _tag("light", "harsh flash"),
    _tag("light", "low light"),
    _tag("light", "golden hour", "pipe-mk"),
    _tag("camera", "closeup"),
    _tag("camera", "full body"),
    _tag("camera", "selfie"),
    _tag("camera", "pov"),
    _tag("camera", "phone photo"),
    _tag("camera", "mirror selfie"),
    _tag("camera", "top-down view"),
    _tag("camera", "low angle"),
    _tag("camera", "sharp focus", "pipe-mk"),
    _tag("camera", "motion blur"),
    _tag("quality", "detail enhancer", "pipe-mk"),
    _tag("quality", "tile control", "pipe-mk"),
    _tag("quality", "upscale"),
    _tag("quality", "inpaint fix", "fix"),
    _tag("quality", "mystic", "pipe-mk"),
    _tag("quality", "unchained", "pipe-mk"),
    _tag("quality", "realism enhancer", "pipe-mk"),
    _tag("quality", "skin detail", "pipe-mk"),
    _tag("quality", "face detail", "pipe-mk"),
    _tag("quality", "hand fix", "fix"),
    _tag("slider", "breast slider"),
    _tag("slider", "ass slider"),
    _tag("slider", "weight slider"),
    _tag("slider", "age slider"),
    _tag("slider", "hair slider"),
    _tag("slider", "mood slider"),
    _tag("slider", "light slider"),
    _tag("slider", "detail slider"),
    _tag("slider", "realism slider"),
    _tag("slider", "amateur slider"),
    _tag("slider", "breast size"),
    _tag("slider", "small breasts"),
    _tag("slider", "large breasts"),
    _tag("slider", "butt size"),
    _tag("slider", "small butt"),
    _tag("slider", "large butt"),
    _tag("slider", "height"),
    _tag("slider", "short"),
    _tag("slider", "tall"),
    _tag(
        "person",
        "teen",
        prompt="18-year-old adult girl, young, innocent, petite, youthful adult, dental braces on teeth",
    ),
    _tag(
        "person", "milf", prompt="35-year-old woman, middle-aged, well-rounded, mature"
    ),
    _tag("person", "granny", prompt="50-year-old woman, mature, well-rounded"),
    _tag("person", "middle eastern"),
    _tag("person", "black"),
    _tag("person", "white"),
    _tag("person", "redhead"),
    _tag("person", "brunette"),
    _tag("person", "blonde"),
    _tag("person", "asian"),
    _tag("person", "southeast asian"),
    _tag("person", "african"),
    _tag("person", "latina"),
    _tag("person", "european"),
    _tag("person", "ebony"),
    _tag("person", "adult woman"),
    _tag("person", "long black hair"),
    _tag("person", "curly hair"),
    _tag("person", "straight hair"),
    _tag("person", "natural expression"),
    _tag("person", "focused expression"),
    _tag("person", "amateur expression"),
    _tag("scene", "garage"),
    _tag("scene", "bedroom"),
    _tag("scene", "hospital"),
    _tag("scene", "adult classroom"),
    _tag("scene", "car interior"),
    _tag("scene", "hell"),
    _tag("scene", "heaven"),
    _tag("scene", "living room"),
    _tag("scene", "beach"),
    _tag("scene", "desert"),
    _tag("scene", "water"),
    _tag("scene", "swimming pool"),
    _tag("scene", "concrete wall"),
    _tag("scene", "forest"),
    _tag("scene", "kitchen"),
    _tag("scene", "office"),
    _tag("scene", "rooftop"),
    _tag("scene", "street night"),
    _tag("scene", "dungeon"),
    _tag("scene", "castle"),
    _tag("scene", "spaceship"),
    _tag("scene", "sauna"),
    _tag("scene", "gym"),
    _tag("scene", "library"),
    _tag("light", "studio light"),
    _tag("light", "camera flash"),
    _tag("light", "sunlight"),
    _tag("light", "moonlight"),
    _tag("light", "night vision"),
    _tag("light", "candlelight"),
    _tag("light", "neon light"),
    _tag("light", "red light"),
    _tag("light", "blue light"),
    _tag("light", "backlight"),
    _tag("light", "rim light"),
    _tag("light", "overcast light"),
    _tag("light", "sunset light"),
    _tag("light", "sunrise light"),
    _tag("light", "fluorescent light"),
    _tag("light", "tv light"),
    _tag("light", "firelight"),
    _tag("light", "underwater light"),
    _tag("light", "spotlight"),
    _tag("light", "laser light"),
    _tag("bdsm", "bdsm"),
    _tag("bdsm", "bondage"),
    _tag("bdsm", "bound"),
    _tag("bdsm", "forced orgasm roleplay"),
    _tag("bdsm", "whipped"),
    _tag("bdsm", "scratches"),
    _tag("bdsm", "skin redness"),
    _tag("bdsm", "fake blood"),
    _tag("bdsm", "bruises"),
    _tag("bdsm", "fear expression"),
    _tag("bdsm", "smeared lipstick"),
    _tag("bdsm", "smeared eye makeup"),
    _tag("bdsm", "tears"),
    _tag("bdsm", "rope marks"),
    _tag("bdsm", "handcuffs"),
    _tag("bdsm", "collar"),
    _tag("bdsm", "blindfold"),
    _tag("bdsm", "gag"),
    _tag("bdsm", "spanking marks"),
    _tag("bdsm", "dominant pose"),
    _tag("bdsm", "submissive pose"),
    _tag(
        "archetype",
        "tomboy",
        prompt="tomboy look, short messy hair, masculine clothing, no makeup, confident relaxed posture",
    ),
    _tag(
        "archetype",
        "nerd",
        prompt="nerd look, glasses, bookish styling, awkward cute expression, oversized sweater",
    ),
    _tag(
        "archetype",
        "prostitute look",
        prompt="street prostitute look, heavy makeup, tight revealing outfit, high heels, cheap jewelry",
    ),
    _tag(
        "archetype",
        "high class escort",
        prompt="high class escort look, elegant expensive dress, perfect makeup, luxury jewelry, confident posture",
    ),
    _tag(
        "archetype",
        "stripper",
        prompt="stripper look, glitter makeup, platform heels, revealing stage outfit, pole dancer styling",
    ),
    _tag(
        "archetype",
        "goth",
        prompt="goth look, black clothing, dark makeup, black lipstick, choker, pale skin",
    ),
    _tag(
        "archetype",
        "emo",
        prompt="emo look, side-swept dark hair, heavy eyeliner, black clothing, emotional expression",
    ),
    _tag(
        "archetype",
        "hijabi",
        prompt="hijabi look, elegant hijab, modest clothing, natural makeup",
    ),
    _tag(
        "archetype",
        "nun",
        prompt="nun look, nun habit, modest religious clothing, natural face",
    ),
    _tag(
        "archetype",
        "teacher",
        prompt="adult teacher look, glasses, blouse, pencil skirt, strict expression",
    ),
    _tag("archetype", "nurse", prompt="adult nurse look, nurse uniform, clean makeup"),
    _tag("archetype", "maid", prompt="maid look, maid outfit, apron, headband"),
    _tag(
        "archetype",
        "secretary",
        prompt="secretary look, office blouse, pencil skirt, glasses",
    ),
    _tag(
        "archetype",
        "businesswoman",
        prompt="businesswoman look, tailored suit, expensive watch, confident posture",
    ),
    _tag(
        "archetype",
        "cheerleader",
        prompt="adult cheerleader look, cheer uniform, ponytail, sporty makeup",
    ),
    _tag(
        "archetype",
        "athlete",
        prompt="athlete look, sporty clothing, toned body, sweat",
    ),
    _tag(
        "archetype",
        "gamer girl",
        prompt="gamer girl look, headset, oversized hoodie, RGB room light",
    ),
    _tag(
        "archetype",
        "e-girl",
        prompt="e-girl look, heavy blush, eyeliner, dyed hair, choker",
    ),
    _tag(
        "archetype",
        "alt girl",
        prompt="alt girl look, dyed hair, tattoos, piercings, black clothing",
    ),
    _tag(
        "archetype",
        "punk",
        prompt="punk look, mohawk or dyed hair, leather jacket, studs",
    ),
    _tag(
        "archetype",
        "biker girl",
        prompt="biker girl look, leather jacket, boots, tattoos",
    ),
    _tag(
        "archetype", "cowgirl", prompt="cowgirl look, cowboy hat, boots, denim shorts"
    ),
    _tag(
        "archetype",
        "princess",
        prompt="princess look, elegant dress, tiara, perfect makeup",
    ),
    _tag("archetype", "queen", prompt="queen look, royal dress, crown, luxury jewelry"),
    _tag(
        "archetype",
        "witch",
        prompt="witch look, dark dress, witch hat, mystical makeup",
    ),
    _tag(
        "archetype",
        "vampire",
        prompt="vampire look, pale skin, dark red lips, elegant dark dress",
    ),
    _tag(
        "archetype",
        "angel",
        prompt="angel look, white dress, soft makeup, glowing skin",
    ),
    _tag(
        "archetype",
        "demon girl",
        prompt="demon girl look, horns, dark makeup, red accents",
    ),
    _tag(
        "archetype",
        "catgirl",
        prompt="adult catgirl look, cat ears, tail, playful expression",
    ),
    _tag(
        "archetype",
        "bunny girl",
        prompt="adult bunny girl look, bunny ears, bodysuit, fishnet stockings",
    ),
    _tag(
        "archetype",
        "housewife",
        prompt="housewife look, casual home clothing, natural makeup, messy bun",
    ),
    _tag(
        "archetype",
        "milf teacher",
        prompt="adult milf teacher look, glasses, blouse, pencil skirt, mature confident expression",
    ),
    _tag(
        "archetype",
        "librarian",
        prompt="librarian look, glasses, cardigan, quiet expression",
    ),
    _tag(
        "archetype", "waitress", prompt="waitress look, diner uniform, apron, ponytail"
    ),
    _tag(
        "archetype", "bartender", prompt="bartender look, black shirt, confident smile"
    ),
    _tag(
        "archetype",
        "influencer",
        prompt="influencer look, perfect makeup, trendy outfit, ring light",
    ),
    _tag(
        "archetype",
        "model",
        prompt="fashion model look, perfect makeup, elegant pose, designer clothing",
    ),
    _tag(
        "archetype",
        "pornstar look",
        prompt="pornstar look, heavy glamorous makeup, long nails, revealing outfit",
    ),
    _tag(
        "archetype",
        "camgirl",
        prompt="camgirl look, webcam setup, lingerie, ring light",
    ),
    _tag(
        "archetype",
        "onlyfans girl",
        prompt="onlyfans girl look, selfie pose, lingerie, phone photo",
    ),
    _tag("body", "flat chested", prompt="flat chested, almost no breast volume"),
    _tag("body", "saggy breasts", prompt="saggy breasts, soft drooping breast shape"),
    _tag("body", "perky breasts", prompt="perky firm lifted breasts"),
    _tag(
        "face",
        "ugly",
        prompt="ugly plain face, unattractive features, asymmetrical face",
    ),
    _tag(
        "face",
        "beautiful",
        prompt="beautiful face, symmetrical features, attractive eyes and lips",
    ),
    _tag("face", "cute", prompt="cute face, soft cheeks, innocent adult expression"),
    _tag("face", "sexy face", prompt="sexy face, sultry eyes, full lips"),
    _tag("grooming", "messy", prompt="messy hair, messy makeup, untidy appearance"),
    _tag("grooming", "clean", prompt="clean appearance, neat hair, clean skin"),
    _tag(
        "grooming",
        "spotless",
        prompt="spotless skin, perfect clean appearance, no blemishes",
    ),
    _tag("skin", "acne", prompt="visible acne, pimples, blemished skin"),
    _tag("skin", "clear skin", prompt="clear skin, no acne, no blemishes"),
    _tag("face", "makeup", prompt="visible makeup, eyeliner, lipstick, blush"),
    _tag(
        "face",
        "heavy makeup",
        prompt="heavy glamorous makeup, strong eyeliner, dark lipstick",
    ),
    _tag(
        "face",
        "natural makeup",
        prompt="natural makeup, light foundation, soft lipstick",
    ),
    _tag(
        "face",
        "dental braces",
        prompt="dental braces on teeth, metal orthodontic braces",
    ),
    _tag("face", "metal braces", prompt="metal dental braces on teeth"),
    _tag("face", "colored braces", prompt="colored dental braces on teeth"),
    _tag("accessory", "anklet", prompt="anklet on ankle"),
    _tag("accessory", "necklace", prompt="necklace"),
    _tag("accessory", "choker", prompt="choker necklace"),
    _tag("accessory", "earrings", prompt="earrings"),
    _tag("accessory", "glasses", prompt="glasses"),
    _tag("accessory", "sunglasses", prompt="sunglasses"),
    _tag("accessory", "watch", prompt="wrist watch"),
    _tag("accessory", "ring", prompt="ring on finger"),
    _tag(
        "person",
        "college teen",
        prompt="18 to 22-year-old adult college girl, young adult, youthful, petite, colored two-tone hair, nose piercing",
    ),
    _tag(
        "person",
        "college girl",
        prompt="18 to 22-year-old adult college girl, young adult, youthful, campus styling",
    ),
    _tag(
        "hair", "colored hair", prompt="colored dyed hair, pink and blue two-tone hair"
    ),
    _tag(
        "hair",
        "two-tone hair",
        prompt="two-tone dyed hair, pink and blue hair sections",
    ),
    _tag(
        "hair",
        "pink blue hair",
        prompt="pink and blue two-tone hair, Harley Quinn style hair colors",
    ),
    _tag(
        "hair",
        "harley quinn hair",
        prompt="pink and blue two-tone pigtails, Harley Quinn style hair",
    ),
    _tag("hair", "pink hair", prompt="pink dyed hair"),
    _tag("hair", "blue hair", prompt="blue dyed hair"),
    _tag("hair", "purple hair", prompt="purple dyed hair"),
    _tag("hair", "green hair", prompt="green dyed hair"),
    _tag("accessory", "nose piercing", prompt="nose piercing, small nose ring"),
    _tag("accessory", "nose ring", prompt="small nose ring piercing"),
    _tag("accessory", "septum piercing", prompt="septum nose piercing"),
    _tag(
        "body",
        "bbw",
        prompt="BBW, big beautiful woman, plus-size curvy body, large breasts, wide hips, thick thighs",
    ),
    _tag(
        "body",
        "ssbbw",
        prompt="SSBBW, very large plus-size woman, huge curvy body, very thick thighs",
    ),
    _tag(
        "body", "chubby", prompt="chubby woman, soft belly, full thighs, rounded body"
    ),
    _tag(
        "body",
        "curvy",
        prompt="curvy hourglass body, wide hips, narrow waist, large butt",
    ),
    _tag(
        "body",
        "plumper",
        prompt="plumper body type, soft full body, rounded belly and thighs",
    ),
    _tag(
        "body",
        "spinner",
        prompt="spinner body type, very petite slim adult woman, small frame, light body",
    ),
    _tag("body", "petite", prompt="petite adult woman, small frame, slim body"),
    _tag("body", "slim", prompt="slim adult woman, slender body"),
    _tag("body", "skinny", prompt="skinny adult woman, very slender body"),
    _tag(
        "body",
        "muscular",
        prompt="muscular woman, visible muscle definition, strong arms and legs",
    ),
    _tag("body", "tall woman", prompt="very tall woman, long legs, statuesque body"),
    _tag(
        "body",
        "giantess",
        prompt="giantess fantasy, exaggerated huge woman, dramatic scale difference",
    ),
    _tag(
        "body",
        "giant woman",
        prompt="giant woman, extremely tall and large female body",
    ),
    _tag("body", "amazon", prompt="amazon woman, tall muscular powerful body"),
    _tag(
        "body",
        "pawg",
        prompt="PAWG body type, slim waist, huge round butt, thick thighs",
    ),
    _tag("body", "busty", prompt="busty woman, very large breasts"),
    _tag("body", "big tits", prompt="big tits, huge breasts"),
    _tag("body", "huge tits", prompt="huge exaggerated breasts"),
    _tag("body", "small tits", prompt="small tits, small breasts"),
    _tag("body", "natural tits", prompt="natural breasts, natural breast shape"),
    _tag(
        "body", "silicone tits", prompt="silicone breasts, round implanted breast shape"
    ),
    _tag("body", "big ass", prompt="big ass, huge round butt"),
    _tag("body", "huge ass", prompt="huge exaggerated butt, very wide hips"),
    _tag("body", "big belly", prompt="big soft belly"),
    _tag(
        "body",
        "hourglass",
        prompt="hourglass figure, narrow waist, wide hips, large breasts",
    ),
    _tag(
        "body",
        "pear shaped",
        prompt="pear-shaped body, wide hips and thighs, smaller upper body",
    ),
    _tag(
        "body", "apple shaped", prompt="apple-shaped body, fuller belly and upper body"
    ),
    _tag("hair", "pigtails", prompt="hair in two pigtails"),
    _tag("hair", "twintails", prompt="hair in two long twintails"),
    _tag("hair", "ponytail", prompt="hair in a ponytail"),
    _tag("hair", "high ponytail", prompt="hair in a high ponytail"),
    _tag("hair", "braids", prompt="braided hair"),
    _tag("hair", "french braids", prompt="two french braids"),
    _tag("hair", "messy bun", prompt="messy hair bun"),
    _tag("hair", "bob haircut", prompt="bob haircut"),
    _tag("hair", "pixie cut", prompt="short pixie haircut"),
    _tag("hair", "short hair", prompt="short hair"),
    _tag("hair", "wet hair", prompt="wet hair strands"),
    _tag(
        "archetype",
        "bimbo",
        prompt="bimbo look, heavy makeup, long nails, revealing outfit, exaggerated feminine styling",
    ),
    _tag(
        "archetype",
        "girl next door",
        prompt="girl next door look, natural cute styling, casual clothing",
    ),
    _tag(
        "archetype",
        "shy girl",
        prompt="shy adult girl, bashful expression, modest posture",
    ),
    _tag(
        "archetype",
        "nympho",
        prompt="nympho look, very aroused expression, eager body language",
    ),
    _tag(
        "archetype", "babysitter", prompt="adult babysitter look, casual home clothing"
    ),
    _tag("archetype", "police woman", prompt="adult police woman uniform"),
    _tag("archetype", "soldier girl", prompt="adult soldier girl, military uniform"),
    _tag("archetype", "superheroine", prompt="superheroine costume, powerful pose"),
    _tag("archetype", "cosplay", prompt="cosplay costume, detailed character outfit"),
    _tag(
        "archetype",
        "goddess",
        prompt="goddess look, elegant powerful styling, worship pose",
    ),
    _tag(
        "archetype",
        "femdom",
        prompt="femdom look, dominant woman, confident controlling pose",
    ),
    _tag(
        "archetype",
        "dominatrix",
        prompt="dominatrix look, black leather outfit, dominant pose",
    ),
    _tag("archetype", "submissive girl", prompt="submissive pose, obedient expression"),
    _tag(
        "fetish", "foot fetish", prompt="foot fetish focus, bare feet clearly visible"
    ),
    _tag("fetish", "latex", prompt="latex clothing, glossy tight latex outfit"),
    _tag("fetish", "leather", prompt="leather clothing, tight leather outfit"),
    _tag("fetish", "nylon", prompt="nylon pantyhose, sheer nylon legs"),
    _tag("fetish", "pantyhose", prompt="pantyhose on legs"),
    _tag("fetish", "fishnet stockings", prompt="fishnet stockings"),
    _tag("fetish", "thigh high socks", prompt="thigh-high socks"),
    _tag("fetish", "high heels", prompt="high heels"),
    _tag("fetish", "platform heels", prompt="platform high heels"),
    _tag("fetish", "boots", prompt="knee-high boots"),
    _tag("fetish", "corset", prompt="tight corset, narrow waist"),
    _tag("fetish", "bodystocking", prompt="sheer bodystocking"),
    _tag(
        "fetish",
        "see through clothing",
        prompt="see-through clothing, transparent fabric",
    ),
    _tag(
        "fetish",
        "wet and messy",
        prompt="wet and messy look, wet skin, messy hair and makeup",
    ),
    _tag("fetish", "oiled body", prompt="oiled glossy body, shiny skin"),
    _tag("fetish", "sweaty body", prompt="sweaty glossy skin"),
    _tag("fetish", "hairy bush", prompt="full natural pubic bush"),
    _tag("fetish", "shaved pussy", prompt="completely shaved smooth pussy"),
    _tag("fetish", "big clit", prompt="big prominent clitoris"),
    _tag("fetish", "puffy nipples", prompt="puffy nipples and areolae"),
    _tag("fetish", "long nipples", prompt="long protruding nipples"),
    _tag("fetish", "pierced nipples", prompt="nipple piercings"),
    _tag("fetish", "tattooed girl", prompt="tattooed woman, visible tattoos"),
    _tag(
        "fetish",
        "alternative girl",
        prompt="alternative look, tattoos, piercings, dyed hair",
    ),
    _tag("scene", "public nudity", prompt="public nudity scene"),
    _tag("scene", "outdoors", prompt="outdoor scene"),
    _tag("scene", "party girl", prompt="party girl look, club outfit, party makeup"),
    _tag("scene", "dancing girl", prompt="dancing pose, club outfit"),
    _tag("pose", "bend over", prompt="bent over pose, butt toward camera"),
    _tag(
        "pose", "ass worship pose", prompt="ass worship pose, butt presented to camera"
    ),
    _tag("pose", "facesitting pose", prompt="facesitting pose"),
    _tag("pose", "flexible pose", prompt="flexible body pose, legs stretched"),
    _tag("pose", "splits", prompt="doing the splits, flexible legs"),
    _tag("pose", "yoga pose", prompt="yoga pose, flexible body"),
    _tag("solo_position", "solo", prompt="solo"),
    _tag("solo_position", "solo masturbation", prompt="solo masturbation"),
    _tag(
        "solo_position",
        "lying on back masturbating",
        prompt="lying on back masturbating",
    ),
    _tag(
        "solo_position",
        "lying on stomach masturbating",
        prompt="lying on stomach masturbating",
    ),
    _tag("solo_position", "sitting masturbating", prompt="sitting masturbating"),
    _tag("solo_position", "standing masturbating", prompt="standing masturbating"),
    _tag("solo_position", "kneeling masturbating", prompt="kneeling masturbating"),
    _tag("solo_position", "squatting masturbating", prompt="squatting masturbating"),
    _tag("solo_position", "doggy style solo", prompt="doggy style solo"),
    _tag("solo_position", "bend over solo", prompt="bend over solo"),
    _tag("solo_position", "all fours solo", prompt="all fours solo"),
    _tag(
        "solo_position", "legs spread masturbating", prompt="legs spread masturbating"
    ),
    _tag(
        "solo_position", "legs closed masturbating", prompt="legs closed masturbating"
    ),
    _tag("solo_position", "one leg up masturbating", prompt="one leg up masturbating"),
    _tag("solo_position", "legs over head", prompt="legs over head"),
    _tag(
        "solo_position",
        "butterfly pose masturbating",
        prompt="butterfly pose masturbating",
    ),
    _tag("solo_position", "frog pose masturbating", prompt="frog pose masturbating"),
    _tag("solo_position", "riding pillow", prompt="riding pillow"),
    _tag("solo_position", "riding dildo", prompt="riding dildo"),
    _tag("solo_position", "sitting on dildo", prompt="sitting on dildo"),
    _tag(
        "solo_position",
        "standing against wall masturbating",
        prompt="standing against wall masturbating",
    ),
    _tag("solo_position", "shower masturbating", prompt="shower masturbating"),
    _tag("solo_position", "bath masturbating", prompt="bath masturbating"),
    _tag("solo_position", "mirror masturbating", prompt="mirror masturbating"),
    _tag("solo_position", "chair masturbating", prompt="chair masturbating"),
    _tag("solo_position", "sofa masturbating", prompt="sofa masturbating"),
    _tag("solo_position", "floor masturbating", prompt="floor masturbating"),
    _tag("solo_position", "bed masturbating", prompt="bed masturbating"),
    _tag("solo_position", "pov masturbating", prompt="pov masturbating"),
    _tag("solo_position", "voyeur masturbating", prompt="voyeur masturbating"),
    _tag("solo_position", "hidden cam solo", prompt="hidden cam solo"),
    _tag("solo_position", "public masturbating", prompt="public masturbating"),
    _tag("solo_position", "car masturbating", prompt="car masturbating"),
    _tag("solo_position", "office masturbating", prompt="office masturbating"),
    _tag("solo_position", "toilet masturbating", prompt="toilet masturbating"),
    _tag("solo_practice", "clit rubbing", prompt="clit rubbing"),
    _tag("solo_practice", "pussy rubbing", prompt="pussy rubbing"),
    _tag("solo_practice", "rubbing through panties", prompt="rubbing through panties"),
    _tag("solo_practice", "dry humping pillow", prompt="dry humping pillow"),
    _tag("solo_practice", "humping stuffed animal", prompt="humping stuffed animal"),
    _tag("solo_practice", "fingering pussy", prompt="fingering pussy"),
    _tag("solo_practice", "two fingers fingering", prompt="two fingers fingering"),
    _tag("solo_practice", "three fingers fingering", prompt="three fingers fingering"),
    _tag("solo_practice", "fisting pussy", prompt="fisting pussy"),
    _tag("solo_practice", "fisting ass", prompt="fisting ass"),
    _tag("solo_practice", "anal fingering", prompt="anal fingering"),
    _tag("solo_practice", "double fingering", prompt="double fingering"),
    _tag("solo_practice", "g-spot fingering", prompt="g-spot fingering"),
    _tag("solo_practice", "clit flicking", prompt="clit flicking"),
    _tag("solo_practice", "clit circling", prompt="clit circling"),
    _tag("solo_practice", "nipple rubbing", prompt="nipple rubbing"),
    _tag("solo_practice", "breast squeezing", prompt="breast squeezing"),
    _tag("solo_practice", "ass slapping solo", prompt="ass slapping solo"),
    _tag("solo_practice", "spanking herself", prompt="spanking herself"),
    _tag("solo_practice", "hair pulling solo", prompt="hair pulling solo"),
    _tag("solo_practice", "choking herself", prompt="choking herself"),
    _tag("solo_practice", "edging", prompt="edging"),
    _tag("solo_practice", "orgasm denial solo", prompt="orgasm denial solo"),
    _tag("solo_practice", "squirting solo", prompt="squirting solo"),
    _tag("solo_practice", "female ejaculation solo", prompt="female ejaculation solo"),
    _tag("solo_practice", "wetting panties", prompt="wetting panties"),
    _tag("solo_practice", "panty sniffing solo", prompt="panty sniffing solo"),
    _tag("solo_practice", "licking fingers", prompt="licking fingers"),
    _tag("solo_practice", "sucking fingers", prompt="sucking fingers"),
    _tag("solo_practice", "sucking dildo", prompt="sucking dildo"),
    _tag("solo_practice", "deepthroat dildo", prompt="deepthroat dildo"),
    _tag("solo_practice", "gagging on dildo", prompt="gagging on dildo"),
    _tag("solo_practice", "anal play solo", prompt="anal play solo"),
    _tag("solo_practice", "butt plug wearing", prompt="butt plug wearing"),
    _tag("solo_practice", "tail butt plug", prompt="tail butt plug"),
    _tag("solo_practice", "speculum solo", prompt="speculum solo"),
    _tag("solo_practice", "pussy pumping", prompt="pussy pumping"),
    _tag("solo_practice", "nipple pumping", prompt="nipple pumping"),
    _tag("solo_practice", "clit pumping", prompt="clit pumping"),
    _tag("solo_practice", "ice play solo", prompt="ice play solo"),
    _tag("solo_practice", "hot wax solo", prompt="hot wax solo"),
    _tag("solo_practice", "clothespins nipples", prompt="clothespins nipples"),
    _tag("solo_practice", "nipple clamps solo", prompt="nipple clamps solo"),
    _tag("toy", "dildo", prompt="dildo"),
    _tag("toy", "pink silicone dildo", prompt="pink silicone dildo"),
    _tag("toy", "black dildo", prompt="black dildo"),
    _tag("toy", "huge dildo", prompt="huge dildo"),
    _tag("toy", "glass dildo", prompt="glass dildo"),
    _tag("toy", "metal dildo", prompt="metal dildo"),
    _tag("toy", "realistic dildo", prompt="realistic dildo"),
    _tag("toy", "double dildo", prompt="double dildo"),
    _tag("toy", "suction cup dildo", prompt="suction cup dildo"),
    _tag("toy", "strap-on dildo", prompt="strap-on dildo"),
    _tag("toy", "vibrator", prompt="vibrator"),
    _tag("toy", "wand vibrator", prompt="wand vibrator"),
    _tag("toy", "bullet vibrator", prompt="bullet vibrator"),
    _tag("toy", "rabbit vibrator", prompt="rabbit vibrator"),
    _tag("toy", "clit vibrator", prompt="clit vibrator"),
    _tag("toy", "g-spot vibrator", prompt="g-spot vibrator"),
    _tag("toy", "remote vibrator", prompt="remote vibrator"),
    _tag("toy", "butt plug", prompt="butt plug"),
    _tag("toy", "anal beads", prompt="anal beads"),
    _tag("toy", "vibrating butt plug", prompt="vibrating butt plug"),
    _tag("toy", "kegel balls", prompt="kegel balls"),
    _tag("toy", "ben wa balls", prompt="ben wa balls"),
    _tag("toy", "sex machine", prompt="sex machine"),
    _tag("toy", "fucking machine", prompt="fucking machine"),
    _tag("toy", "sybian", prompt="sybian"),
    _tag("toy", "pussy pump", prompt="pussy pump"),
    _tag("toy", "nipple pump", prompt="nipple pump"),
    _tag("toy", "clit pump", prompt="clit pump"),
    _tag("toy", "speculum", prompt="speculum"),
    _tag("toy", "nipple clamps", prompt="nipple clamps"),
    _tag("toy", "clit clamp", prompt="clit clamp"),
    _tag("toy", "handcuffs solo", prompt="handcuffs solo"),
    _tag("toy", "rope bondage solo", prompt="rope bondage solo"),
    _tag("toy", "blindfold solo", prompt="blindfold solo"),
    _tag("toy", "gag solo", prompt="gag solo"),
    _tag("object", "hairbrush handle", prompt="hairbrush handle"),
    _tag("object", "electric toothbrush", prompt="electric toothbrush"),
    _tag("object", "toothbrush handle", prompt="toothbrush handle"),
    _tag("object", "deodorant bottle", prompt="deodorant bottle"),
    _tag("object", "shampoo bottle", prompt="shampoo bottle"),
    _tag("object", "plastic bottle", prompt="plastic bottle"),
    _tag("object", "wine bottle", prompt="wine bottle"),
    _tag("object", "candle", prompt="candle"),
    _tag("object", "makeup brush", prompt="makeup brush"),
    _tag("object", "remote control", prompt="remote control"),
    _tag("object", "phone vibrator", prompt="phone vibrator"),
    _tag("object", "game controller", prompt="game controller"),
    _tag("object", "back massager", prompt="back massager"),
    _tag("object", "massage gun", prompt="massage gun"),
    _tag("object", "showerhead", prompt="showerhead"),
    _tag("object", "faucet water", prompt="faucet water"),
    _tag("object", "ice cubes", prompt="ice cubes"),
    _tag("object", "popsicle", prompt="popsicle"),
    _tag("object", "lollipop", prompt="lollipop"),
    _tag("object", "wooden spoon", prompt="wooden spoon"),
    _tag("object", "spatula", prompt="spatula"),
    _tag("object", "rolling pin", prompt="rolling pin"),
    _tag("object", "baseball bat", prompt="baseball bat"),
    _tag("object", "broom handle", prompt="broom handle"),
    _tag("object", "mop handle", prompt="mop handle"),
    _tag("object", "pillow", prompt="pillow"),
    _tag("object", "stuffed animal", prompt="stuffed animal"),
    _tag("object", "towel rubbing", prompt="towel rubbing"),
    _tag("object", "blanket rubbing", prompt="blanket rubbing"),
    _tag("object", "chair leg rubbing", prompt="chair leg rubbing"),
    _tag("object", "table corner rubbing", prompt="table corner rubbing"),
    _tag("food", "cucumber", prompt="cucumber"),
    _tag("food", "banana", prompt="banana"),
    _tag("food", "carrot", prompt="carrot"),
    _tag("food", "zucchini", prompt="zucchini"),
    _tag("food", "eggplant", prompt="eggplant"),
    _tag("food", "corn cob", prompt="corn cob"),
    _tag("food", "sausage", prompt="sausage"),
    _tag("food", "hot dog", prompt="hot dog"),
    _tag("food", "pickle", prompt="pickle"),
    _tag("food", "daikon radish", prompt="daikon radish"),
    _tag("food", "parsnip", prompt="parsnip"),
    _tag("food", "sweet potato", prompt="sweet potato"),
    _tag("food", "pumpkin", prompt="pumpkin"),
    _tag("food", "melon", prompt="melon"),
    _tag("food", "watermelon", prompt="watermelon"),
    _tag("food", "peach", prompt="peach"),
    _tag("food", "strawberry", prompt="strawberry"),
    _tag("food", "whipped cream body", prompt="whipped cream body"),
    _tag("food", "chocolate body", prompt="chocolate body"),
    _tag("food", "honey body", prompt="honey body"),
    _tag("food", "milk body", prompt="milk body"),
]
TAG_CATALOG_BY_LABEL = {item["label"].lower(): item for item in TAG_CATALOG}
for _item in TAG_CATALOG:
    TAG_RULES.setdefault(
        _item["label"].lower(),
        {"chain": _item["chain"], "prompt_add": _item["prompt_add"]},
    )


def tag_catalog():
    return TAG_CATALOG


def self_config_plan(url):
    """Plan self-configuration from a link without downloading or executing."""
    from urllib.parse import urlparse

    parsed = urlparse((url or "").strip())
    host = parsed.netloc.lower()
    if parsed.scheme not in {"http", "https"} or not host:
        raise ValueError("A valid http or https URL is required.")
    if "civitai" in host:
        source = "civitai"
        target = str(STACK.parent / "models/comfyui")
        obsidian = str(Path.home()) + "\\Obsidian\\QwenArchiv\\Knowledge\\Models"
        steps = [
            "Read the manufacturer page and exact files, triggers, base model, encoder, VAE and recommended dials.",
            "Reject paid downloads and deleted model trees unless user explicitly reverses the decision.",
            "Download only the fitting quantization plus support files with query-token auth and HTML-fake checks.",
            "Write the original source page and machine-readable model note to Obsidian.",
            "Register the model or LoRA in the tag catalog, chain rules and Suite presets.",
            "Bench with seed 42 against the current reference chain before keeping it.",
        ]
    elif "huggingface.co" in host:
        source = "huggingface"
        target = str(STACK.parent / "models")
        obsidian = str(Path.home()) + "\\Obsidian\\QwenArchiv\\Knowledge\\Models"
        steps = [
            "Read the exact repository files, model card, license, config, chat template and support files.",
            "Choose the quantization that fits 8 GB VRAM and 32 GB RAM; never download larger support models.",
            "Write the source page and machine-readable model note to Obsidian.",
            "Register the model in the correct OMP or LU profile only after a fair per-model bench.",
            "Verify load, sleep-30 unload, VRAM, RAM, speed and quality in both modes where applicable.",
        ]
    elif "github.com" in host:
        source = "github"
        target = str(STACK.parent / "apps")
        obsidian = str(Path.home()) + "\\Obsidian\\QwenArchiv\\Knowledge\\Apps"
        steps = [
            "Read README, releases, issues, license, requirements and known Windows errors before installing.",
            "Check whether the function already exists in OMP, LU, Unsloth, ComfyUI or the Suite.",
            "Install into its own environment when Torch or Python versions differ.",
            "Write the app note to Obsidian and register CLI, MCP or API access in the tool registry.",
            "Add Suite actions only with safety class, confirmation policy and GPU-lock behaviour.",
        ]
    else:
        source = "web"
        target = str(STACK.parent / "archiv")
        obsidian = str(Path.home()) + "\\Obsidian\\QwenArchiv\\Knowledge\\03-proposals"
        steps = [
            "Store the source content-complete as clean Markdown with metadata, citations and summary.",
            "Classify whether it is a model, app, workflow, procedure or reference.",
            "Create the Obsidian entry in the matching category and link it from the program registry when relevant.",
            "Do not download executables or models from an unknown source without explicit confirmation.",
        ]
    return {
        "url": url,
        "source": source,
        "target_folder": target,
        "obsidian_folder": obsidian,
        "steps": steps,
        "execution": "plan only; download, install, generation and program control require explicit confirmation and an inactive GPU lock",
        "gpu_lock_active": bool(gpu_lock().get("active")),
    }


def trainer_dataset_check(folder):
    path = Path(folder or "")
    if not path.exists() or not path.is_dir():
        return {
            "folder": str(path),
            "exists": False,
            "images": 0,
            "captions": 0,
            "ready": False,
            "note": "Dataset folder does not exist.",
        }
    image_ext = {".png", ".jpg", ".jpeg", ".webp", ".bmp"}
    caption_ext = {".txt", ".json", ".yaml", ".yml"}
    images = [
        item
        for item in path.rglob("*")
        if item.is_file() and item.suffix.lower() in image_ext
    ]
    captions = [
        item
        for item in path.rglob("*")
        if item.is_file() and item.suffix.lower() in caption_ext
    ]
    return {
        "folder": str(path),
        "exists": True,
        "images": len(images),
        "captions": len(captions),
        "total_bytes": sum(item.stat().st_size for item in images),
        "ready": len(images) >= 10,
        "note": "Training remains a GPU action and requires explicit confirmation, an inactive GPU lock and a verified Unsloth or LU trainer backend.",
    }


def _find_program(node, program):
    if isinstance(node, dict):
        if node.get("id") == program:
            return node
        for value in node.values():
            found = _find_program(value, program)
            if found:
                return found
    elif isinstance(node, list):
        for value in node:
            found = _find_program(value, program)
            if found:
                return found
    return None


def program_control_plan_v2(program, action):
    if action not in {"start", "stop", "restart", "status"}:
        raise ValueError("Action must be start, stop, restart or status.")
    info = _find_program(load_registry().get("tree", {}), program)
    if not info:
        raise ValueError(f"Unknown program: {program}")
    return {
        "program": program,
        "name": info.get("name"),
        "action": action,
        "endpoint": info.get("endpoint"),
        "paths": info.get("paths", {}),
        "safety": "program_control",
        "confirmation": "explicit_confirmation",
        "gpu_lock_active": bool(gpu_lock().get("active")),
        "execution": "plan only; program control uses separate confirmed program.start and program.stop actions",
    }


program_control_plan = program_control_plan_v2


def runtime_acceptance_plan():
    return {
        "gpu_lock_active": bool(gpu_lock().get("active")),
        "precondition": "Lustify quantization finished or explicitly stopped by user; verify output size, header, correction LoRA and whether INT8 first/last blocks exist.",
        "commands": [
            f'"{sys.executable}" "{STACK.parent / "Start-AI-Suite.py"}" --check',
            f'"{sys.executable}" "{STACK.parent / "qwen4-stack/suite-static-tests.py"}" ',
            f'"{sys.executable}" "{STACK.parent / "qwen4-stack/suite-parity-tests.py"}" ',
            f'"{sys.executable}" "{STACK.parent / "qwen4-stack/suite-api-tests.py"}" ',
            f'"{sys.executable}" "{STACK.parent / "AI-Suite-WebUI.py"}" --cli programs --json',
            f'"{sys.executable}" "{STACK.parent / "AI-Suite-WebUI.py"}" --cli tags-catalog --json',
            f'"{sys.executable}" "{STACK.parent / "Start-AI-Suite.py"}" --api',
            f'"{sys.executable}" "{STACK.parent / "AI-Suite-WebUI.py"}" --cli mode-state --json',
            f'"{sys.executable}" "{STACK.parent / "AI-Suite-WebUI.py"}" --cli router-check --text omp --json',
            f'"{sys.executable}" "{STACK.parent / "AI-Suite-WebUI.py"}" --cli scheduled-tasks --json',
            r'schtasks /Query /TN "Qwen4 Daily Report" /V /FO LIST',
            f'"{sys.executable}" "{STACK.parent / "AI-Suite-WebUI.py"}" --cli mode-preflight --text lu --json',
        ],
        "checks": [
            "Programs tab screenshot, settings save, UI language de/tr/fa/ar and RTL",
            "102 tags, dynamic character selection, trainer dataset check",
            "Keyboard Alt+C/P/S/F/T, Escape, visible focus, 44px targets, aria-live status",
            "Gamepad D-pad focus, A activate, B leave field",
            "CLI JSON envelopes, MCP tools/list and real MCP calls, API health/openapi/static actions and GPU blocking",
            "Unsloth API routes/auth and 8 GB Krea2/MOSS trainer suitability without starting training first",
            "LU sleep-30, ComfyUI auto-free, router after stale-model removal, full AI Modes cycle",
            "AI Modes manual OMP/LU/Stop All switches with popup, confirmation checkbox and open-process warning",
            "AI Modes automatic recommendation and automatic policy blocked by GPU lock and blocking processes",
            "Mode state, mode history, OMP/LU health gate, rollback plan, router models and scheduled tasks",
            "Mode preflight decision blocked or confirmation_required with popup and block reasons",
            "Lustify INT4 seed-42 bench with and without correction LoRA against Q2 and core Krea bases",
        ],
        "execution": "plan only while the GPU lock is active",
    }


def audit_read(limit=50):
    limit = max(1, min(int(limit or 50), 500))
    if not AUDIT_PATH.exists():
        return {"path": str(AUDIT_PATH), "entries": [], "content_included": False}
    lines = AUDIT_PATH.read_text(encoding="utf-8", errors="ignore").splitlines()[
        -limit:
    ]
    entries = []
    for line in lines:
        try:
            item = json.loads(line)
        except Exception:
            continue
        entries.append(
            {
                key: item.get(key)
                for key in [
                    "timestamp",
                    "action",
                    "interface",
                    "status",
                    "gpu_lock_active",
                    "error_type",
                ]
            }
        )
    return {"path": str(AUDIT_PATH), "entries": entries, "content_included": False}


def maintenance_plan():
    return {
        "gpu_lock_active": bool(gpu_lock().get("active")),
        "rules": [
            "Only open or update items are processed; OK items stay cached for at least seven days.",
            "Model knowledge and archive import run incrementally during idle time, never during GPU work.",
            "Paid Civitai downloads and deleted model trees stay excluded unless user reverses the decision.",
            "Support downloads are helper files and configs only, never larger models or other quantizations.",
            "Deletion candidates are listed with path, size, retained copy and OMP/LU access before user decides.",
        ],
        "commands": [
            r"C:\AI\qwen4-stack\.venv-archive\Scripts\python.exe C:\AI\qwen4-stack\model-maintenance.py",
            r"C:\AI\qwen4-stack\.venv-archive\Scripts\python.exe C:\AI\qwen4-stack\import-documents.py --import-all",
            f'"{sys.executable}" "{STACK.parent / "qwen4-stack/suite-static-tests.py"}" ',
        ],
        "execution": "plan only while the GPU lock is active",
    }


def lustify_bench_plan():
    return {
        "gpu_lock_active": bool(gpu_lock().get("active")),
        "source": str(
            STACK.parent
            / "models/comfyui/diffusion_models/lustify-v10-krea-turbo-bf16.safetensors"
        ),
        "output": str(
            STACK.parent
            / "models/comfyui/diffusion_models/lustify-v10-krea-turbo-int4_convrot.safetensors"
        ),
        "warning": "The running command has no explicit INT8 first/last-block flags beyond --krea2; verify the finished header before claiming mixed INT8 blocks.",
        "steps": [
            "Confirm quantization finished and identify the correction LoRA file.",
            "Verify file size, Safetensors header, quantization metadata and tensor tiers.",
            "Release the GPU lock only after user confirms completion or stopping.",
            "Bench seed 42 with the same encoder, VAE, steps, CFG, sampler, scheduler and prompt as Q2 and core Krea cases.",
            "Test INT4 with and without correction LoRA; compare pose, hands, anatomy, skin, bed, wet sheets, speed and VRAM.",
            "Add to Suite presets only after the bench; list BF16, GGUF, Q2 and Q4 intermediates for user's deletion decision.",
        ],
        "execution": "plan only while the GPU lock is active",
    }


def backup_plan():
    return {
        "include": [
            str(STACK.parent / "AI-Suite-WebUI.py"),
            str(STACK.parent / "Start-AI-Suite.py"),
            str(STACK.parent / "qwen4-stack/suite-*.py"),
            str(STACK.parent / "qwen4-stack/suite-*.json"),
            str(STACK.parent / "qwen4-stack/program-registry.json"),
            str(STACK.parent / "qwen4-stack/tool-registry.yml"),
            (str(Path.home()) + "\\.omp\\agent\\RULES.md"),
            (str(Path.home()) + "\\.omp\\agent\\APPEND_SYSTEM.md"),
            (str(Path.home()) + "\\.omp\\agent\\config.yml"),
            (str(Path.home()) + "\\.omp\\agent\\models.yml"),
            (str(Path.home()) + "\\AppData\\Roaming\\locally-uncensored\\config.json"),
            (str(Path.home()) + "\\Obsidian\\QwenArchiv\\Knowledge\\Apps"),
        ],
        "exclude": [
            "Model weights and Civitai intermediates unless user explicitly selects them",
            "API keys, tokens and passwords in exported reports",
            "Prompt or query content from the audit log",
        ],
        "restore": [
            "Restore configs first, then Suite/core/MCP/API files, then OMP rules.",
            "Run suite-static-tests.py, suite-parity-tests.py and suite-accessibility-tests.py.",
            "Start the Suite with the Python launcher and verify Programs, Tags, settings and translations.",
            "Release the GPU lock only when no quantization, training or generation is running.",
        ],
        "execution": "plan only; backup and restore require explicit confirmation",
    }


SUITE_VERSION = "1.5.5"


def version_info():
    return {
        "version": SUITE_VERSION,
        "source_language": "en",
        "actions": len(load_actions().get("actions", [])),
        "tag_catalog_entries": len(TAG_CATALOG),
        "gpu_lock_active": bool(gpu_lock().get("active")),
        "runtime_verified": False,
    }


def diagnostics_read():
    import hashlib

    files = [
        STACK.parent / "AI-Suite-WebUI.py",
        STACK.parent / "Start-AI-Suite.py",
        STACK / "suite-core.py",
        STACK / "suite-mcp.py",
        STACK / "suite-api.py",
        STACK / "suite-actions.json",
        STACK / "suite-settings.json",
        STACK / "suite-capabilities.json",
        STACK / "suite-i18n.json",
        STACK / "suite-openapi.json",
        STACK / "program-registry.json",
        STACK / "tool-registry.yml",
        STACK / "gpu-lock.json",
    ]
    inventory = []
    for path in files:
        if path.exists() and path.is_file():
            data = path.read_bytes()
            inventory.append(
                {
                    "path": str(path),
                    "exists": True,
                    "size_bytes": len(data),
                    "sha256": hashlib.sha256(data).hexdigest(),
                }
            )
        else:
            inventory.append(
                {"path": str(path), "exists": False, "size_bytes": 0, "sha256": None}
            )
    return {
        "version": version_info(),
        "files": inventory,
        "secrets_included": False,
        "content_included": False,
    }


def export_settings(filename="suite-settings-export.json"):
    target = (STACK / Path(filename).name).resolve()
    if target.parent != STACK.resolve():
        raise ValueError("Settings export must stay inside the qwen4-stack folder.")
    target.write_text(
        json.dumps(load_settings(), ensure_ascii=False, indent=2), encoding="utf-8"
    )
    audit_action("settings.export", "ok", "core")
    return {"path": str(target), "settings": load_settings()}


def import_settings(filename="suite-settings-export.json", confirm=False):
    if confirm is not True:
        raise PermissionError("Settings import requires explicit confirmation.")
    source = (STACK / Path(filename).name).resolve()
    if source.parent != STACK.resolve():
        raise ValueError("Settings import must stay inside the qwen4-stack folder.")
    data = json.loads(source.read_text(encoding="utf-8"))
    changes = {key: value for key, value in data.items() if key in SETTING_RULES}
    updated = update_settings(changes, confirm=True)
    audit_action("settings.import", "ok", "core")
    return {"path": str(source), "settings": updated}


CHANGELOG = [
    {
        "version": SUITE_VERSION,
        "date": "2026-12-28",
        "changes": [
            "Use one app version for the desktop, installer, CLI, API and MCP.",
            "Keep private LoRA and daily report scripts during updates.",
        ],
    },
    {
        "version": "0.2.0-static",
        "date": "2026-12-22",
        "changes": [
            "Program tree and GPU lock",
            "English source language with de/tr/fa/ar translations",
            "102-entry tag catalog and dynamic character selection",
            "Shared core for UI, CLI, MCP and localhost API",
            "Settings export/import, diagnostics, backup, maintenance and runtime plans",
            "AI Modes OMP/LU/Stop All switches with popup, process warning, automatic recommendation, mode state/history, health gate and rollback",
        ],
    },
    {
        "version": "0.1.0",
        "date": "2026-12-21",
        "changes": [
            "Images and chains",
            "Tags and character selection",
            "Suite MCP and CLI",
            "Obsidian memory and stack views",
        ],
    },
]


def changelog_read():
    return {"version": SUITE_VERSION, "entries": CHANGELOG}


def system_summary():
    diagnostics = diagnostics_read()
    return {
        **shared_status(),
        "version": version_info(),
        "gpu_lock": gpu_lock(),
        "actions": len(load_actions().get("actions", [])),
        "tag_catalog_entries": len(TAG_CATALOG),
        "characters": len(list_characters()),
        "diagnostics_files_ok": sum(
            1 for item in diagnostics["files"] if item["exists"]
        ),
        "diagnostics_files_total": len(diagnostics["files"]),
        "mode_policy": load_settings().get("mode_switch_policy", "manual"),
        "warn_open_processes": bool(load_settings().get("warn_open_processes", True)),
        "scheduled_tasks": scheduled_tasks_check()["tasks"],
        "open_items": open_items_read()["count"],
        "runtime_verified": False,
        "next_step": "Run the runtime acceptance plan after the Lustify quantization finishes.",
    }


def open_items_read():
    capabilities = load_capabilities()
    items = []
    for entry in capabilities.get("capabilities", []):
        if entry.get("status") in {"runtime_unverified", "planned"}:
            items.append(
                {
                    "area": entry.get("area"),
                    "status": entry.get("status"),
                    "detail": entry.get("suite"),
                }
            )
    for entry in capabilities.get("acceptance_matrix", []):
        if entry.get("status") in {"runtime_unverified", "planned"}:
            items.append(
                {
                    "area": entry.get("feature"),
                    "status": entry.get("status"),
                    "detail": ", ".join(entry.get("device", [])),
                }
            )
    return {
        "gpu_lock_active": bool(gpu_lock().get("active")),
        "items": items,
        "count": len(items),
    }


def acceptance_checklist():
    plan = runtime_acceptance_plan()
    return {
        "precondition": plan["precondition"],
        "commands": plan["commands"],
        "checks": [{"name": check, "status": "pending"} for check in plan["checks"]],
        "open_items": open_items_read()["items"],
    }


AI_MODES = {
    "omp": {
        "label": "OMP · Chat and Intel helpers",
        "source_cmd": (str(Path.home()) + "\\Desktop\\AI Modes\\OMP Qwen4 only.cmd"),
        "stack_action": "Switch",
        "stack_mode": "OMP",
        "profile": "omp",
        "launch_after": None,
    },
    "lu": {
        "label": "LU · Exclusive",
        "source_cmd": (str(Path.home()) + "\\Desktop\\AI Modes\\LU all VRAM.cmd"),
        "stack_action": "Switch",
        "stack_mode": "LU",
        "profile": "lu",
        "launch_after": r"C:\Program Files\Locally Uncensored\locally-uncensored.exe",
    },
    "stop": {
        "label": "Unload models",
        "source_cmd": (str(Path.home()) + "\\Desktop\\AI Modes\\Stop All.cmd"),
        "stack_action": "Stop",
        "stack_mode": "OMP",
        "profile": None,
        "launch_after": None,
    },
}

PROCESS_GUARD_RULES = [
    ("quantization", ("convert_to_quant", "lustify")),
    ("comfyui_generation", ("comfyui", "main.py")),
    ("unsloth_training", ("unsloth",)),
    ("locally_uncensored", ("locally-uncensored",)),
    ("llama_router", ("llama-server",)),
    ("orchestrator", ("orchestrator.py",)),
    (
        "archive_or_bench",
        ("archive-search", "lora-bench", "model-knowledge", "import-documents"),
    ),
]


def classify_process(name, command_line=""):
    text = f"{name} {command_line}".lower()
    for category, needles in PROCESS_GUARD_RULES:
        if any(needle in text for needle in needles):
            return category
    return None


def open_process_check(processes=None):
    """Check relevant open processes. Passing processes keeps tests static."""
    found = []
    if processes is None:
        try:
            import psutil

            iterator = psutil.process_iter(["pid", "name", "cmdline"])
            processes = []
            for proc in iterator:
                try:
                    info = proc.info
                    processes.append(
                        {
                            "pid": info.get("pid"),
                            "name": info.get("name") or "",
                            "command_line": " ".join(info.get("cmdline") or []),
                        }
                    )
                except Exception:
                    continue
        except Exception as exc:
            return {
                "available": False,
                "error_type": type(exc).__name__,
                "open_processes": [],
                "blocking_processes": [],
                "warning": "Process check unavailable; confirm manually before switching.",
            }
    for proc in processes:
        category = classify_process(proc.get("name", ""), proc.get("command_line", ""))
        if category:
            item = {
                "pid": proc.get("pid"),
                "name": proc.get("name"),
                "category": category,
            }
            found.append(item)
    blocking = [
        item
        for item in found
        if item["category"]
        in {
            "quantization",
            "comfyui_generation",
            "unsloth_training",
            "archive_or_bench",
        }
    ]
    warning = None
    if blocking:
        warning = "Check active jobs before changing mode. Busy workers will not be interrupted."
    elif found:
        warning = "The router and orchestrator stay online."
    return {
        "available": True,
        "open_processes": found,
        "blocking_processes": blocking,
        "warning": warning,
    }


def router_model_check(mode="omp"):
    mode = str(mode).lower()
    if mode not in {"omp", "lu"}:
        raise ValueError("Router check mode must be omp or lu.")
    ini_path = LU_PROFILE_PATH if mode == "lu" else OMP_PROFILE_PATH
    try:
        parsed = parse_llama_ini(ini_path)
    except Exception:
        parsed = {}
    models = [
        {
            "id": name,
            "device": cfg.get("device"),
            "ctx_size": cfg.get("ctx-size"),
            "load_on_startup": cfg.get("load-on-startup") == "true",
            "sleep_idle_seconds": cfg.get("sleep-idle-seconds"),
            "model": Path(cfg.get("model", "")).name,
        }
        for name, cfg in parsed.items()
    ]
    return {
        "mode": mode,
        "router_endpoint": "http://127.0.0.1:8080",
        "orchestrator_endpoint": "http://127.0.0.1:8091/v1",
        "orchestrator_model": "auto",
        "routing": "One persistent router. OMP allows Intel helpers. LU releases model groups between jobs.",
        "models": models,
        "startup_models": [m["id"] for m in models if m.get("load_on_startup")],
        "cuda_models": [m["id"] for m in models if "CUDA" in str(m.get("device", ""))],
        "igpu_models": [
            m["id"] for m in models if str(m.get("device", "")).startswith("Vulkan")
        ],
        "scheduled_tasks": [
            {
                "name": "Qwen4 Daily Report",
                "schedule": "daily 08:00",
                "script": str(STACK.parent / "qwen4-stack/suite_daily_report.py"),
                "runtime_verify": 'schtasks /Query /TN "Qwen4 Daily Report" /V /FO LIST',
            },
        ],
    }


def mode_switch_plan(mode="omp", trigger="manual", processes=None):
    mode = str(mode).lower()
    if mode not in AI_MODES:
        raise ValueError("Mode must be omp, lu or stop.")
    if trigger not in {"manual", "automatic"}:
        raise ValueError("Trigger must be manual or automatic.")
    settings = load_settings()
    process_check = open_process_check(processes)
    plan = dict(AI_MODES[mode])
    plan.update(
        {
            "mode": mode,
            "trigger": trigger,
            "policy": settings.get("mode_switch_policy", "manual"),
            "warn_open_processes": bool(settings.get("warn_open_processes", True)),
            "gpu_lock_active": bool(gpu_lock().get("active")),
            "process_check": process_check,
            "router_check": router_model_check(plan["profile"])
            if plan["profile"]
            else None,
            "command": f"powershell -NoProfile -ExecutionPolicy Bypass -File C:\\AI\\qwen4-stack\\Qwen4Stack.ps1 -Action {plan['stack_action']} -Mode {plan['stack_mode']}",
            "popup_warning": process_check.get("warning"),
            "requires_confirmation": True,
            "health_gate": mode_health_gate(mode),
            "scheduled_tasks": scheduled_tasks_check(),
            "notification": notification_plan(
                "mode_switch_warning"
                if process_check.get("warning")
                else "mode_switch_done",
                process_check.get("warning")
                or f"Switch to {plan['label']} requires confirmation.",
            ),
            "rollback_plan": mode_rollback_plan("lu" if mode == "omp" else "omp", mode),
            "execution": "Shared mode controller checks busy requests and the ComfyUI queue. Router remains online.",
        }
    )
    return plan


def mode_switch(mode="omp", trigger="manual", confirm=False, processes=None):
    preflight = mode_preflight(mode, trigger=trigger, processes=processes)
    plan = preflight["plan"]
    if preflight["decision"] == "blocked":
        raise PermissionError("; ".join(preflight["block_reasons"]))
    if confirm is not True:
        raise PermissionError(
            plan["popup_warning"] or "Mode switch requires explicit confirmation."
        )
    import subprocess

    command = [
        "powershell",
        "-NoProfile",
        "-ExecutionPolicy",
        "Bypass",
        "-File",
        str(STACK.parent / "qwen4-stack/Qwen4Stack.ps1"),
        "-Action",
        plan["stack_action"],
        "-Mode",
        plan["stack_mode"],
    ]
    result = subprocess.run(command, capture_output=True, text=True, timeout=900)
    launched = None
    if result.returncode == 0 and plan["launch_after"]:
        subprocess.Popen([plan["launch_after"]])
        launched = plan["launch_after"]
    audit_action(
        f"mode.switch.{mode}", "ok" if result.returncode == 0 else "error", "core"
    )
    return {
        "mode": mode,
        "trigger": trigger,
        "returncode": result.returncode,
        "stdout_tail": result.stdout[-4000:],
        "stderr_tail": result.stderr[-4000:],
        "launched": launched,
        "preflight": preflight,
        "health_gate": plan["health_gate"],
        "notification": notification_plan(
            "mode_switch_done" if result.returncode == 0 else "mode_switch_blocked",
            f"Mode switch to {mode} finished with return code {result.returncode}.",
        ),
        "plan": plan,
    }


def scheduled_tasks_check():
    return {
        "tasks": [
            {
                "name": "Qwen4 Daily Report",
                "schedule": "daily 08:00",
                "script": str(STACK.parent / "qwen4-stack/suite_daily_report.py"),
                "verify_command": 'schtasks /Query /TN "Qwen4 Daily Report" /V /FO LIST',
                "mode_requirement": "router and orchestrator should be available; report must not switch modes while GPU lock is active",
            }
        ],
        "runtime_verified": False,
    }


def notification_plan(event="mode_switch_warning", detail=""):
    messages = {
        "mode_switch_warning": "AI mode switch warning",
        "mode_switch_blocked": "AI mode switch blocked",
        "mode_switch_done": "AI mode switch finished",
        "scheduled_task_due": "Scheduled AI task is due",
    }
    return {
        "event": event,
        "title": messages.get(event, "AI Suite notification"),
        "body": detail or "Check open AI processes before switching modes.",
        "channels": ["Suite popup", "Suite status output", "audit log without content"],
        "external_send": False,
    }


def auto_mode_recommendation(task="", app="", processes=None):
    text = f"{task} {app}".lower()
    if "lu" in text.split() or any(
        word in text
        for word in [
            "locally uncensored",
            "unsloth",
            "training",
            "trainer",
            "character",
            "image",
            "comfy",
            "video",
            "audio",
        ]
    ):
        mode, reason = (
            "lu",
            "Use the exclusive policy and release weights between stages.",
        )
    elif any(
        word in text for word in ["stop", "shutdown", "pause", "free vram", "gaming"]
    ):
        mode, reason = "stop", "Release weights and leave the router online."
    else:
        mode, reason = (
            "omp",
            "OMP mode keeps Qwen4 ready on CUDA and small chat/router on iGPU.",
        )
    plan = mode_switch_plan(mode, trigger="automatic", processes=processes)
    return {
        "recommended_mode": mode,
        "reason": reason,
        "policy": plan["policy"],
        "automatic_allowed": plan["policy"] == "automatic"
        and not plan["gpu_lock_active"]
        and not any(
            p["category"] != "comfyui_generation"
            for p in plan["process_check"]["blocking_processes"]
        ),
        "popup": notification_plan(
            "mode_switch_warning" if plan["popup_warning"] else "mode_switch_done",
            plan["popup_warning"] or reason,
        ),
        "plan": plan,
        "health_gate": plan["health_gate"],
        "rollback_plan": plan["rollback_plan"],
        "preflight": mode_preflight(mode, trigger="automatic", processes=processes),
        "scheduled_tasks": scheduled_tasks_check(),
    }


def mode_history_read(limit=20):
    audit = audit_read(limit=200)
    entries = [
        entry
        for entry in audit.get("entries", [])
        if str(entry.get("action", "")).startswith("mode.switch")
    ]
    return {"entries": entries[-limit:], "count": len(entries)}


def mode_state_read(processes=None):
    settings = load_settings()
    process_check = open_process_check(processes)
    categories = {item["category"] for item in process_check["open_processes"]}
    runtime = STACK / "suite-runtime-mode.json"
    if processes is None and runtime.exists():
        inferred = json.loads(runtime.read_text("utf8"))["mode"]
    elif "locally_uncensored" in categories:
        inferred = "lu"
    elif "llama_router" in categories or "orchestrator" in categories:
        inferred = "omp_or_lu_router_running"
    else:
        inferred = "unknown_or_stopped"
    return {
        "inferred_mode": inferred,
        "policy": settings.get("mode_switch_policy", "manual"),
        "warn_open_processes": bool(settings.get("warn_open_processes", True)),
        "gpu_lock": gpu_lock(),
        "process_check": process_check,
        "history": mode_history_read(),
        "scheduled_tasks": scheduled_tasks_check(),
    }


def mode_health_gate(mode="omp"):
    mode = str(mode).lower()
    checks = [
        "GPU lock inactive",
        "No blocking quantization, generation, training, archive or bench process",
        "Router endpoint http://127.0.0.1:8080/models reachable after switch",
        "Orchestrator endpoint http://127.0.0.1:8091/v1/models reachable after switch",
        "Scheduled task Qwen4 Daily Report still registered for daily 08:00",
    ]
    if mode == "omp":
        checks += ["Qwen4 ready if memory permits", "Intel helpers available on demand"]
    elif mode == "lu":
        checks += ["LU releases previous weights", "One model group at a time"]
    elif mode == "stop":
        checks += ["Router and orchestrator online", "Router models unloaded"]
    else:
        raise ValueError("Mode must be omp, lu or stop.")
    return {
        "mode": mode,
        "checks": [{"name": check, "status": "pending"} for check in checks],
    }


def mode_rollback_plan(previous_mode="omp", failed_mode="lu"):
    previous_mode = str(previous_mode).lower()
    failed_mode = str(failed_mode).lower()
    return {
        "previous_mode": previous_mode,
        "failed_mode": failed_mode,
        "steps": [
            "Show popup with failed health-gate check and open processes.",
            "Do not retry automatically while GPU lock or blocking processes are active.",
            f"After confirmation, switch back with mode_switch('{previous_mode}', trigger='manual', confirm=True).",
            "Run router check and scheduled-task check after rollback.",
            "Write audit entry without prompt or query content.",
        ],
        "health_gate": mode_health_gate(previous_mode),
        "notification": notification_plan(
            "mode_switch_blocked",
            f"Rollback from {failed_mode} to {previous_mode} requires confirmation.",
        ),
    }


def mode_preflight(mode="omp", trigger="manual", processes=None):
    plan = mode_switch_plan(mode, trigger=trigger, processes=processes)
    block_reasons = []
    if plan["gpu_lock_active"]:
        block_reasons.append("GPU lock active")
    if trigger == "automatic" and plan["policy"] != "automatic":
        block_reasons.append("Automatic mode switching is disabled")
    if trigger == "automatic" and any(
        p["category"] != "comfyui_generation"
        for p in plan["process_check"]["blocking_processes"]
    ):
        block_reasons.append("Blocking AI processes are open")
    decision = "blocked" if block_reasons else "confirmation_required"
    return {
        "mode": mode,
        "trigger": trigger,
        "decision": decision,
        "allowed_after_confirmation": not block_reasons,
        "block_reasons": block_reasons,
        "popup": notification_plan(
            "mode_switch_blocked" if block_reasons else "mode_switch_warning",
            "; ".join(block_reasons)
            or plan["popup_warning"]
            or f"Confirm switch to {plan['label']}.",
        ),
        "state": mode_state_read(processes),
        "plan": plan,
    }


BASE_PROFILES = [
    {
        "id": "jib-moss",
        "family": "MOSS",
        "role": "pose, bed, wet sheets, scene",
        "order": 1,
        "config": {
            "steps": 8,
            "cfg": 1,
            "sampler": "euler",
            "scheduler": "beta",
            "encoder": "qwen3.5_9b",
            "vae": "flux2-vae.safetensors",
            "resolution": "1024x1536",
            "denoise": 1.0,
        },
    },
    {
        "id": "moody-krea2",
        "family": "Krea2",
        "role": "anatomy, skin, innie/open detail",
        "order": 2,
        "config": {
            "steps": 8,
            "cfg": 1,
            "sampler": "euler",
            "scheduler": "beta",
            "resolution": "1024x1536",
            "denoise": 0.35,
        },
    },
    {
        "id": "redmix-krea2-nvfp4",
        "family": "Krea2",
        "role": "alternative Krea skin/anatomy, slower NVFP4",
        "order": 3,
        "config": {
            "steps": 8,
            "cfg": 1,
            "sampler": "euler",
            "scheduler": "beta",
            "resolution": "1024x1536",
            "denoise": 0.35,
        },
    },
    {
        "id": "qwen-image-2.1-nvfp4",
        "family": "QwenImage",
        "role": "editing/reference alternative",
        "order": 4,
        "config": {"steps": 8, "cfg": 1, "resolution": "1024x1536", "denoise": 0.35},
    },
    {
        "id": "mop-insta-xl",
        "family": "SDXL",
        "role": "fast fallback",
        "order": 5,
        "config": {"steps": 8, "cfg": 1, "resolution": "1024x1536", "denoise": 1.0},
    },
]


def _module(
    module_id,
    file_name,
    family,
    tags,
    strength=0.8,
    stage=1,
    required=False,
    evidence=0.7,
    conflicts=None,
):
    return {
        "id": module_id,
        "file": file_name,
        "family": family,
        "tags": tags,
        "strength": strength,
        "stage": stage,
        "required": required,
        "evidence": evidence,
        "conflicts": conflicts or [],
        "source": "bench_preset",
    }


MODULE_CATALOG = [
    _module(
        "moss-ebony-pussy",
        "moss_ebony_pussy_32epoc-k3nk.safetensors",
        "MOSS",
        [
            "gape vag",
            "vag spread",
            "open pussy",
            "spread pussy",
            "loose",
            "wet",
            "hands spreading",
            "thick thighs",
            "large mons pubis",
        ],
        1.0,
        1,
        True,
        0.96,
    ),
    _module(
        "moss-bruises",
        "bruises-000008.safetensors",
        "MOSS",
        [
            "bruises",
            "real skin",
            "bdsm",
            "scratches",
            "skin redness",
            "whipped",
            "spanking marks",
        ],
        0.55,
        1,
        False,
        0.72,
    ),
    _module(
        "moss-groping",
        "betterGropping_v1.safetensors",
        "MOSS",
        [
            "hands spreading",
            "masturbation",
            "fingering",
            "vag spread",
            "open pussy",
            "spread pussy",
        ],
        0.8,
        1,
        True,
        0.94,
    ),
    _module(
        "moss-realism-enhancer",
        "Moss-RealismEnhancer-V1.safetensors",
        "MOSS",
        ["real skin", "realism enhancer", "natural skin texture"],
        0.65,
        1,
        False,
        0.84,
    ),
    _module(
        "moss-pussy-v3",
        "moss_pussy_lora_v3.0.safetensors",
        "MOSS",
        [
            "gape vag",
            "vag spread",
            "open pussy",
            "spread pussy",
            "open anus",
            "gape both",
            "detailed vulva",
            "large mons pubis",
        ],
        1.0,
        1,
        False,
        0.90,
    ),
    _module(
        "moss-casual-snapshot",
        "casual-snapshot-realism-moss.safetensors",
        "MOSS",
        ["amateur", "flash", "phone photo", "amateur expression"],
        0.7,
        1,
        False,
        0.88,
    ),
    _module(
        "krea-noor",
        "smNoor_v1.safetensors",
        "Krea2",
        ["adult woman", "milf", "natural expression"],
        0.75,
        2,
        False,
        0.82,
    ),
    _module(
        "krea-refusal-reduction",
        "refusal_reduction_v2_krea2_64_bf16.safetensors",
        "Krea2",
        ["completely nude", "gape vag", "vag spread"],
        0.7,
        2,
        True,
        0.9,
    ),
    _module(
        "krea-innie",
        "krea2_innie_r16_step704.safetensors",
        "Krea2",
        ["innie"],
        0.65,
        2,
        True,
        0.88,
    ),
    _module(
        "krea-wet-pussy",
        "krea2WetPussy_v1.safetensors",
        "Krea2",
        ["wet", "squirt", "gape vag"],
        0.8,
        2,
        False,
        0.87,
    ),
    _module(
        "krea-damp-patch",
        "krea2DampPatchIn_v1.safetensors",
        "Krea2",
        ["damp patch", "wet sheets", "wet"],
        0.7,
        2,
        False,
        0.84,
    ),
    _module(
        "krea-vag-spread",
        "vag_spread_v2.safetensors",
        "Krea2",
        ["vag spread", "gape vag", "hands spreading", "open pussy", "spread pussy"],
        0.8,
        2,
        False,
        0.92,
    ),
    _module(
        "moss-thick",
        "thick-body-moss-image-base-epoch-08.safetensors",
        "MOSS",
        ["thick", "thick thighs", "large mons pubis", "phat pussy", "meaty labia"],
        0.8,
        1,
        False,
        0.88,
    ),
    _module(
        "moss-amateur-slider",
        "Moss-AmateurSlider-v1.safetensors",
        "MOSS",
        ["amateur", "candid", "snapshot", "amateur expression"],
        0.5,
        1,
        False,
        0.84,
    ),
    _module(
        "moss-purelens",
        "purelens_moss_v2.safetensors",
        "MOSS",
        ["phone photo", "smartphone photo", "flash", "real skin"],
        0.5,
        1,
        False,
        0.82,
    ),
    _module(
        "krea-anatomy",
        "krea2_anatomy_bot_5000_alpha_v1.safetensors",
        "Krea2",
        [
            "detailed vulva",
            "large mons pubis",
            "phat pussy",
            "meaty labia",
            "big labia",
            "innie",
        ],
        0.6,
        1,
        False,
        0.86,
    ),
    _module(
        "krea-detailed-vulva",
        "K2-detailed_vulva-Beta2-FB2_000001000.safetensors",
        "Krea2",
        [
            "detailed vulva",
            "meaty labia",
            "big labia",
            "large mons pubis",
            "open pussy",
        ],
        0.6,
        1,
        False,
        0.88,
    ),
    _module(
        "krea-phat",
        "krea2PhatPussyWith_v1.safetensors",
        "Krea2",
        ["phat pussy", "large mons pubis", "meaty labia", "big labia", "thick thighs"],
        0.8,
        1,
        False,
        0.82,
    ),
    _module(
        "krea-thick",
        "thick-krea-2-base-epoch-10.safetensors",
        "Krea2",
        ["thick", "thick thighs", "large mons pubis", "phat pussy"],
        0.8,
        1,
        False,
        0.84,
    ),
    _module(
        "krea-snapshot",
        "RealisticSnapshotKrea2.safetensors",
        "Krea2",
        ["amateur", "snapshot", "phone photo", "flash", "candid"],
        0.4,
        1,
        False,
        0.86,
    ),
    _module(
        "krea-seedra-skin",
        "seedra_skin_krea2.safetensors",
        "Krea2",
        ["real skin", "skin detail", "freckles", "visible pores"],
        0.5,
        1,
        False,
        0.84,
    ),
    _module(
        "krea-better-poses",
        "krea2_better_pussy_poses_v4.2.1.safetensors",
        "Krea2",
        ["hands spreading", "legs spread wide", "vag spread", "open pussy"],
        0.8,
        1,
        False,
        0.80,
    ),
    _module(
        "sdxl-loose",
        "loose_pussy.safetensors",
        "SDXL",
        ["loose", "gape vag", "open pussy", "spread pussy"],
        1.0,
        1,
        False,
        0.90,
    ),
    _module(
        "krea-japanese-teen18",
        "japaneseTeen18Krea_v1.safetensors",
        "Krea2",
        ["teen", "asian"],
        0.8,
        1,
        False,
        0.78,
    ),
    _module(
        "krea-small-breast",
        "Small_Pinty_Breast-GMR-000005.safetensors",
        "Krea2",
        ["small breasts", "breast size", "petite frame"],
        0.7,
        1,
        False,
        0.74,
    ),
    _module(
        "krea-turkey",
        "TurkeyK2T.safetensors",
        "Krea2",
        ["country:turkey", "middle eastern"],
        0.9,
        1,
        False,
        0.82,
    ),
    _module(
        "krea-veya-turkish",
        "veyaYasminSunlitTurkish_ver2Sfw.safetensors",
        "Krea2",
        ["country:turkey", "middle eastern"],
        0.8,
        1,
        False,
        0.80,
    ),
    _module(
        "krea-iran",
        "IranK2T.safetensors",
        "Krea2",
        ["country:iran", "middle eastern"],
        0.9,
        1,
        False,
        0.80,
    ),
    _module(
        "krea-japan",
        "JapanK2T.safetensors",
        "Krea2",
        ["country:japan", "asian"],
        0.9,
        1,
        False,
        0.82,
    ),
    _module(
        "sdxl-stubble",
        "Stubble Pussy v2.safetensors",
        "SDXL",
        ["stubble", "large mons pubis", "body hair"],
        0.8,
        1,
        False,
        0.85,
    ),
]
TAG_CONFLICTS = [
    (
        {"completely nude"},
        {
            "lingerie",
            "stockings",
            "oversized shirt",
            "towel",
            "wet shirt",
            "underwear pulled aside",
        },
        "Completely nude conflicts with clothing tags.",
    ),
    (
        {"flash", "harsh flash"},
        {"natural light", "soft light", "golden hour", "window light"},
        "Direct flash and soft natural light produce conflicting lighting.",
    ),
    ({"closeup"}, {"full body"}, "Closeup and full body require different framing."),
    ({"motion blur"}, {"sharp focus"}, "Motion blur conflicts with sharp focus."),
    (
        {"lying on back"},
        {"lying on side", "kneeling", "standing", "sitting on bed"},
        "Only one main body pose can dominate.",
    ),
]


def _tag_modules(tag):
    return [
        module
        for module in MODULE_CATALOG
        if tag.lower() in [item.lower() for item in module["tags"]]
    ]


COUNTRY_OPTIONS = [
    "",
    "Turkey",
    "Iran",
    "Japan",
    "Arab",
    "Kazakhstan",
    "Mongolia",
    "Uzbekistan",
    "Afghanistan",
    "Bahrain",
    "Kuwait",
    "Iraq",
    "New Zealand",
    "Tuvalu",
    "Germany",
    "France",
    "Italy",
    "Spain",
    "Greece",
    "Russia",
    "Ukraine",
    "Poland",
    "China",
    "Korea",
    "Thailand",
    "Vietnam",
    "Philippines",
    "India",
    "Pakistan",
    "Brazil",
    "Mexico",
    "Nigeria",
    "Ethiopia",
    "Morocco",
    "Egypt",
    "USA",
    "UK",
]
COUNTRY_SIMILAR = {
    "turkey": ["Arab", "Kazakhstan", "Mongolia", "Iran", "Greece"],
    "iran": ["Arab", "Turkey", "Afghanistan", "Pakistan"],
    "kazakhstan": ["Mongolia", "Turkey", "Russia", "China"],
    "mongolia": ["Kazakhstan", "China", "Korea", "Turkey"],
    "arab": ["Turkey", "Iran", "Morocco", "Egypt"],
    "japan": ["Korea", "China", "Thailand", "Vietnam"],
    "korea": ["Japan", "China"],
    "thailand": ["Vietnam", "Philippines", "Japan"],
    "brazil": ["Mexico", "Spain", "Portugal"],
    "mexico": ["Brazil", "Spain"],
    "nigeria": ["Ethiopia", "Morocco", "Egypt"],
    "germany": ["Poland", "France", "UK", "Russia"],
    "greece": ["Italy", "Turkey", "Spain"],
}
AGE_PROMPTS = {
    "teen": "18-year-old adult girl, young, innocent, petite, youthful adult, fresh natural look, dental braces on teeth",
    "college teen": "18 to 22-year-old adult college girl, young adult, youthful, petite, colored two-tone hair, nose piercing",
    "milf": "35-year-old woman, middle-aged, well-rounded, mature, confident",
    "granny": "50-year-old woman, mature, well-rounded, experienced",
}
SLIDER_DEFS = {
    "breast_size": {
        "min": -1.0,
        "max": 1.0,
        "negative": "small breasts, petite chest",
        "positive": "large breasts, full chest",
    },
    "butt_size": {
        "min": -1.0,
        "max": 1.0,
        "negative": "small butt, slim hips",
        "positive": "large butt, wide hips",
    },
    "height": {
        "min": -1.0,
        "max": 1.0,
        "negative": "short, petite height",
        "positive": "tall, long legs",
    },
    "weight": {
        "min": -1.0,
        "max": 1.0,
        "negative": "slim, petite frame",
        "positive": "thick, well-rounded",
    },
    "age": {
        "min": -1.0,
        "max": 1.0,
        "negative": "18-year-old adult, youthful",
        "positive": "mature adult, middle-aged",
    },
    "amateur": {
        "min": 0.0,
        "max": 1.0,
        "negative": "clean studio look",
        "positive": "amateur candid smartphone photo",
    },
    "realism": {
        "min": 0.0,
        "max": 1.0,
        "negative": "stylized",
        "positive": "photorealistic natural skin",
    },
}


CHARACTER_CATALOG = [
    {
        "name": "Veya Yasmin",
        "file": "veyaYasminSunlitTurkish_ver2Sfw.safetensors",
        "family": "Krea2",
        "country": "Turkey",
        "ethnicity": "Turkish",
        "broad": ["middle eastern", "brunette"],
        "trigger": "veya yasmin",
        "strength": 0.9,
        "age_min": 20,
        "age_max": 24,
        "age_label": "20–24",
        "age_source": "Civitai model card: early 20s",
        "description": "Sunlit Turkish lifestyle character, warm olive skin, long curly black hair, dark expressive eyes, soft full-figured silhouette.",
        "preview": str(STACK.parent / "qwen4-stack/image-bench-out/b-veya.png"),
        "source": "Civitai description",
    },
    {
        "name": "Turkey WATW",
        "file": "TurkeyK2T.safetensors",
        "family": "Krea2",
        "country": "Turkey",
        "ethnicity": "Turkish",
        "broad": ["middle eastern", "brunette"],
        "trigger": "",
        "strength": 0.9,
        "description": "Women around the World Turkey character LoRA.",
        "preview": str(STACK.parent / "qwen4-stack/image-bench-out/k-turkey.png"),
        "source": "Civitai/bench",
    },
    {
        "name": "SM Azra",
        "file": "SM_Azra.safetensors",
        "family": "Krea2",
        "country": "Turkey",
        "ethnicity": "Turkish",
        "broad": ["middle eastern", "brunette"],
        "trigger": "SM_Azra",
        "strength": 0.9,
        "age_min": 20,
        "age_max": 29,
        "age_label": "20–29",
        "age_source": "Civitai model card: in her 20s",
        "description": "Young Turkish woman, long straight black hair, warm medium olive skin, brown eyes, slim build. Candidate, installation not verified.",
        "preview": "",
        "source": "Civitai candidate",
    },
    {
        "name": "Iran WATW",
        "file": "IranK2T.safetensors",
        "family": "Krea2",
        "country": "Iran",
        "ethnicity": "Persian",
        "broad": ["middle eastern", "brunette"],
        "trigger": "",
        "strength": 0.9,
        "description": "Women around the World Iran character LoRA.",
        "preview": str(STACK.parent / "qwen4-stack/image-bench-out/k-iran.png"),
        "source": "Civitai/bench",
    },
    {
        "name": "Japan WATW",
        "file": "JapanK2T.safetensors",
        "family": "Krea2",
        "country": "Japan",
        "ethnicity": "Japanese",
        "broad": ["asian"],
        "trigger": "",
        "strength": 0.9,
        "description": "Women around the World Japan character LoRA.",
        "preview": str(STACK.parent / "qwen4-stack/image-bench-out/k-japan.png"),
        "source": "Civitai/bench",
    },
    {
        "name": "Noor",
        "file": "smNoor_v1.safetensors",
        "family": "Krea2",
        "country": "",
        "ethnicity": "Middle Eastern",
        "broad": ["middle eastern", "milf", "brunette"],
        "trigger": "",
        "strength": 1.0,
        "age_min": 30,
        "age_max": 40,
        "age_label": "30–40",
        "age_source": "estimate from MILF/adult character presentation",
        "description": "Adult Middle Eastern woman, natural amateur expression, strongest Krea person module in bench.",
        "preview": str(STACK.parent / "qwen4-stack/image-bench-out/b-noor.png"),
        "source": "bench",
    },
    {
        "name": "Ebony",
        "file": "moss_ebony_pussy_32epoc-k3nk.safetensors",
        "family": "MOSS",
        "country": "",
        "ethnicity": "Black / Ebony",
        "broad": ["black", "ebony", "african"],
        "trigger": "",
        "strength": 1.0,
        "description": "Ebony anatomy/opening module, strongest MOSS opening demonstration with the bench prompt.",
        "preview": str(STACK.parent / "qwen4-stack/image-bench-out/m-ebony.png"),
        "source": "bench",
    },
    {
        "name": "Rlyasha",
        "file": "RLY-thot_shot-KREA2-asha-v1-trigger-rlyasha.safetensors",
        "family": "Krea2",
        "country": "",
        "ethnicity": "Mixed",
        "broad": ["mixed", "brunette"],
        "trigger": "rlyasha",
        "strength": 1.0,
        "description": "Character LoRA with trigger rlyasha; ethnicity classification from preview/description, verify in Obsidian.",
        "preview": str(STACK.parent / "qwen4-stack/image-bench-out/k-rlyasha.png"),
        "source": "bench/image analysis candidate",
    },
    {
        "name": "Denali",
        "file": "denali_krea2_sickollie.safetensors",
        "family": "Krea2",
        "country": "",
        "ethnicity": "White / European",
        "broad": ["white", "european"],
        "trigger": "",
        "strength": 1.0,
        "description": "Character LoRA; broad ethnicity classification from preview/description, verify in Obsidian.",
        "preview": str(STACK.parent / "qwen4-stack/image-bench-out/k-denali.png"),
        "source": "bench/image analysis candidate",
    },
]
ETHNICITY_KEYWORDS = {
    "black": ["black", "ebony", "african", "dark skin"],
    "white": ["white", "european", "caucasian", "pale skin"],
    "middle eastern": [
        "middle eastern",
        "turkish",
        "persian",
        "iranian",
        "arab",
        "olive skin",
    ],
    "asian": ["asian", "japanese", "korean", "chinese"],
    "southeast asian": ["thai", "vietnamese", "filipina", "southeast asian"],
    "latina": ["latina", "brazilian", "mexican", "hispanic"],
    "mixed": ["mixed", "multiracial", "mixed ethnicity"],
    "redhead": ["redhead", "red hair"],
    "brunette": ["brunette", "dark hair", "black hair"],
    "blonde": ["blonde", "blond hair"],
}
COUNTRY_KEYWORDS = {country.lower(): country for country in COUNTRY_OPTIONS if country}
COUNTRY_KEYWORDS.update(
    {
        "turkish": "Turkey",
        "persian": "Iran",
        "iranian": "Iran",
        "japanese": "Japan",
        "arab": "Arab",
        "kazakh": "Kazakhstan",
        "mongolian": "Mongolia",
    }
)


def estimate_age(text="", broad=None):
    import re

    low = str(text or "").lower()
    broad = [str(item).lower() for item in (broad or [])]
    patterns = [
        (r"early\s*20s|early twenties", (20, 24, "model card")),
        (r"late\s*20s|late twenties", (25, 29, "model card")),
        (r"in her\s*20s|20s", (20, 29, "model card")),
        (r"early\s*30s|early thirties", (30, 34, "model card")),
        (r"late\s*30s|late thirties", (35, 39, "model card")),
        (r"in her\s*30s|30s", (30, 39, "model card")),
        (r"in her\s*40s|40s", (40, 49, "model card")),
        (r"in her\s*50s|50s", (50, 59, "model card")),
        (r"(\d{2})\s*[- ]?year[- ]old|age[: ]+(\d{2})", None),
        (r"teen|18[- ]year", (18, 19, "adult teen tag/model card")),
        (
            r"milf|middle[- ]aged",
            (30, 45, "estimate from MILF/middle-aged description"),
        ),
        (
            r"granny|mature woman|older woman",
            (50, 70, "estimate from mature/granny description"),
        ),
        (r"young woman|young adult", (18, 29, "estimate from young adult description")),
        (
            r"adult woman|woman",
            (18, 45, "broad adult estimate, verify by model card or image analysis"),
        ),
    ]
    for pattern, value in patterns:
        match = re.search(pattern, low)
        if match:
            if value is None:
                age = int(next(group for group in match.groups() if group))
                age = max(18, min(99, age))
                return {
                    "age_min": age,
                    "age_max": age,
                    "age_label": str(age),
                    "age_source": "model card explicit age",
                    "age_confidence": 0.95,
                }
            low_age, high_age, source = value
            return {
                "age_min": max(18, low_age),
                "age_max": min(99, high_age),
                "age_label": f"{max(18, low_age)}–{min(99, high_age)}",
                "age_source": source,
                "age_confidence": 0.85 if "model card" in source else 0.55,
            }
    if "milf" in broad:
        return {
            "age_min": 30,
            "age_max": 45,
            "age_label": "30–45",
            "age_source": "estimate from MILF category",
            "age_confidence": 0.55,
        }
    return {
        "age_min": 18,
        "age_max": 99,
        "age_label": "18–99",
        "age_source": "unknown adult range, verify by model card or image analysis",
        "age_confidence": 0.2,
    }


def classify_character_text(text=""):
    low = str(text or "").lower()
    countries = sorted({value for key, value in COUNTRY_KEYWORDS.items() if key in low})
    broad = sorted(
        {
            label
            for label, words in ETHNICITY_KEYWORDS.items()
            if any(word in low for word in words)
        }
    )
    return {
        "countries": countries,
        "broad_ethnicity": broad,
        "source": "Civitai/Obsidian description text",
    }


def character_cards(country=""):
    cards = []
    for item in CHARACTER_CATALOG:
        if country and item["country"].lower() != str(country).lower():
            continue
        card = dict(item)
        age = {
            key: item[key]
            for key in ["age_min", "age_max", "age_label", "age_source"]
            if key in item
        } or estimate_age(item["description"] + " " + item["ethnicity"], item["broad"])
        card.update(age)
        card.setdefault(
            "age_confidence",
            0.85
            if "model card" in card.get("age_source", "")
            or "Civitai" in card.get("age_source", "")
            else 0.55,
        )
        card["label"] = (
            f"{item['name']} — age {card['age_label']} · {item['country'] or item['ethnicity']} · {', '.join(item['broad'])} — {item['description']}"
        )
        card["preview_exists"] = bool(
            item["preview"] and Path(item["preview"]).exists()
        )
        card["classification"] = classify_character_text(
            item["description"] + " " + item["ethnicity"] + " " + item["country"]
        )
        cards.append(card)
    for source in list_characters():
        for item in source.get("items", []):
            cards.append(
                {
                    "name": item["name"],
                    "file": item["file"],
                    "family": "trained",
                    "country": "",
                    "ethnicity": "unknown",
                    "broad": [],
                    "trigger": "",
                    "strength": 0.9,
                    "description": f"Trained character from {source['source']}; classify from Civitai/Obsidian description or preview image analysis.",
                    "preview": "",
                    "preview_exists": False,
                    "age_min": 18,
                    "age_max": 99,
                    "age_label": "18–99",
                    "age_source": "unknown adult range, verify by model card or image analysis",
                    "age_confidence": 0.2,
                    "label": item["name"] + " — age 18–99 · trained character",
                    "source": source["source"],
                    "classification": {
                        "countries": [],
                        "broad_ethnicity": [],
                        "source": "needs description/image analysis",
                    },
                }
            )
    return {
        "cards": cards,
        "rule": "Character selection is graphical with preview image, name, country, broad ethnicity, trigger, strength and description. One country/ethnicity can have several characters or LoRAs. Classification comes from Civitai/Obsidian description first, then AI preview-image analysis.",
    }


def character_image_analysis_plan(image_path=""):
    return {
        "image": image_path,
        "status": "plan_only_until_gpu_lock_released",
        "model": "qwen35-2b-vision-heretic or qwen4-vision for hard cases",
        "fields": [
            "age_min_18_99",
            "age_max_18_99",
            "country",
            "broad_ethnicity",
            "hair",
            "skin_tone_description",
            "age_group_adult",
            "body_type",
            "description",
        ],
        "rule": "Use preview/screenshot image analysis only to classify broad presentation such as Black/Ebony, Mixed, White, Middle Eastern, Asian or Latina; Civitai/Obsidian description overrides image guess.",
    }


def obsidian_character_discovery(root=None, limit=500):
    root_path = (
        Path(root)
        if root
        else Path(
            str(Path.home()) + "\\\\Obsidian\\\\QwenArchiv\\\\Knowledge\\\\Models"
        )
    )
    cards = []
    if root_path.exists():
        for path in list(root_path.rglob("*.md"))[:limit]:
            try:
                text = path.read_text(encoding="utf-8", errors="ignore")
            except Exception:
                continue
            low = text.lower()
            if not any(
                word in low
                for word in [
                    "character lora",
                    "character",
                    "trigger",
                    "woman",
                    "ethnicity",
                    "country",
                ]
            ):
                continue
            fields = {}
            for line in text.splitlines():
                if ":" in line and len(line) < 300:
                    key, value = line.split(":", 1)
                    key = key.strip().lower().strip("-* ")
                    if key in {
                        "name",
                        "base",
                        "type",
                        "country",
                        "ethnicity",
                        "trigger",
                        "description",
                        "image",
                        "preview",
                        "file",
                        "strength",
                        "age",
                        "age_min",
                        "age_max",
                    }:
                        fields[key] = value.strip().strip('"')
            classification = classify_character_text(text[:4000])
            image = fields.get("image") or fields.get("preview") or ""
            if not image:
                import re

                match = re.search(
                    r"!\[[^\]]*\]\(([^)]+\.(?:png|jpg|jpeg|webp))\)", text, re.I
                )
                image = match.group(1) if match else ""
            age_text = " ".join(
                [
                    fields.get("age", ""),
                    fields.get("age_min", ""),
                    fields.get("age_max", ""),
                    fields.get("description", ""),
                    text[:2000],
                ]
            )
            age = estimate_age(age_text, classification["broad_ethnicity"])
            cards.append(
                {
                    **age,
                    "name": fields.get("name") or path.stem,
                    "note": str(path),
                    "file": fields.get("file", ""),
                    "family": fields.get("base", ""),
                    "country": fields.get("country")
                    or (
                        classification["countries"][0]
                        if classification["countries"]
                        else ""
                    ),
                    "ethnicity": fields.get("ethnicity", ""),
                    "broad": classification["broad_ethnicity"],
                    "trigger": fields.get("trigger", ""),
                    "strength": fields.get("strength", ""),
                    "description": fields.get("description", ""),
                    "preview": image,
                    "source": "Obsidian/Civitai description",
                }
            )
    return {
        "root": str(root_path),
        "exists": root_path.exists(),
        "cards": cards,
        "rule": "Obsidian character notes become graphical cards with preview, description, country and broad ethnicity; image analysis only fills missing classification.",
    }


def selected_character_modules(characters=None):
    selected = [str(item).strip() for item in (characters or []) if str(item).strip()]
    modules = []
    prompt = []
    for card in character_cards()["cards"]:
        if any(
            card["name"].lower() in item.lower()
            or card["label"].lower() == item.lower()
            for item in selected
        ):
            modules.append(
                {
                    "id": "character-" + card["name"].lower().replace(" ", "-"),
                    "file": card["file"],
                    "family": card["family"],
                    "tags": [card["country"], card["ethnicity"]] + card["broad"],
                    "strength": card["strength"],
                    "stage": 1,
                    "required": False,
                    "evidence": 0.85,
                    "conflicts": [],
                    "source": "character_card",
                    "checked": True,
                    "reason": f"Selected character card {card['name']} ({card['country'] or card['ethnicity']}).",
                    "best_package": True,
                }
            )
            if card.get("trigger"):
                prompt.append(card["trigger"])
            prompt.append(card["description"])
    return {
        "modules": modules,
        "prompt_add": ", ".join([item for item in prompt if item]),
    }


BODY_CREATOR_FIELDS = {
    "breast_size": {
        "min": 0,
        "max": 30,
        "default": 15,
        "steps": [
            "completely flat chest, almost no breast volume",
            "very flat chest",
            "flat small breasts",
            "small breasts",
            "small-medium breasts",
            "medium-small breasts",
            "natural medium breasts",
            "medium breasts",
            "medium-full breasts",
            "full breasts",
            "large breasts",
            "very large breasts",
            "huge breasts",
            "extremely huge breasts",
            "gigantic breasts, exaggerated udder-like volume",
        ],
    },
    "breast_firmness": {
        "min": 0,
        "max": 30,
        "default": 15,
        "steps": ["very sagging breasts"] * 5
        + ["soft natural breasts"] * 5
        + ["firm breasts"] * 5,
    },
    "areola_size": {
        "min": 0,
        "max": 30,
        "default": 15,
        "steps": ["tiny areolae"] * 5 + ["natural areolae"] * 5 + ["large areolae"] * 5,
    },
    "areola_puffy": {
        "min": 0,
        "max": 30,
        "default": 0,
        "steps": ["flat areolae"] * 8 + ["puffy areolae"] * 7,
    },
    "nipple_inverted": {
        "min": 0,
        "max": 30,
        "default": 0,
        "steps": ["protruding nipples"] * 8 + ["inverted nipples"] * 7,
    },
    "butt_size": {
        "min": 0,
        "max": 30,
        "default": 15,
        "steps": [
            "completely flat butt",
            "very flat butt",
            "flat small butt",
            "small butt",
            "small-medium butt",
            "medium-small butt",
            "natural medium butt",
            "medium butt",
            "medium-full butt",
            "full butt",
            "large butt",
            "very large butt",
            "huge butt",
            "extremely huge butt",
            "gigantic butt",
        ],
    },
    "butt_shape": {
        "min": 0,
        "max": 30,
        "default": 15,
        "steps": ["square butt shape"] * 4
        + ["round butt shape"] * 4
        + ["heart-shaped butt"] * 4
        + ["shelf butt shape"] * 3,
    },
    "height_cm": {
        "min": 140,
        "max": 200,
        "default": 165,
        "steps": ["very short petite height"] * 5
        + ["average height"] * 5
        + ["very tall, long legs"] * 5,
    },
    "weight": {
        "min": 0,
        "max": 30,
        "default": 15,
        "steps": ["very slim petite frame"] * 5
        + ["natural healthy body"] * 5
        + ["thick well-rounded body"] * 5,
    },
    "age": {
        "min": 18,
        "max": 99,
        "default": 25,
        "steps": ["18-year-old adult"] * 3
        + ["young adult"] * 4
        + ["mature adult"] * 4
        + ["older mature woman"] * 4,
    },
    "waist": {
        "min": 0,
        "max": 30,
        "default": 15,
        "steps": ["wide waist"] * 5
        + ["natural waist"] * 5
        + ["narrow hourglass waist"] * 5,
    },
    "hips": {
        "min": 0,
        "max": 30,
        "default": 15,
        "steps": ["narrow hips"] * 5 + ["natural hips"] * 5 + ["wide hips"] * 5,
    },
    "thighs": {
        "min": 0,
        "max": 30,
        "default": 15,
        "steps": ["slim thighs"] * 5 + ["natural thighs"] * 5 + ["thick thighs"] * 5,
    },
    "belly": {
        "min": 0,
        "max": 30,
        "default": 10,
        "steps": ["flat belly"] * 5 + ["soft natural belly"] * 5 + ["round belly"] * 5,
    },
    "muscle": {
        "min": 0,
        "max": 30,
        "default": 8,
        "steps": ["soft non-muscular body"] * 5
        + ["toned body"] * 5
        + ["muscular athletic body"] * 5,
    },
    "hair_length": {
        "min": 0,
        "max": 30,
        "default": 18,
        "steps": ["very short hair"] * 3
        + ["shoulder-length hair"] * 4
        + ["long hair"] * 4
        + ["very long hair to hips"] * 4,
    },
    "skin_tone": {
        "min": 0,
        "max": 30,
        "default": 15,
        "steps": ["very pale skin"] * 3
        + ["fair skin"] * 3
        + ["olive skin"] * 3
        + ["tan brown skin"] * 3
        + ["deep dark skin"] * 3,
    },
    "mons_pubis": {
        "min": 0,
        "max": 30,
        "default": 15,
        "steps": ["flat mons pubis"] * 5
        + ["natural mons pubis"] * 5
        + ["large prominent mons pubis, phat pussy"] * 5,
    },
    "labia_type": {
        "min": 0,
        "max": 30,
        "default": 10,
        "steps": ["innie labia"] * 5
        + ["natural labia"] * 5
        + ["outie, meaty protruding labia"] * 5,
    },
    "tight_loose": {
        "min": 0,
        "max": 30,
        "default": 10,
        "steps": ["tight closed labia"] * 5
        + ["natural closed/open state"] * 5
        + ["loose open labia, gaping"] * 5,
    },
    "pubic_hair": {
        "min": 0,
        "max": 30,
        "default": 10,
        "steps": ["smooth shaved"] * 5
        + ["visible pubic stubble"] * 5
        + ["full natural pubic hair"] * 5,
    },
    "freckles": {
        "min": 0,
        "max": 30,
        "default": 8,
        "steps": ["no freckles"] * 5 + ["light freckles"] * 5 + ["many freckles"] * 5,
    },
    "face_shape": {
        "min": 0,
        "max": 30,
        "default": 10,
        "steps": [
            "round soft face",
            "round soft face",
            "round soft face",
            "oval face",
            "oval face",
            "oval face",
            "heart-shaped face",
            "heart-shaped face",
            "heart-shaped face",
            "square jaw face",
            "square jaw face",
            "square jaw face",
            "long narrow face",
            "long narrow face",
            "long narrow face",
        ],
    },
    "eye_color": {
        "min": 0,
        "max": 30,
        "default": 10,
        "steps": [
            "dark brown eyes",
            "dark brown eyes",
            "dark brown eyes",
            "brown eyes",
            "brown eyes",
            "hazel eyes",
            "hazel eyes",
            "green eyes",
            "green eyes",
            "blue eyes",
            "blue eyes",
            "grey eyes",
            "grey eyes",
            "amber eyes",
            "amber eyes",
        ],
    },
    "lip_shape": {
        "min": 0,
        "max": 30,
        "default": 10,
        "steps": [
            "thin natural lips",
            "thin natural lips",
            "thin natural lips",
            "natural lips",
            "natural lips",
            "natural lips",
            "full lips",
            "full lips",
            "full lips",
            "very full plump lips",
            "very full plump lips",
            "very full plump lips",
            "wide lips",
            "wide lips",
            "wide lips",
        ],
    },
    "nose_shape": {
        "min": 0,
        "max": 30,
        "default": 10,
        "steps": [
            "small narrow nose",
            "small narrow nose",
            "small narrow nose",
            "natural straight nose",
            "natural straight nose",
            "natural straight nose",
            "button nose",
            "button nose",
            "button nose",
            "wide nose",
            "wide nose",
            "wide nose",
            "long elegant nose",
            "long elegant nose",
            "long elegant nose",
        ],
    },
    "hair_color": {
        "min": 0,
        "max": 30,
        "default": 10,
        "steps": [
            "black hair",
            "black hair",
            "dark brown hair",
            "dark brown hair",
            "brown hair",
            "brown hair",
            "red hair",
            "red hair",
            "blonde hair",
            "blonde hair",
            "platinum blonde hair",
            "platinum blonde hair",
            "grey hair",
            "grey hair",
            "pink hair",
        ],
    },
    "hair_texture": {
        "min": 0,
        "max": 30,
        "default": 10,
        "steps": [
            "straight hair",
            "straight hair",
            "straight hair",
            "wavy hair",
            "wavy hair",
            "wavy hair",
            "curly hair",
            "curly hair",
            "curly hair",
            "tight curly hair",
            "tight curly hair",
            "tight curly hair",
            "afro-textured hair",
            "afro-textured hair",
            "afro-textured hair",
        ],
    },
    "tattoos": {
        "min": 0,
        "max": 30,
        "default": 10,
        "steps": [
            "no tattoos",
            "no tattoos",
            "no tattoos",
            "small discreet tattoo",
            "small discreet tattoo",
            "small discreet tattoo",
            "several small tattoos",
            "several small tattoos",
            "several small tattoos",
            "large arm tattoo",
            "large arm tattoo",
            "large arm tattoo",
            "full tattoo sleeve and body tattoos",
            "full tattoo sleeve and body tattoos",
            "full tattoo sleeve and body tattoos",
        ],
    },
    "scars": {
        "min": 0,
        "max": 30,
        "default": 10,
        "steps": [
            "no visible scars",
            "no visible scars",
            "no visible scars",
            "small faint scar",
            "small faint scar",
            "small faint scar",
            "several small scars",
            "several small scars",
            "several small scars",
            "visible scar",
            "visible scar",
            "visible scar",
            "many noticeable scars",
            "many noticeable scars",
            "many noticeable scars",
        ],
    },
    "moles": {
        "min": 0,
        "max": 30,
        "default": 10,
        "steps": [
            "no moles",
            "no moles",
            "no moles",
            "few beauty marks",
            "few beauty marks",
            "few beauty marks",
            "several moles",
            "several moles",
            "several moles",
            "many moles",
            "many moles",
            "many moles",
            "many beauty marks and moles",
            "many beauty marks and moles",
            "many beauty marks and moles",
        ],
    },
    "tan_lines": {
        "min": 0,
        "max": 30,
        "default": 10,
        "steps": [
            "no tan lines",
            "no tan lines",
            "no tan lines",
            "faint tan lines",
            "faint tan lines",
            "faint tan lines",
            "visible bikini tan lines",
            "visible bikini tan lines",
            "visible bikini tan lines",
            "strong tan lines",
            "strong tan lines",
            "strong tan lines",
            "very strong pale tan-line contrast",
            "very strong pale tan-line contrast",
            "very strong pale tan-line contrast",
        ],
    },
    "nail_length": {
        "min": 0,
        "max": 30,
        "default": 10,
        "steps": [
            "short natural nails",
            "short natural nails",
            "short natural nails",
            "medium nails",
            "medium nails",
            "medium nails",
            "long nails",
            "long nails",
            "long nails",
            "very long acrylic nails",
            "very long acrylic nails",
            "very long acrylic nails",
            "extremely long stiletto nails",
            "extremely long stiletto nails",
            "extremely long stiletto nails",
        ],
    },
    "posture": {
        "min": 0,
        "max": 30,
        "default": 10,
        "steps": [
            "slouched amateur posture",
            "slouched amateur posture",
            "slouched amateur posture",
            "relaxed natural posture",
            "relaxed natural posture",
            "relaxed natural posture",
            "upright posture",
            "upright posture",
            "upright posture",
            "arched-back posture",
            "arched-back posture",
            "arched-back posture",
            "confident model posture",
            "confident model posture",
            "confident model posture",
        ],
    },
    "shoulder_width": {
        "min": 0,
        "max": 30,
        "default": 10,
        "steps": [
            "narrow shoulders",
            "narrow shoulders",
            "narrow shoulders",
            "narrow shoulders",
            "narrow shoulders",
            "natural shoulders",
            "natural shoulders",
            "natural shoulders",
            "natural shoulders",
            "natural shoulders",
            "broad shoulders",
            "broad shoulders",
            "broad shoulders",
            "broad shoulders",
            "broad shoulders",
        ],
    },
    "neck_length": {
        "min": 0,
        "max": 30,
        "default": 10,
        "steps": [
            "short neck",
            "short neck",
            "short neck",
            "short neck",
            "short neck",
            "natural neck",
            "natural neck",
            "natural neck",
            "natural neck",
            "natural neck",
            "long elegant neck",
            "long elegant neck",
            "long elegant neck",
            "long elegant neck",
            "long elegant neck",
        ],
    },
    "clit_size": {
        "min": 0,
        "max": 30,
        "default": 10,
        "steps": [
            "small hidden clitoris",
            "small hidden clitoris",
            "small hidden clitoris",
            "small hidden clitoris",
            "natural visible clitoris",
            "natural visible clitoris",
            "natural visible clitoris",
            "natural visible clitoris",
            "prominent clitoris",
            "prominent clitoris",
            "prominent clitoris",
            "prominent clitoris",
            "large swollen clitoris",
            "large swollen clitoris",
            "large swollen clitoris",
        ],
    },
    "wetness": {
        "min": 0,
        "max": 30,
        "default": 10,
        "steps": [
            "dry genitals",
            "dry genitals",
            "dry genitals",
            "slightly moist genitals",
            "slightly moist genitals",
            "slightly moist genitals",
            "wet glistening genitals",
            "wet glistening genitals",
            "wet glistening genitals",
            "very wet dripping genitals",
            "very wet dripping genitals",
            "very wet dripping genitals",
            "soaking wet genitals and thighs",
            "soaking wet genitals and thighs",
            "soaking wet genitals and thighs",
        ],
    },
    "skin_gloss": {
        "min": 0,
        "max": 30,
        "default": 10,
        "steps": [
            "matte dry skin",
            "matte dry skin",
            "matte dry skin",
            "natural skin sheen",
            "natural skin sheen",
            "natural skin sheen",
            "glossy skin",
            "glossy skin",
            "glossy skin",
            "oily shiny skin",
            "oily shiny skin",
            "oily shiny skin",
            "very wet glossy skin",
            "very wet glossy skin",
            "very wet glossy skin",
        ],
    },
    "pubic_top_hair": {
        "min": 0,
        "max": 30,
        "default": 10,
        "steps": [
            "completely smooth shaved mons",
            "completely smooth shaved mons",
            "completely smooth shaved mons",
            "light stubble on mons",
            "light stubble on mons",
            "light stubble on mons",
            "short trimmed pubic hair on mons",
            "short trimmed pubic hair on mons",
            "short trimmed pubic hair on mons",
            "natural pubic hair on mons",
            "natural pubic hair on mons",
            "natural pubic hair on mons",
            "full thick bush on mons",
            "full thick bush on mons",
            "full thick bush on mons",
        ],
    },
    "pubic_around_vagina_hair": {
        "min": 0,
        "max": 30,
        "default": 10,
        "steps": [
            "completely smooth around vagina",
            "completely smooth around vagina",
            "completely smooth around vagina",
            "visible stubble around vagina",
            "visible stubble around vagina",
            "visible stubble around vagina",
            "short hair around vagina",
            "short hair around vagina",
            "short hair around vagina",
            "natural hair around labia",
            "natural hair around labia",
            "natural hair around labia",
            "full bush around vagina",
            "full bush around vagina",
            "full bush around vagina",
        ],
    },
    "pubic_around_anus_hair": {
        "min": 0,
        "max": 30,
        "default": 10,
        "steps": [
            "completely smooth around anus",
            "completely smooth around anus",
            "completely smooth around anus",
            "visible stubble around anus",
            "visible stubble around anus",
            "visible stubble around anus",
            "short hair around anus",
            "short hair around anus",
            "short hair around anus",
            "natural hair around anus",
            "natural hair around anus",
            "natural hair around anus",
            "full hair around anus",
            "full hair around anus",
            "full hair around anus",
        ],
    },
    "armpit_hair": {
        "min": 0,
        "max": 30,
        "default": 10,
        "steps": [
            "smooth shaved armpits",
            "smooth shaved armpits",
            "smooth shaved armpits",
            "light armpit stubble",
            "light armpit stubble",
            "light armpit stubble",
            "short armpit hair",
            "short armpit hair",
            "short armpit hair",
            "natural armpit hair",
            "natural armpit hair",
            "natural armpit hair",
            "full unshaved armpit hair",
            "full unshaved armpit hair",
            "full unshaved armpit hair",
        ],
    },
    "arm_hair": {
        "min": 0,
        "max": 30,
        "default": 10,
        "steps": [
            "smooth arms",
            "smooth arms",
            "smooth arms",
            "fine light arm hair",
            "fine light arm hair",
            "fine light arm hair",
            "visible arm hair",
            "visible arm hair",
            "visible arm hair",
            "noticeable dark arm hair",
            "noticeable dark arm hair",
            "noticeable dark arm hair",
            "very hairy arms",
            "very hairy arms",
            "very hairy arms",
        ],
    },
    "belly_trail_hair": {
        "min": 0,
        "max": 30,
        "default": 10,
        "steps": [
            "smooth belly",
            "smooth belly",
            "smooth belly",
            "fine peach fuzz on belly",
            "fine peach fuzz on belly",
            "fine peach fuzz on belly",
            "visible belly hair trail",
            "visible belly hair trail",
            "visible belly hair trail",
            "dark belly hair trail",
            "dark belly hair trail",
            "dark belly hair trail",
            "full belly hair",
            "full belly hair",
            "full belly hair",
        ],
    },
    "lower_butt_fuzz": {
        "min": 0,
        "max": 30,
        "default": 10,
        "steps": [
            "smooth lower butt",
            "smooth lower butt",
            "smooth lower butt",
            "fine peach fuzz on lower butt",
            "fine peach fuzz on lower butt",
            "fine peach fuzz on lower butt",
            "visible fuzz along lower butt",
            "visible fuzz along lower butt",
            "visible fuzz along lower butt",
            "noticeable hair along lower butt crease",
            "noticeable hair along lower butt crease",
            "noticeable hair along lower butt crease",
            "full lower butt hair",
            "full lower butt hair",
            "full lower butt hair",
        ],
    },
    "leg_hair": {
        "min": 0,
        "max": 30,
        "default": 10,
        "steps": [
            "smooth shaved legs",
            "smooth shaved legs",
            "smooth shaved legs",
            "few isolated leg hairs",
            "few isolated leg hairs",
            "few isolated leg hairs",
            "visible leg stubble",
            "visible leg stubble",
            "visible leg stubble",
            "natural leg hair",
            "natural leg hair",
            "natural leg hair",
            "full unshaved leg hair",
            "full unshaved leg hair",
            "full unshaved leg hair",
        ],
    },
    "back_hair": {
        "min": 0,
        "max": 30,
        "default": 10,
        "steps": [
            "smooth back",
            "smooth back",
            "smooth back",
            "smooth back",
            "fine peach fuzz on back",
            "fine peach fuzz on back",
            "fine peach fuzz on back",
            "fine peach fuzz on back",
            "visible back hair",
            "visible back hair",
            "visible back hair",
            "visible back hair",
            "noticeable back hair",
            "noticeable back hair",
            "noticeable back hair",
        ],
    },
    "chest_hair": {
        "min": 0,
        "max": 30,
        "default": 10,
        "steps": [
            "smooth chest",
            "smooth chest",
            "smooth chest",
            "smooth chest",
            "fine chest peach fuzz",
            "fine chest peach fuzz",
            "fine chest peach fuzz",
            "fine chest peach fuzz",
            "visible chest hair",
            "visible chest hair",
            "visible chest hair",
            "visible chest hair",
            "noticeable chest hair",
            "noticeable chest hair",
            "noticeable chest hair",
        ],
    },
    "facial_hair": {
        "min": 0,
        "max": 30,
        "default": 10,
        "steps": [
            "smooth face",
            "smooth face",
            "smooth face",
            "smooth face",
            "fine facial peach fuzz",
            "fine facial peach fuzz",
            "fine facial peach fuzz",
            "fine facial peach fuzz",
            "visible upper-lip fuzz",
            "visible upper-lip fuzz",
            "visible upper-lip fuzz",
            "visible upper-lip fuzz",
            "noticeable facial hair",
            "noticeable facial hair",
            "noticeable facial hair",
        ],
    },
    "makeup": {
        "min": 0,
        "max": 30,
        "default": 5,
        "steps": ["no makeup, natural face"] * 5
        + ["light natural makeup"] * 5
        + ["strong glamour makeup"] * 5,
    },
}
PIERCING_PRESETS = {
    "none": [],
    "nipple": ["nipple piercings"],
    "navel": ["navel piercing"],
    "nose": ["nose ring"],
    "ear": ["multiple ear piercings"],
    "lip": ["lip piercing"],
    "eyebrow": ["eyebrow piercing"],
    "clitoral_hood": ["clitoral hood piercing"],
    "labia": ["labia piercings"],
    "full": [
        "nipple piercings",
        "navel piercing",
        "nose ring",
        "multiple ear piercings",
    ],
}
BODY_PRESETS = {
    "petite_flat": {
        "breast_size": 2,
        "butt_size": 6,
        "height_cm": 155,
        "weight": 6,
        "waist": 20,
        "hips": 8,
        "thighs": 8,
    },
    "natural": {"breast_size": 15, "butt_size": 15, "height_cm": 165, "weight": 15},
    "thick": {
        "breast_size": 22,
        "butt_size": 24,
        "weight": 24,
        "hips": 24,
        "thighs": 24,
        "mons_pubis": 22,
    },
    "milf": {
        "age": 35,
        "breast_size": 20,
        "butt_size": 20,
        "weight": 20,
        "breast_firmness": 10,
    },
    "granny": {"age": 50, "breast_firmness": 5, "weight": 18},
    "amateur_hair": {
        "pubic_top_hair": 12,
        "pubic_around_vagina_hair": 14,
        "pubic_around_anus_hair": 12,
        "armpit_hair": 10,
        "arm_hair": 10,
        "belly_trail_hair": 12,
        "lower_butt_fuzz": 12,
        "leg_hair": 12,
    },
    "smooth": {
        "pubic_top_hair": 0,
        "pubic_around_vagina_hair": 0,
        "pubic_around_anus_hair": 0,
        "armpit_hair": 0,
        "arm_hair": 0,
        "belly_trail_hair": 0,
        "lower_butt_fuzz": 0,
        "leg_hair": 0,
    },
    "full_bush": {
        "pubic_top_hair": 30,
        "pubic_around_vagina_hair": 30,
        "pubic_around_anus_hair": 30,
        "armpit_hair": 24,
        "leg_hair": 24,
    },
    "athletic": {"muscle": 24, "weight": 12, "belly": 2, "thighs": 18},
}


def body_creator_plan(values=None, piercings=None, preset=""):
    incoming = dict(values or {})
    values = dict(BODY_PRESETS.get(str(preset or ""), {}))
    values.update(incoming)
    prompt = []
    config = {}
    modules = []
    for key, definition in BODY_CREATOR_FIELDS.items():
        raw = values.get(key, definition["default"])
        try:
            value = float(raw)
        except Exception:
            value = definition["default"]
        value = max(definition["min"], min(definition["max"], value))
        normalized = (value - definition["min"]) / max(
            1, definition["max"] - definition["min"]
        )
        step = min(14, max(0, int(normalized * 15)))
        config[key] = {
            "value": value,
            "step_0_14": step,
            "prompt": definition["steps"][step],
        }
        prompt.append(definition["steps"][step])
        if key == "breast_size" and value <= 5:
            modules.append(
                {
                    "id": "krea-small-breast",
                    "reason": "Flat/small breast slider step",
                    "strength": round(0.9 - value * 0.08, 2),
                }
            )
        if key in {"butt_size", "weight", "thighs", "mons_pubis"} and value >= 20:
            modules.append(
                {
                    "id": "moss-thick",
                    "reason": f"{key} high slider step",
                    "strength": 0.8,
                }
            )
        if key == "labia_type" and value <= 8:
            modules.append(
                {"id": "krea-innie", "reason": "Innie slider step", "strength": 0.8}
            )
        if key == "tight_loose" and value >= 20:
            modules.append(
                {"id": "sdxl-loose", "reason": "Loose slider step", "strength": 0.9}
            )
    piercing_prompt = []
    for name in piercings or []:
        piercing_prompt.extend(PIERCING_PRESETS.get(str(name), []))
    prompt.extend(piercing_prompt)
    return {
        "values": config,
        "preset": preset,
        "piercings": piercings or [],
        "prompt_add": ", ".join(prompt),
        "modules": modules,
        "model_3d": body_3d_plan(),
        "camera": {
            "views": ["front", "side", "top", "bottom", "back"],
            "zoom_targets": ["full body", "breasts", "butt", "face", "mons/labia"],
            "interaction": "drag to rotate camera, wheel/buttons to zoom",
        },
        "rule": "0-30 body sliders map to 15 prompt/config steps; low breast steps use flat/small-breast LoRA support, high body steps use thick support, innie/loose use anatomy modules.",
    }


LOCATION_PRESETS = {
    "garage": "inside a realistic garage, concrete floor, tools and parked car in background",
    "bedroom": "cozy bedroom, bed and soft bedding in background",
    "hospital": "adult hospital room, medical bed and clinical equipment in background",
    "adult classroom": "adult university classroom, desks and blackboard in background, adult setting only",
    "car interior": "inside a car, seats, steering wheel and windows visible",
    "hell": "dark hell-like fantasy background, fire, smoke and stone",
    "heaven": "bright heaven-like background, clouds and soft divine light",
    "living room": "realistic living room, sofa, rug and lamps",
    "beach": "sandy beach, sea and sky in background",
    "desert": "hot desert, sand dunes and harsh sun",
    "water": "in clear water, wet skin and reflections",
    "swimming pool": "swimming pool edge, blue water and tiles",
    "concrete wall": "raw concrete wall background, urban texture",
    "forest": "forest clearing, trees and natural ground",
    "kitchen": "realistic kitchen, counters and cabinets",
    "office": "modern office, desk, chair and windows",
    "rooftop": "city rooftop at dusk, skyline background",
    "street night": "wet city street at night, neon reflections",
    "dungeon": "dark dungeon room, stone walls and chains as props",
    "castle": "old castle room, stone walls and candles",
    "spaceship": "futuristic spaceship interior, metal panels and lights",
    "sauna": "wooden sauna interior, steam and benches",
    "gym": "gym interior, weights and mirrors",
    "library": "quiet library, bookshelves in background",
}
LIGHTING_PRESETS = {
    "studio light": "professional studio light, softbox, clean shadows",
    "camera flash": "harsh direct camera flash, bright highlights on skin",
    "sunlight": "bright natural sunlight",
    "moonlight": "cool moonlight at night",
    "night vision": "green night-vision camera look, grainy infrared light",
    "candlelight": "warm flickering candlelight",
    "neon light": "colorful neon light reflections",
    "red light": "deep red light",
    "blue light": "cool blue light",
    "backlight": "strong backlight and rim glow",
    "rim light": "rim light outlining the body",
    "overcast light": "soft overcast daylight",
    "sunset light": "warm sunset golden light",
    "sunrise light": "soft sunrise light",
    "fluorescent light": "cold fluorescent ceiling light",
    "tv light": "flickering TV light in a dark room",
    "firelight": "warm firelight and moving shadows",
    "underwater light": "blue underwater caustic light",
    "spotlight": "single dramatic spotlight",
    "laser light": "colorful laser beams in dark room",
}
BDSM_TAGS = [
    "bdsm",
    "bondage",
    "bound",
    "forced orgasm roleplay",
    "whipped",
    "scratches",
    "skin redness",
    "fake blood",
    "bruises",
    "fear expression",
    "smeared lipstick",
    "smeared eye makeup",
    "tears",
    "rope marks",
    "handcuffs",
    "collar",
    "blindfold",
    "gag",
    "spanking marks",
    "dominant pose",
    "submissive pose",
]


def scene_plan(location="", lighting="", bdsm=False, bdsm_intensity=1):
    location_key = str(location or "").lower()
    lighting_key = str(lighting or "").lower()
    intensity = max(0, min(3, int(bdsm_intensity or 0)))
    prompt = [
        LOCATION_PRESETS.get(location_key, ""),
        LIGHTING_PRESETS.get(lighting_key, ""),
    ]
    modules = []
    tags = []
    if bdsm:
        tags = BDSM_TAGS[:]
        prompt.append("BDSM roleplay")
        prompt.append(
            "bondage, bound wrists, collar, rope marks, whipped marks, scratches, skin redness, bruises, smeared lipstick, smeared eye makeup, tears, fearful submissive expression"
        )
        if intensity >= 2:
            prompt.append(
                "more scratches, stronger redness, fake blood smears, blue bruises, trembling fear expression, forced orgasm roleplay"
            )
        if intensity >= 3:
            prompt.append(
                "intense staged BDSM scene, heavy rope marks, dramatic tears, messy makeup, strong fear and overwhelmed expression"
            )
        modules.append(
            {
                "id": "moss-bruises",
                "file": "bruises-000008.safetensors",
                "family": "MOSS",
                "tags": ["bdsm", "bruises", "scratches"],
                "strength": 0.55 + intensity * 0.15,
                "checked": True,
                "required": False,
                "evidence": 0.72,
                "reason": "BDSM bruise/redness support LoRA",
                "best_package": True,
            }
        )
    return {
        "location": location_key,
        "lighting": lighting_key,
        "bdsm": bool(bdsm),
        "bdsm_intensity": intensity,
        "prompt_add": ", ".join(item for item in prompt if item),
        "tags": tags,
        "modules": modules,
        "location_presets": [
            {
                "name": name,
                "prompt": text,
                "example_image": f"C:\\AI\\qwen4-stack\\preset-examples\\locations\\{name.replace(' ', '-')}.png",
                "idle_status": "queued_example_image",
            }
            for name, text in LOCATION_PRESETS.items()
        ],
        "lighting_presets": [
            {
                "name": name,
                "prompt": text,
                "example_image": f"C:\\AI\\qwen4-stack\\preset-examples\\lighting\\{name.replace(' ', '-')}.png",
                "idle_status": "queued_example_image",
            }
            for name, text in LIGHTING_PRESETS.items()
        ],
        "idle_example_queue": [f"location:{name}" for name in LOCATION_PRESETS]
        + [f"lighting:{name}" for name in LIGHTING_PRESETS],
        "rule": "Idle learning generates one seed-42 example image per location and lighting preset, saves it under preset-examples, and shows it in the preset gallery. BDSM prompt wording is simply BDSM roleplay.",
    }


def body_3d_plan():
    return {
        "current": "procedural local 3D mannequin in the browser; no download and no GPU, slider values deform ellipsoid body parts and camera orbit/zoom is realtime",
        "real_model": {
            "source": "MakeHuman / MPFB in Blender",
            "why": "Parametric human generator with body/face sliders; MPFB is GPL tool code, MakeHuman base mesh/targets/assets can be CC0 depending on pack",
            "export": "Blender shape keys -> glTF/GLB morph targets with named targets",
            "runtime": "Three.js GLTFLoader locally vendored, OrbitControls, mesh.morphTargetDictionary and morphTargetInfluences",
            "target_file": "C:\\AI\\qwen4-stack\\character-3d\\base_body.glb",
            "sidecar": "C:\\AI\\qwen4-stack\\character-3d\\morph-map.json",
        },
        "slider_to_morph": {
            "breast_size": ["breast_cup_min", "breast_cup_max"],
            "breast_firmness": ["breast_firmness_min", "breast_firmness_max"],
            "butt_size": ["butt_min", "butt_max"],
            "weight": ["weight_min", "weight_max"],
            "muscle": ["muscle_min", "muscle_max"],
            "height_cm": ["height_min", "height_max"],
            "age": ["age_young", "age_old"],
            "waist": ["waist_min", "waist_max"],
            "hips": ["hips_min", "hips_max"],
            "thighs": ["thighs_min", "thighs_max"],
            "face_shape": ["face_round", "face_long"],
            "nose_shape": ["nose_small", "nose_wide"],
            "lip_shape": ["lips_thin", "lips_full"],
        },
        "not_mesh_morphs": [
            "hair color",
            "eye color",
            "skin tone",
            "tattoos",
            "scars",
            "moles",
            "tan lines",
            "body hair zones",
            "piercings",
            "wetness",
            "skin gloss",
        ],
        "not_mesh_method": "Materials, textures, decals, hair cards/meshes and small accessory meshes; prompt/config still carries exact values",
        "avoid": "SMPL-X as default because model download requires registration and licence is non-commercial scientific research; commercial use needs separate licence",
        "steps": [
            "Install Blender + MPFB after quantization",
            "Generate adult female base mesh",
            "Bake selected MakeHuman targets as named shape keys",
            "Export GLB morph targets",
            "Vendor Three.js locally, no CDN",
            "Map Suite 0-30 sliders to morph influences -1..1 or 0..1",
            "Keep procedural mannequin as fallback if GLB missing",
        ],
    }


def country_plan(country="", mix="", characters=None):
    country = str(country or "").strip()
    mix = str(mix or "").strip()
    if not country and not mix:
        return {
            "country": "",
            "mix": "",
            "exact_modules": [],
            "similar": [],
            "prompt_add": "",
            "persistent": True,
        }
    exact = []
    for name in [country, mix]:
        if name:
            exact.extend(
                module["id"]
                for module in MODULE_CATALOG
                if f"country:{name.lower()}" in [tag.lower() for tag in module["tags"]]
            )
    similar = COUNTRY_SIMILAR.get(country.lower(), [])
    prompt_bits = []
    if country:
        prompt_bits.append(
            f"{country} woman" + (f", mixed with {mix} features" if mix else "")
        )
    elif mix:
        prompt_bits.append(f"{mix} woman")
    if country and not exact:
        prompt_bits.append(
            "authentic regional facial features, natural hair and skin tone"
        )
        if similar:
            prompt_bits.append("similar regional influence: " + ", ".join(similar[:3]))
    return {
        "country": country,
        "mix": mix,
        "exact_modules": sorted(set(exact)),
        "similar": similar,
        "prompt_add": ", ".join(prompt_bits),
        "persistent": True,
        "rule": "Country dropdown stays active when another character is selected; exact country LoRA/character modules are checked on the right, otherwise prompt plus similar-region modules are used.",
    }


def slider_plan(sliders=None):
    sliders = sliders or {}
    prompt = []
    values = {}
    for key, definition in SLIDER_DEFS.items():
        try:
            value = float(sliders.get(key, 0) or 0)
        except Exception:
            value = 0.0
        value = max(definition["min"], min(definition["max"], value))
        values[key] = value
        if value <= -0.25:
            prompt.append(definition["negative"])
        elif value >= 0.25:
            prompt.append(definition["positive"])
    return {
        "values": values,
        "prompt_add": ", ".join(prompt),
        "definitions": SLIDER_DEFS,
    }


def obsidian_slider_discovery(root=None, limit=500):
    root_path = (
        Path(root)
        if root
        else Path(
            str(Path.home()) + "\\\\Obsidian\\\\QwenArchiv\\\\Knowledge\\\\Models"
        )
    )
    found = []
    if root_path.exists():
        for path in list(root_path.rglob("*.md"))[:limit]:
            try:
                text = path.read_text(encoding="utf-8", errors="ignore")
            except Exception:
                continue
            low = text.lower()
            if any(
                word in low
                for word in ["slider", "adjuster", "breast size", "butt size", "height"]
            ):
                found.append(
                    {
                        "note": str(path),
                        "name": path.stem,
                        "keywords": [
                            word
                            for word in [
                                "slider",
                                "adjuster",
                                "breast size",
                                "butt size",
                                "height",
                            ]
                            if word in low
                        ],
                    }
                )
    return {
        "root": str(root_path),
        "exists": root_path.exists(),
        "sliders": found,
        "rule": "Obsidian slider/adjuster notes become candidate slider modules; bench evidence decides checked defaults.",
    }


PROMPT_SECTION_ORDER = [
    "subject",
    "body",
    "hair_face",
    "clothing",
    "pose",
    "action",
    "anatomy_state",
    "object",
    "scene",
    "lighting_camera",
    "quality",
]
PROMPT_CATEGORY_SECTION = {
    "person": "subject",
    "archetype": "subject",
    "body": "body",
    "anatomy": "body",
    "hair": "hair_face",
    "face": "hair_face",
    "grooming": "hair_face",
    "accessory": "hair_face",
    "clothing": "clothing",
    "pose": "pose",
    "solo_position": "pose",
    "solo_practice": "action",
    "action": "action",
    "genital_state": "anatomy_state",
    "toy": "object",
    "object": "object",
    "food": "object",
    "fetish": "clothing",
    "scene": "scene",
    "location": "scene",
    "light": "lighting_camera",
    "lighting": "lighting_camera",
    "camera": "lighting_camera",
    "framing": "lighting_camera",
    "quality": "quality",
    "skin": "quality",
    "bdsm": "action",
}
PROMPT_NEGATIVE = "blurry, deformed anatomy, extra fingers, missing fingers, fused fingers, distorted hands, extra limbs, missing limbs, second person, man, male, cropped head, cropped hands, plastic skin, cartoon, CGI, watermark, text"


def _prompt_clean(parts):
    seen = set()
    out = []
    for part in parts:
        for piece in str(part).split(","):
            piece = " ".join(piece.strip().split())
            key = piece.lower()
            if piece and key not in seen:
                seen.add(key)
                out.append(piece)
    return out


def prompt_story_plan(
    tags=None,
    prompt="",
    country="",
    country_mix="",
    characters=None,
    location="",
    lighting="",
    bdsm=False,
    max_words=170,
):
    """Merge selected tags into one ordered scene prompt instead of a tag soup.

    Strategy: subject first, then body/hair/clothing, one main pose, one main
    action, anatomy/state, object, scene, lighting/camera and quality last.
    Tags are expanded to concrete visual phrases, duplicates are removed and
    low-priority quality words are dropped first when the word budget is hit.
    The local LLM may rewrite this plan, but must keep every must_keep item.
    """
    tags = [str(t).strip() for t in (tags or []) if str(t).strip()]
    sections = {name: [] for name in PROMPT_SECTION_ORDER}
    must_keep = []
    for tag in tags:
        item = TAG_CATALOG_BY_LABEL.get(
            tag.lower(), {"label": tag, "category": "custom", "prompt": tag}
        )
        dimension = TAG_DIMENSIONS.get(tag.lower(), "")
        section = {
            "genital_state": "anatomy_state",
            "pose_action": "pose",
            "lighting": "lighting_camera",
            "framing": "lighting_camera",
            "clothing_state": "clothing",
            "quality": "quality",
            "anatomy": "body",
        }.get(dimension) or PROMPT_CATEGORY_SECTION.get(item.get("category"), "action")
        expansion = {
            "bend over solo": "bending over on her bed, butt toward camera, looking back at camera",
            "bedroom": "in her bedroom, on her bed",
            "dental braces": "dental braces on teeth",
        }.get(tag.lower()) or AGE_PROMPTS.get(
            tag.lower(),
            TAG_TEST_REQUIREMENTS.get(tag.lower())
            or item.get("prompt")
            or item.get("prompt_add")
            or tag,
        )
        sections[section].extend(_prompt_clean([expansion]))
        must_keep.append(tag)
    if country:
        sections["subject"].extend(
            _prompt_clean(
                [country_plan(country, country_mix, characters)["prompt_add"]]
            )
        )
    if location:
        sections["scene"].extend(
            _prompt_clean([scene_plan(location, lighting, bdsm)["prompt_add"]])
        )
    elif lighting:
        sections["lighting_camera"].extend(_prompt_clean([lighting]))
    if bdsm:
        sections["action"].extend(
            _prompt_clean([scene_plan(location, lighting, True)["prompt_add"]])
        )
    if prompt:
        sections["scene"].extend(_prompt_clean([prompt]))
    if not sections["subject"]:
        sections["subject"].append("one single adult woman")
    if not sections["quality"]:
        sections["quality"].extend(
            ["photorealistic", "detailed natural skin", "sharp focus"]
        )
    seen = set()
    for name in PROMPT_SECTION_ORDER:
        sections[name] = [
            x
            for x in _prompt_clean(sections[name])
            if not (x.lower() in seen or seen.add(x.lower()))
        ]

    def render(limit):
        chosen = {name: list(values) for name, values in sections.items()}
        # Drop optional quality/camera detail first, never subject/pose/action/state/object.
        for name in ["quality", "lighting_camera", "hair_face", "body"]:
            while (
                sum(len(" ".join(v).split()) for v in chosen.values()) > limit
                and len(chosen[name]) > 1
            ):
                chosen[name].pop()
        sentences = []
        subject = ", ".join(
            chosen["subject"]
            + chosen["body"]
            + chosen["hair_face"]
            + chosen["clothing"]
        )
        if subject:
            sentences.append(subject[0].upper() + subject[1:])
        action = ", ".join(
            chosen["pose"]
            + chosen["action"]
            + chosen["anatomy_state"]
            + chosen["object"]
        )
        if action:
            sentences.append("She is " + action)
        scene = ", ".join(
            chosen["scene"] + chosen["lighting_camera"] + chosen["quality"]
        )
        if scene:
            sentences.append(scene[0].upper() + scene[1:])
        return ". ".join(sentences) + "."

    full = render(max_words)
    short = render(90)
    return {
        "strategy": "ordered scene prompt, not tag soup: subject/body/hair/clothing, one main pose, one main action, anatomy/state, object, scene, lighting/camera, quality last; expand tags to visible phrases, deduplicate, keep must-keep items, drop quality detail first over budget",
        "sections": sections,
        "must_keep": must_keep,
        "prompt": full,
        "prompt_short": short,
        "negative_prompt": PROMPT_NEGATIVE,
        "word_count": len(full.split()),
        "max_words": max_words,
        "llm_rewrite_rule": "Local LLM may merge grammar and remove repetition, but must not invent a second person, change pose/action/object, drop must_keep tags, or add explanatory safety wording to the prompt.",
        "bench_rule": "Compare tag-soup vs ordered prompt vs LLM rewrite with same seed 42, same base, same LoRAs and same feature-specific requirement; score feature visibility, hands, anatomy, identity and realism separately.",
    }


def stage_prompt_plan(
    tags=None,
    prompt="",
    country="",
    country_mix="",
    characters=None,
    location="",
    lighting="",
    bdsm=False,
    stages=None,
):
    """Build per-stage positive/negative prompts for a chain.

    Stage 1 gets the full ordered scene prompt. Later img2img/refine stages do
    not repeat the whole prompt: they get a short anchor (identity, pose,
    action, state, object) plus only the new delta for that stage. Negative
    prompts are separate columns and grow only with stage-specific errors.
    """
    story = prompt_story_plan(
        tags, prompt, country, country_mix, characters, location, lighting, bdsm
    )
    sec = story["sections"]
    anchor_parts = (
        sec["subject"][:4]
        + sec["pose"]
        + sec["action"]
        + sec["anatomy_state"]
        + sec["object"]
    )
    anchor = ", ".join(_prompt_clean(anchor_parts))
    if stages:
        stage_defs = []
        for item in stages:
            base = item.get("base") or {}
            stage_defs.append(
                {
                    "name": base.get("id") or item.get("name") or "stage",
                    "family": base.get("family") or item.get("family"),
                    "denoise": (base.get("config") or {}).get(
                        "denoise", item.get("denoise")
                    ),
                    "focus": base.get("role") or item.get("focus") or "detail",
                }
            )
    else:
        stage_defs = [
            {
                "name": "base_generation",
                "family": "MOSS",
                "denoise": 1.0,
                "focus": "pose, bed, scene, opening, hands",
            },
            {
                "name": "refine",
                "family": "Krea2",
                "denoise": 0.35,
                "focus": "anatomy detail, skin, face, hands, wetness",
            },
            {
                "name": "fix_upscale",
                "family": "fix",
                "denoise": 0.25,
                "focus": "correct marked errors only, preserve composition",
            },
        ]
    out = []
    for index, stage in enumerate(stage_defs, 1):
        if index == 1:
            positive = story["prompt"]
            delta = "full scene"
            preserve = "nothing yet; create composition"
            negative = story["negative_prompt"]
        elif stage.get("family") == "fix":
            positive = f"Preserve the same woman, same pose, same scene. Fix only: {stage.get('focus', 'marked errors')}. Anchor: {anchor}."
            delta = stage.get("focus", "")
            preserve = "identity, pose, action, object, scene, lighting"
            negative = (
                story["negative_prompt"]
                + ", changed identity, changed pose, new person, new object, different room"
            )
        else:
            positive = f"Same woman, same pose and same action. Improve only: {stage.get('focus', 'detail')}. Anchor: {anchor}. {', '.join(sec['quality'])}."
            delta = stage.get("focus", "")
            preserve = "identity, pose, action, anatomy state, object, scene"
            negative = (
                story["negative_prompt"]
                + ", changed identity, changed pose, closed anatomy, extra object, studio render"
            )
        out.append(
            {
                "stage": index,
                "name": stage.get("name"),
                "family": stage.get("family"),
                "denoise": stage.get("denoise"),
                "positive_prompt": positive,
                "negative_prompt": negative,
                "anchor": anchor if index > 1 else "",
                "delta_only": delta,
                "preserve": preserve,
                "repeat_full_prompt": index == 1,
                "word_count": len(positive.split()),
            }
        )
    return {
        "columns": [
            "positive_prompt",
            "negative_prompt",
            "anchor",
            "delta_only",
            "preserve",
        ],
        "rule": "Stage 1 full positive/negative. Refine stages use short anchor plus delta only, never repeat the full prompt. Negative column contains only errors to avoid; positive column contains only visible desired content.",
        "stages": out,
        "must_keep": story["must_keep"],
    }


FEEDBACK_PATH = STACK / "image-feedback.jsonl"
PROMPT_STRATEGY_PATH = STACK / "prompt-strategy.json"


def image_feedback_record(
    rating,
    good_text="",
    bad_text="",
    image="",
    stage_images=None,
    tags=None,
    prompt_story=None,
    stage_prompts=None,
    config=None,
    confirm=True,
):
    """Save user's one-click good/bad verdict plus optional praise/criticism.

    The record keeps final image, intermediate stage images, tags, ordered
    prompt, per-stage positive/negative prompts and config so the local AI can
    later analyse image + prompts + stages against his verdict.
    """
    rating = str(rating or "").strip().lower()
    if rating not in {"good", "bad"}:
        raise ValueError("rating must be good or bad")
    if confirm is not True:
        raise PermissionError("Saving feedback requires the save button.")
    record = {
        "timestamp": datetime.now(UTC).isoformat(),
        "rating": rating,
        "good_text": str(good_text or ""),
        "bad_text": str(bad_text or ""),
        "image": str(image or ""),
        "stage_images": [str(x) for x in (stage_images or [])],
        "tags": list(tags or []),
        "prompt_story": prompt_story or {},
        "stage_prompts": stage_prompts or {},
        "config": config or {},
        "analysis_status": "pending_idle_analysis",
    }
    FEEDBACK_PATH.parent.mkdir(parents=True, exist_ok=True)
    with FEEDBACK_PATH.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(record, ensure_ascii=False) + "\n")
    audit_action("image.feedback.record", "ok", "core")
    return {
        "saved": True,
        "path": str(FEEDBACK_PATH),
        "rating": rating,
        "analysis_status": record["analysis_status"],
    }


def image_feedback_read(limit=100):
    rows = []
    try:
        for line in FEEDBACK_PATH.read_text(encoding="utf-8").splitlines()[
            -int(limit) :
        ]:
            if line.strip():
                rows.append(json.loads(line))
    except FileNotFoundError:
        pass
    return {"path": str(FEEDBACK_PATH), "count": len(rows), "records": rows}


def prompt_learning_plan(limit=100):
    data = image_feedback_read(limit)
    return {
        "records": data["count"],
        "strategy_path": str(PROMPT_STRATEGY_PATH),
        "method": [
            "idle only, never during GPU lock or generation",
            "vision model inspects final image and every stage image",
            "compare visible result with must-keep tags, stage positive/negative prompts and config",
            "use user rating plus good_text as reward and bad_text as penalty",
            "find which stage introduced or fixed each praised/criticised feature",
            "update prompt strategy weights: section order, phrase strength, anchor length, delta wording, negative terms, LoRA strengths and denoise",
            "promote only changes supported by repeated feedback or seed-42 A/B bench",
            "write learned strategy and evidence to Obsidian and prompt-strategy.json",
        ],
        "ai_role": "AI fills prompts from presets first, then learns from feedback; presets are the starting grammar, feedback changes weights and wording over time.",
        "execution": "plan only until runtime acceptance and idle schedule approval",
    }


DEFAULT_SEED = 42
MODEL_SETTING_PROFILES = {
    "Krea2 Turbo": {
        "steps": 8,
        "cfg": 1.0,
        "sampler": "euler",
        "scheduler": "beta",
        "denoise_txt2img": 1.0,
        "denoise_refine": 0.35,
        "resolution": "1024x1536 default, native up to 2048",
        "encoder": "qwen3vl_4b, type krea2",
        "vae": "qwen_image_vae",
        "negative": "weak at CFG 1; positive wording matters more",
        "notes": "Turbo is distilled to 8 steps. More steps or CFG above about 1.5 can oversaturate or distort.",
    },
    "Krea2 Raw": {
        "steps": 52,
        "cfg": 3.5,
        "sampler": "euler",
        "scheduler": "simple",
        "denoise_txt2img": 1.0,
        "denoise_refine": 0.35,
        "resolution": "up to 1024",
        "encoder": "qwen3vl_4b, type krea2",
        "vae": "qwen_image_vae",
        "negative": "effective",
        "notes": "Raw is for training and full-step sampling, not the fast Suite default.",
    },
    "MOSS Turbo/Jib": {
        "steps": 8,
        "cfg": 1.0,
        "sampler": "euler",
        "scheduler": "beta",
        "denoise_txt2img": 1.0,
        "denoise_refine": 0.35,
        "resolution": "1024x1536",
        "encoder": "qwen3.5_9b, type moss_image",
        "vae": "flux2-vae",
        "latent": "EmptyFlux2LatentImage",
        "negative": "weak at CFG 1",
        "notes": "Best first stage for pose, bed, wet sheets and opening in user bench.",
    },
    "MOSS SFT": {
        "steps": 50,
        "cfg": 3.0,
        "sampler": "euler",
        "scheduler": "simple",
        "shift": 5,
        "denoise_txt2img": 1.0,
        "resolution": "1024x1536",
        "encoder": "qwen3.5_9b, type moss_image",
        "vae": "flux2-vae",
        "negative": "effective",
        "notes": "Do not run SFT with Turbo 8/1 config; that produced mush.",
    },
    "SDXL mop/DirtyRealism": {
        "steps": "6-14",
        "cfg": "1.0-1.3",
        "sampler": "lcm",
        "scheduler": "karras/exponential/beta",
        "denoise_txt2img": 1.0,
        "denoise_refine": 0.35,
        "resolution": "832x1216 or 1024x1536",
        "clip_skip": "1-5",
        "negative": "moderate",
        "notes": "Fast fallback; manufacturer LCM settings matter.",
    },
    "Qwen-Image-2.1": {
        "steps": "6-8 turbo, more for base",
        "cfg": 1.0,
        "sampler": "euler",
        "scheduler": "simple/beta",
        "denoise_txt2img": 1.0,
        "denoise_refine": 0.35,
        "resolution": "1024x1536",
        "negative": "weak at CFG 1",
        "notes": "Clean body/face and editing; explicit opening weaker in bench.",
    },
    "Flux3 Klein": {
        "steps": "8-20 depending checkpoint",
        "cfg": 1.0,
        "sampler": "euler",
        "scheduler": "simple",
        "denoise_txt2img": 1.0,
        "resolution": "1024x1536",
        "vae": "flux2-vae",
        "negative": "weak at CFG 1",
        "notes": "Keep flux2-vae. Krea Unlocked LoRA does not work on Flux3.",
    },
}
SETTING_EXPLANATIONS = {
    "seed": "Starting noise. Same seed plus same settings reproduces the same image. Suite default is always 42 and editable.",
    "steps": "Denoising repetitions. Each step removes noise and refines the latent image. Turbo models are distilled for few steps; Raw/SFT models need many steps.",
    "cfg": "Prompt strength. Low CFG is natural but may ignore prompt parts. High CFG follows prompt harder but can burn colours and distort anatomy. Turbo models usually use CFG 1.",
    "sampler": "Algorithm that removes noise each step, for example euler, er_sde, dpmpp_2m or lcm.",
    "scheduler": "Distribution of noise removal across steps, for example simple, beta, karras or exponential.",
    "denoise": "How much of an input image may change. 1.0 is new text-to-image. 0.35 is refine while preserving pose. 0.85 is strong inpaint/fix.",
    "resolution": "Latent size before VAE decode. Larger resolution gives detail but costs VRAM/time and can break anatomy if outside model training range.",
    "batch_count": "How many separate images are rendered. This is not steps; batch 4 means four images, usually seed 42, 43, 44, 45 if variation is wanted.",
    "lora_strength": "How strongly a LoRA changes the base model. Too high can distort identity/anatomy; refine stages use reduced strength.",
    "encoder_vae_latent": "Text encoder, VAE and latent type must match the model family or the image becomes mush, black or wrong colours.",
}


def model_settings_plan():
    return {
        "default_seed": DEFAULT_SEED,
        "seed_rule": "Seed is always active and defaults to 42 in image, chain and video UI. User may change it manually; -1 random is not the default.",
        "explanations": SETTING_EXPLANATIONS,
        "profiles": MODEL_SETTING_PROFILES,
        "bench_rule": "Change one setting at a time with seed 42. Compare steps, CFG, sampler, scheduler, resolution and denoise separately per model family.",
    }


def final_upscale_plan():
    return {
        "input": "1024x1536 final chain image",
        "seed": 42,
        "dlss_super_resolution": {
            "usable_for_static_png": False,
            "reason": "DLSS SR is temporal game reconstruction and needs depth, motion vectors, jitter, exposure and frame history. A finished PNG has none of these buffers.",
        },
        "dlss_neural_rendering_ray_reconstruction": {
            "usable_for_static_png": False,
            "reason": "Neural rendering and ray reconstruction need game-engine buffers such as linear depth, motion vectors, specular motion and jitter. They are not a PNG filter.",
        },
        "amd_fsr": {
            "fsr1_spatial": "Possible as final sharpening/upscale because FSR1 uses one image and no motion vectors, but it cannot invent real skin/anatomy detail and is weaker than diffusion tile upscale.",
            "fsr2_3_4_temporal": "Not usable correctly on one static PNG because temporal FSR needs depth, motion vectors, jitter and history.",
        },
        "stacking_rule": "Do not stack DLSS plus super-resolution plus FSR. Each stage sharpens artifacts from the previous stage and creates halos, plastic skin and false detail.",
        "sequential_all_pipeline": [
            "1 native 1024x1536 seed 42",
            "2 fix anatomy/hands native",
            "3 MuScaler upscale to 1536x2304",
            "4 diffusion tile refine same 1536x2304 denoise 0.20-0.25",
            "5 Blueforcer DLSS5 1.5x Quality to 2304x3456",
            "6 downsample to 1536x2304 gamma-correct Lanczos3/mipmap area",
            "7 UpscaleImage Ultra HD Deep RRDB 2x to 3072x4608",
            "8 downsample to 2048x3072 gamma-correct Lanczos3/mipmap area",
            "9 HECer DLSS depth-guided 1.5x to 3072x4608 final",
            "10 optional export 2048x3072, keep every stage",
        ],
        "recommended_pipeline": [
            "Generate native 1024x1536 with seed 42.",
            "Fix anatomy/hands first at native resolution.",
            "Diffusion tile upscale or MuScaler to 1536x2304 with denoise 0.25-0.35 and preserve identity/pose/scene.",
            "Optional 2048x3072 only after 1.5x result is good.",
            "Optional mild ESRGAN/RealESRGAN or FSR1 EASU+RCAS sharpening at the very end with low strength.",
            "Save original, 1.5x and 2x separately for good/bad feedback comparison.",
        ],
        "nvidia_candidates": {
            "nis": "NVIDIA Image Scaling SDK, open-source spatial shader, not neural AI",
            "maxine_vfx_super_resolution": "real NVIDIA AI/TensorRT image/video frame upscaler, 1.33x/1.5x/2x/3x/4x, test after GPU lock",
            "rtx_video_super_resolution": "driver/browser video playback, not normal PNG API",
            "dlss_streamline": "game engine only with depth/motion/jitter",
            "upscaleimage": "browser-local UpscalerJS/TensorFlow.js ESRGAN-Slim WebGL up to 4x, private but weaker than MuScaler/DLSS5",
            "facefusion": "face manipulation/enhancer platform, optional face stage only, not general upscale",
            "comfyui_dlss5_enhancer": "Blueforcer community node pack drives real NVIDIA DLSS5 Neural Rendering NGX feature 18 via ReShade/RenoDX worker, RTX30/40/50, still images motion=auto, 1x/1.5x/1.724x/2x/3x, runtime about 467MB download/700MB disk, Windows only, verify feature18 log",
        },
        "unified_program": {
            "module": str(STACK.parent / "qwen4-stack/unified-image-pipeline.py"),
            "one_flow": "AI prompt builder, generation, anatomy/hand fix, MuScaler, tile, Blueforcer 1.5x, downsample, UpscaleImage 2x, downsample, HECer depth DLSS 1.5x, final preview, good/bad feedback, learning bundle",
            "ai_config_authority": "AI owns A-Z config from start to final resolution through UI/CLI/MCP/API; presets are versioned starting points and AI may replace them after idle experiment days Tuesday/Thursday/Sunday with seed-42 A/B evidence, rollback and Obsidian evidence",
            "learning_bundle": "manifest.json plus every intermediate stage image in learning-bundle.zip; idle vision AI receives rating, praise, criticism, prompt, tags, stage prompts, config and timings together",
        },
        "comfyui_dlss5_integration": {
            "direct_in_latent_sampler": False,
            "reason": "DLSS5 node receives decoded RGBA8 IMAGE frames plus motion vectors, not diffusion latent tensors. It cannot run inside KSampler denoising steps.",
            "same_graph_after_vae_decode": True,
            "graph": "KSampler -> VAEDecode -> MuScaler/Tile/UpscaleImage/Maxine/Downsample -> DLSS5 Enhance 1.5x -> SaveImage",
            "feedback_variant": "DLSS5 output -> VAEEncode -> tile refine denoise 0.12-0.18 -> VAEDecode -> optional DLSS5 1x; bench only because feedback can drift identity/anatomy",
            "alternatives_checked_2026_12_22": [
                "Blueforcer ComfyUI-DLSS5-Enhancer ReShade/RenoDX worker",
                "Strix-3D v15 VE_CLI bridge",
                "HECer Experimental DLSS Neural Rendering with Depth Anything guide",
                "RH DLSS5 in-process D3D12 bridge",
            ],
        },
        "bench": [
            "native 1024x1536",
            "NVIDIA Maxine VFX SuperRes 1.5x",
            "NVIDIA NIS 1.5x sharpen",
            "MuScaler 1.5x",
            "tile diffusion 1.5x denoise 0.25",
            "tile diffusion 1.5x denoise 0.35",
            "ESRGAN 2x",
            "FSR1 spatial sharpen",
            "tile diffusion plus mild final sharpen",
        ],
    }


def tag_package_plan(
    tags=None,
    characters=None,
    prompt="",
    selected_modules=None,
    deselected_modules=None,
    override_conflicts=False,
    country="",
    country_mix="",
    sliders=None,
    body=None,
    piercings=None,
    body_preset="",
    location="",
    lighting="",
    bdsm=False,
    bdsm_intensity=1,
):
    tags = [str(tag).strip() for tag in (tags or []) if str(tag).strip()]
    tag_set = {tag.lower() for tag in tags}
    packages = []
    module_map = {}
    for tag in tags:
        modules = _tag_modules(tag)
        packages.append(
            {
                "tag": tag,
                "module_ids": [module["id"] for module in modules],
                "single_module": len(modules) == 1,
                "prompt_add": TAG_RULES.get(tag.lower(), {}).get("prompt_add", tag),
            }
        )
        for module in modules:
            item = dict(module)
            item["checked"] = True
            item["reason"] = (
                f"Selected for tag '{tag}' with evidence {module['evidence']:.2f}."
            )
            item["best_package"] = True
            module_map[module["id"]] = item
    # Quality/pose foundations are included as optional modules, like VS optional components.
    for module in MODULE_CATALOG:
        if module["id"] not in module_map and any(
            tag in tag_set
            for tag in [
                "real skin",
                "amateur",
                "flash",
                "wet sheets",
                "hands spreading",
            ]
        ):
            if module["id"] in {"moss-realism-enhancer", "moss-casual-snapshot"}:
                item = dict(module)
                item["checked"] = False
                item["reason"] = "Optional quality module for this package."
                item["best_package"] = False
                module_map[module["id"]] = item
    country_info = country_plan(country, country_mix, characters)
    for module_id in country_info["exact_modules"]:
        module = next(
            (item for item in MODULE_CATALOG if item["id"] == module_id), None
        )
        if module and module_id not in module_map:
            item = dict(module)
            item["checked"] = True
            item["reason"] = (
                f"Exact country module for {country_info['country'] or country_info['mix']} from dropdown; stays active with character selection."
            )
            item["best_package"] = True
            module_map[module_id] = item
    slider_info = slider_plan(sliders)
    character_info = selected_character_modules(characters)
    body_info = body_creator_plan(body, piercings, body_preset)
    scene_info = scene_plan(location, lighting, bdsm, bdsm_intensity)
    if bdsm:
        for tag in scene_info["tags"]:
            if tag not in tag_set:
                packages.append(
                    {
                        "tag": tag,
                        "module_ids": ["moss-bruises"],
                        "single_module": True,
                        "prompt_add": tag,
                    }
                )
    for item in scene_info["modules"]:
        module_map.setdefault(item["id"], item)
    for item in character_info["modules"]:
        module_map.setdefault(item["id"], item)
    selected = set(selected_modules or [])
    deselected = set(deselected_modules or [])
    popups = []
    for module_id, item in module_map.items():
        if module_id in selected:
            item["checked"] = True
        if module_id in deselected:
            item["checked"] = False
            if item.get("best_package"):
                popups.append(
                    {
                        "type": "best_package_deselect",
                        "module": module_id,
                        "title": "Best results used the full package",
                        "body": f"'{module_id}' was part of the best measured package. The package stays selected; only this module is unchecked.",
                        "options": ["Keep unchecked", "Check again"],
                    }
                )
    conflicts = []
    for left, right, reason in TAG_CONFLICTS:
        if tag_set & left and tag_set & right:
            conflicts.append(
                {
                    "tags": sorted((tag_set & left) | (tag_set & right)),
                    "reason": reason,
                    "resolution": "keep_both_by_override"
                    if override_conflicts
                    else "uncheck_lower_evidence_modules",
                }
            )
            popups.append(
                {
                    "type": "conflict",
                    "title": "Conflicting modules",
                    "body": reason
                    + " The AI derived this from tag effects and bench evidence. You may override and keep both.",
                    "options": ["Use AI resolution", "Keep both anyway"],
                }
            )
            if not override_conflicts:
                for item in module_map.values():
                    if (
                        set(tag.lower() for tag in item["tags"]) & right
                        and item["evidence"] < 0.9
                    ):
                        item["checked"] = False
                        item["reason"] += (
                            " Auto-unchecked because it conflicts with a stronger selected effect."
                        )
    checked = [item for item in module_map.values() if item["checked"]]
    families = {item["family"] for item in checked}
    if "MOSS" in families and "Krea2" in families:
        stage_bases = [BASE_PROFILES[0], BASE_PROFILES[1]]
        chain = "pipe-mk"
    elif "Krea2" in families:
        stage_bases = [BASE_PROFILES[1]]
        chain = "noor-k9"
    else:
        stage_bases = [BASE_PROFILES[0]]
        chain = "ebony-m8"
    stages = []
    for index, base in enumerate(stage_bases, 1):
        stage_modules = [item for item in checked if item["family"] == base["family"]]
        stages.append(
            {
                "stage": index,
                "base": base,
                "modules": [
                    {
                        "id": item["id"],
                        "file": item["file"],
                        "strength": round(
                            item["strength"] * (1.0 if index == 1 else 0.85), 3
                        ),
                        "checked": True,
                        "required": item["required"],
                        "evidence": item["evidence"],
                    }
                    for item in stage_modules
                ],
            }
        )
    return {
        "layout": "visual_studio_installer",
        "left": {
            "workloads": packages,
            "selected_characters": characters or [],
            "prompt": prompt,
            "country": country_info,
            "sliders": slider_info,
            "characters": character_info,
            "body_creator": body_info,
            "prompt_add": ", ".join(
                [
                    item
                    for item in [
                        country_info["prompt_add"],
                        slider_info["prompt_add"],
                        character_info["prompt_add"],
                        body_info["prompt_add"],
                        scene_info["prompt_add"],
                    ]
                    + [AGE_PROMPTS[tag] for tag in tag_set if tag in AGE_PROMPTS]
                    if item
                ]
            ),
        },
        "right": {
            "title": "Installation details",
            "included": [item for item in module_map.values() if item["checked"]],
            "optional": [item for item in module_map.values() if not item["checked"]],
        },
        "chain": chain,
        "stages": stages,
        "conflicts": conflicts,
        "popups": popups,
        "override_conflicts": bool(override_conflicts),
        "interaction_graph": interaction_graph(tags, [item["id"] for item in checked]),
        "indirect_support": indirect_support(tags),
        "country": country_info,
        "sliders": slider_info,
        "characters": character_info,
        "body_creator": body_info,
        "scene": scene_info,
        "prompt_story": prompt_story_plan(
            tags, prompt, country, country_mix, characters, location, lighting, bdsm
        ),
        "stage_prompts": stage_prompt_plan(
            tags,
            prompt,
            country,
            country_mix,
            characters,
            location,
            lighting,
            bdsm,
            stages,
        ),
        "execution": "config only; generation is a separate GPU action",
    }


TAG_DIMENSIONS = {
    "innie": "anatomy",
    "meaty labia": "anatomy",
    "big labia": "anatomy",
    "closed labia": "genital_state",
    "large mons pubis": "anatomy",
    "phat pussy": "anatomy",
    "detailed vulva": "quality",
    "open pussy": "genital_state",
    "spread pussy": "genital_state",
    "thick thighs": "anatomy",
    "petite frame": "anatomy",
    "tiny": "anatomy",
    "thick": "anatomy",
    "areola": "anatomy",
    "stubble": "anatomy",
    "gape vag": "genital_state",
    "vag spread": "genital_state",
    "gape ass": "genital_state",
    "gape both": "genital_state",
    "open anus": "genital_state",
    "loose": "genital_state",
    "wet": "genital_state",
    "squirt": "genital_state",
    "hands spreading": "pose_action",
    "masturbation": "pose_action",
    "fingering": "pose_action",
    "legs spread wide": "pose_action",
    "lying on back": "pose_action",
    "lying on side": "pose_action",
    "kneeling": "pose_action",
    "standing": "pose_action",
    "sitting on bed": "pose_action",
    "real skin": "quality",
    "freckles": "quality",
    "visible pores": "quality",
    "natural skin texture": "quality",
    "detail enhancer": "quality",
    "realism enhancer": "quality",
    "flash": "lighting",
    "harsh flash": "lighting",
    "natural light": "lighting",
    "soft light": "lighting",
    "golden hour": "lighting",
    "window light": "lighting",
    "closeup": "framing",
    "full body": "framing",
    "completely nude": "clothing_state",
    "lingerie": "clothing_state",
    "stockings": "clothing_state",
    "towel": "clothing_state",
}
DIMENSION_ORDER = {
    "anatomy": 1,
    "clothing_state": 2,
    "pose_action": 3,
    "genital_state": 4,
    "scene": 5,
    "lighting": 6,
    "framing": 7,
    "quality": 8,
    "custom": 9,
}
SEQUENTIAL_SYNERGIES = [
    {
        "first": "innie",
        "then": ["gape vag", "vag spread", "loose", "closed labia"],
        "relation": "sequential_synergy",
        "reason": "Innie defines anatomy first; open, spread, gape or closed defines the later genital state. Innie can be open or closed.",
    },
    {
        "first": "meaty labia",
        "then": ["gape vag", "vag spread", "loose", "closed labia"],
        "relation": "sequential_synergy",
        "reason": "Meaty labia defines anatomy first; open, spread, gape or closed defines the later genital state. Meaty labia can be open or closed.",
    },
    {
        "first": "big labia",
        "then": ["gape vag", "vag spread", "loose", "closed labia"],
        "relation": "sequential_synergy",
        "reason": "Big labia defines anatomy first; open, spread, gape or closed defines the later genital state. Big labia can be open or closed.",
    },
]


def tag_dimension(tag):
    return TAG_DIMENSIONS.get(
        str(tag).lower(),
        TAG_CATALOG_BY_LABEL.get(str(tag).lower(), {}).get("category", "custom"),
    )


INDIRECT_SUPPORT = {
    "large mons pubis": [
        "thick",
        "phat pussy",
        "detailed vulva",
        "stubble",
        "thick thighs",
    ],
    "open pussy": ["hands spreading", "vag spread", "gape vag", "detailed vulva"],
    "spread pussy": ["hands spreading", "vag spread", "open pussy"],
    "thick thighs": ["thick", "large mons pubis", "phat pussy"],
    "amateur": [
        "snapshot",
        "candid",
        "smartphone photo",
        "flash",
        "amateur expression",
    ],
    "wet sheets": ["wet", "damp patch", "squirt"],
    "real skin": ["freckles", "visible pores", "skin detail", "bruises"],
    "teen": [
        "dental braces",
        "colored hair",
        "nose piercing",
        "cute",
        "natural makeup",
        "petite frame",
    ],
    "college teen": [
        "colored hair",
        "pink blue hair",
        "nose piercing",
        "dental braces",
        "e-girl",
        "alt girl",
    ],
}


def indirect_support(tags=None):
    return {tag: INDIRECT_SUPPORT.get(str(tag).lower(), []) for tag in (tags or [])}


def interaction_graph(tags=None, modules=None):
    tags = [str(tag) for tag in (tags or [])]
    ordered_tags = sorted(
        tags, key=lambda tag: DIMENSION_ORDER.get(tag_dimension(tag), 9)
    )
    synergies = []
    tag_set = {tag.lower() for tag in tags}
    for rule in SEQUENTIAL_SYNERGIES:
        if rule["first"] in tag_set and tag_set & set(rule["then"]):
            synergies.append(rule)
    module_items = [
        module for module in MODULE_CATALOG if not modules or module["id"] in modules
    ]
    pairs = []
    for i, left in enumerate(module_items):
        for right in module_items[i + 1 :]:
            shared = sorted(set(left["tags"]) & set(right["tags"]))
            relation = "same_effect_candidate" if shared else "unknown_pairwise"
            if left["family"] != right["family"]:
                relation = "cross_base_sequence_candidate"
            pairs.append(
                {
                    "left": left["id"],
                    "right": right["id"],
                    "shared_tags": shared,
                    "relation": relation,
                    "order": [left["id"], right["id"]],
                    "evidence": "unknown_until_idle_test",
                    "publisher_check_required": True,
                }
            )
    return {
        "ordered_tags": [
            {
                "tag": tag,
                "dimension": tag_dimension(tag),
                "order": DIMENSION_ORDER.get(tag_dimension(tag), 9),
            }
            for tag in ordered_tags
        ],
        "sequential_synergies": synergies,
        "module_pairs": pairs,
        "rule": "Only simultaneous values in the same dimension can conflict. Anatomy before pose/action before genital state is sequential, not contradictory.",
    }


CONTINUE_WORK_DISCOVERY_CACHE = {}


def obsidian_interaction_discovery(root=None, limit=500):
    root_path = Path(
        root or (str(Path.home()) + "\\Obsidian\\QwenArchiv\\Knowledge\\Models")
    )
    _cache_key = ("interaction", str(root_path), int(limit))
    if _cache_key in CONTINUE_WORK_DISCOVERY_CACHE:
        return copy.deepcopy(CONTINUE_WORK_DISCOVERY_CACHE[_cache_key])
    notes = []
    keywords = [
        "incompatible",
        "conflict",
        "do not combine",
        "not compatible",
        "fix",
        "workaround",
        "recommended order",
        "load order",
        "strength",
        "known issue",
        "error",
        "artifact",
    ]
    if root_path.exists():
        for path in sorted(root_path.rglob("*.md"))[:limit]:
            text = path.read_text(encoding="utf-8", errors="ignore")[:20000]
            hits = []
            for line in text.splitlines():
                low = line.lower()
                if any(word in low for word in keywords) and len(line.strip()) > 3:
                    hits.append(line.strip()[:500])
            if hits:
                notes.append(
                    {
                        "note": str(path),
                        "name": path.stem,
                        "publisher_or_known_notes": hits[:30],
                    }
                )
    _result = {
        "root": str(root_path),
        "exists": root_path.exists(),
        "notes": notes,
        "rule": "Publisher documentation is checked before idle tests; known incompatibilities, fixes and recommended order override generic assumptions.",
    }
    CONTINUE_WORK_DISCOVERY_CACHE[_cache_key] = copy.deepcopy(_result)
    return _result


def interaction_record_plan(left, right, relation, evidence, order=None, fix=""):
    return {
        "left": left,
        "right": right,
        "relation": relation,
        "evidence": evidence,
        "order": order or [left, right],
        "fix": fix,
        "obsidian_path": rf"%USERPROFILE%\Obsidian\QwenArchiv\Knowledge\Models\Interactions\{left}--{right}.md",
        "frontmatter": {
            "left": left,
            "right": right,
            "relation": relation,
            "evidence": evidence,
            "order": order or [left, right],
            "fix": fix,
        },
        "execution": "write only after explicit confirmation or approved idle-learning schedule",
    }


def obsidian_tag_discovery(root=None, limit=500):
    _character_discovery = (
        obsidian_character_discovery(root, limit)
        if "obsidian_character_discovery" in globals()
        else {}
    )
    _slider_discovery = (
        obsidian_slider_discovery(root, limit)
        if "obsidian_slider_discovery" in globals()
        else {}
    )
    root_path = Path(
        root or (str(Path.home()) + "\\Obsidian\\QwenArchiv\\Knowledge\\Models")
    )
    known = {item["label"].lower() for item in TAG_CATALOG}
    discovered_tags = {}
    modules = []
    if root_path.exists():
        for path in sorted(root_path.rglob("*.md"))[:limit]:
            text = path.read_text(encoding="utf-8", errors="ignore")[:20000]
            fields = {}
            for line in text.splitlines():
                if ":" in line and len(line) < 300:
                    key, value = line.split(":", 1)
                    fields[key.strip().lower()] = value.strip().strip("[]'\"")
            raw_tags = (
                fields.get("tags") or fields.get("tag") or fields.get("trigger") or ""
            )
            tags = [
                item.strip().strip("'\"")
                for item in raw_tags.replace(";", ",").split(",")
                if item.strip()
            ]
            if tags or fields.get("base") or fields.get("type"):
                modules.append(
                    {
                        "note": str(path),
                        "name": path.stem,
                        "base": fields.get("base", ""),
                        "type": fields.get("type", ""),
                        "tags": tags,
                        "trigger": fields.get("trigger", ""),
                    }
                )
            for tag in tags:
                if tag.lower() not in known:
                    discovered_tags.setdefault(
                        tag.lower(),
                        {
                            "label": tag,
                            "category": "obsidian",
                            "chain": "ebony-m8",
                            "prompt_add": tag,
                            "source": str(path),
                        },
                    )
    return {
        "root": str(root_path),
        "exists": root_path.exists(),
        "new_tags": sorted(
            discovered_tags.values(), key=lambda item: item["label"].lower()
        ),
        "modules": modules,
        "rule": "New Obsidian model/LoRA/checkpoint notes create candidate tags and modules; bench evidence decides checked defaults.",
        "characters": _character_discovery,
        "sliders": _slider_discovery,
    }


TAG_MEMORY_PATH = STACK / "tag-chain-memory.json"


def tag_chain_memory_read():
    if not TAG_MEMORY_PATH.exists():
        return {"path": str(TAG_MEMORY_PATH), "presets": {}}
    return {
        "path": str(TAG_MEMORY_PATH),
        "presets": json.loads(TAG_MEMORY_PATH.read_text(encoding="utf-8")),
    }


def tag_chain_result_record(tags, modules, score, image="", confirm=False):
    if confirm is not True:
        raise PermissionError(
            "Recording a learned tag-chain preset requires explicit confirmation."
        )
    data = tag_chain_memory_read()["presets"]
    key = "+".join(sorted(str(tag).lower() for tag in tags))
    previous = data.get(key, {})
    if float(score) >= float(previous.get("score", -1)):
        data[key] = {
            "tags": tags,
            "modules": modules,
            "score": float(score),
            "image": image,
            "promoted": float(score) >= 0.8,
        }
        TAG_MEMORY_PATH.write_text(
            json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8"
        )
    audit_action("tags.memory.record", "ok", "core")
    return {
        "key": key,
        "preset": data.get(key),
        "promoted": bool(data.get(key, {}).get("promoted")),
    }


TAG_TEST_REQUIREMENTS = {
    "gape vag": "legs spread wide, both hands spreading her pussy open, clearly visible open vaginal opening, well-perfused pink-red inner labia and vaginal mucosa, moist and glistening under flash, fleshy but not swollen, not pale, not flat",
    "vag spread": "both hands spreading her pussy open with five fingers on each hand, clearly visible spread labia and vaginal opening",
    "gape ass": "pose clearly showing her anus, clearly visible open anus, natural anatomy, no distortion",
    "gape both": "pose clearly showing both anus and pussy, both openings clearly visible and open, natural anatomy",
    "open anus": "clearly visible open anus, natural anatomy, no distortion",
    "innie": "innie anatomy, labia tucked in, anatomy type only; open or closed state is specified separately",
    "meaty labia": "meaty labia anatomy, fleshy labia, anatomy type only; open or closed state is specified separately",
    "big labia": "big labia anatomy, large labia, anatomy type only; open or closed state is specified separately",
    "closed labia": "labia closed, no open vaginal opening, closed genital state",
    "wet": "visibly wet and glistening skin and genitals, moist shine under flash, wet sheets",
    "squirt": "visible squirting fluid arc, wet sheets, aroused genitals, natural amateur expression",
    "damp patch": "clearly visible damp patch on the sheets under her, wet fabric shine",
    "hands spreading": "both hands spreading her pussy open, five fingers on each hand, head and both hands fully in frame",
    "masturbation": "one hand clearly masturbating, fingers in correct position, five fingers, natural anatomy",
    "fingering": "fingers clearly inserted, correct hand anatomy, five fingers on each hand",
    "real skin": "detailed natural skin, visible pores, freckles, no plastic skin, no airbrushed skin",
    "freckles": "clearly visible natural freckles on face and body, detailed natural skin",
    "flash": "harsh direct phone flash, amateur phone photo, hard shadows, natural amateur look",
    "amateur": "natural amateur phone photo, unposed amateur expression, not professional, not studio photography",
    "wet sheets": "bed with clearly wet sheets, visible wet patches and fabric shine",
    "completely nude": "completely nude, no clothing, no shirt, no towel, no underwear",
    "cameltoe": "tight clothing clearly showing cameltoe, natural anatomy, no nudity",
    "thick thighs": "thick thighs, petite frame, natural body proportions",
    "stubble": "visible pubic stubble, natural skin texture",
}


def tag_test_prompt(tag, difficulty="standard"):
    tag = str(tag).strip()
    requirement = TAG_TEST_REQUIREMENTS.get(
        tag.lower(), TAG_RULES.get(tag.lower(), {}).get("prompt_add", tag)
    )
    base = "Photorealistic amateur phone photo, harsh direct phone flash, natural amateur look. One single 18-year-old adult Middle Eastern woman, petite frame, thick thighs, long black hair"
    if difficulty == "easy":
        framing = "centered composition, feature clearly visible, head and both hands fully in frame, sharp focus"
    elif difficulty == "hard":
        framing = "natural unposed composition, feature must remain clearly visible despite amateur angle, head and both hands fully in frame, sharp focus"
    else:
        framing = "lying on her back in bed, looking at camera, natural amateur facial expression, focused on the act, head and both hands fully in frame, sharp focus"
    return {
        "tag": tag,
        "difficulty": difficulty,
        "feature_requirement": requirement,
        "positive": f"{base}, {requirement}, {framing}, detailed natural skin, freckles, visible pores.",
        "negative": "blurry, deformed anatomy, extra fingers, missing fingers, fused fingers, distorted hands, distorted feet, extra limbs, missing limbs, second person, man, male, cropped head, cropped hands, plastic skin, cartoon, CGI, watermark, text",
        "seed": 42,
        "comparison_rule": "Baseline, single LoRAs, pairs, triples and cross-base chains for this tag use exactly this prompt and seed 42. If the prompt changes, rerun every compared variant for this tag.",
    }


def tag_learning_plan(tags=None, schedule="idle_or_scheduled_days"):
    tags = tags or ["gape vag", "vag spread", "wet", "real skin"]
    candidates = []
    for tag in tags:
        modules = _tag_modules(tag)
        candidates.append(
            {
                "tag": tag,
                "test_prompts": [
                    tag_test_prompt(tag, level)
                    for level in ["easy", "standard", "hard"]
                ],
                "single_modules": [module["id"] for module in modules],
                "pairs": [
                    [modules[i]["id"], modules[j]["id"]]
                    for i in range(len(modules))
                    for j in range(i + 1, len(modules))
                ],
                "triples": [[module["id"] for module in modules[:3]]]
                if len(modules) >= 3
                else [],
            }
        )
    return {
        "schedule": schedule,
        "gpu_lock_rule": "Run only when GPU lock is inactive and no quantization, generation, training, archive or bench process is open.",
        "seed": 42,
        "method": [
            "Build a feature-specific prompt that explicitly demands the tested tag; never use one generic prompt for every feature",
            "Baseline chain with that exact prompt and seed 42",
            "One LoRA at a time",
            "Pairs and triples for the same tag",
            "Cross-base MOSS then Krea refine",
            "Image analysis for tag satisfaction, pose, hands, anatomy, skin, wet sheets and artifacts",
            "Record every pairwise interaction as improves, worsens, neutral, incompatible, sequential_synergy or unknown in Obsidian with order, weights, fix and evidence",
            "Promote only if score beats baseline and reaches 0.80",
        ],
        "candidates": candidates,
        "interaction_matrix": interaction_graph(tags)["module_pairs"],
        "publisher_documentation": obsidian_interaction_discovery(),
        "memory": str(TAG_MEMORY_PATH),
        "execution": "plan only until runtime acceptance and explicit schedule approval",
    }


SLIDER_INVENTORY = {
    "installed_core": [
        {
            "axis": "breast_size",
            "family": "Krea2",
            "file": "BreastSlider-KREA2-v2.safetensors",
            "mb": 15.95,
        },
        {
            "axis": "breast_size",
            "family": "MOSS",
            "file": "Moss-BreastSlider-v2.safetensors",
            "mb": 3.55,
        },
        {
            "axis": "butt_size",
            "family": "MOSS",
            "file": "Moss-AssSlider-v1.safetensors",
            "mb": 10.65,
        },
        {
            "axis": "areola_size",
            "family": "MOSS",
            "file": "Moss-AreolaSlider-v1.safetensors",
            "mb": 13.02,
        },
        {
            "axis": "age",
            "family": "MOSS",
            "file": "MOSS_age_slider.safetensors",
            "mb": 6.25,
        },
        {
            "axis": "weight",
            "family": "MOSS",
            "file": "weight_slider_moss_v5_100.safetensors",
            "mb": 18.20,
        },
        {
            "axis": "weight",
            "family": "Krea2",
            "file": "WeightSlider-KREA2_v2.safetensors",
            "mb": 7.20,
        },
        {
            "axis": "wetness",
            "family": "MOSS",
            "file": "Moss-WetnessSlider-v1.safetensors",
            "mb": 6.21,
        },
        {
            "axis": "amateur",
            "family": "MOSS",
            "file": "Moss-AmateurSlider-v1.safetensors",
            "mb": 9.13,
        },
        {
            "axis": "amateur",
            "family": "Krea2",
            "file": "AmateurSlider-KREA2_v1.safetensors",
            "mb": 6.70,
        },
        {
            "axis": "realism",
            "family": "Krea2",
            "file": "RealismSlider-v1.safetensors",
            "mb": 6.72,
        },
        {
            "axis": "detail",
            "family": "MOSS",
            "file": "detail_slider_moss_v1_000000750.safetensors",
            "mb": 72.61,
        },
        {
            "axis": "detail",
            "family": "Krea2",
            "file": "DetailSlider-V1.safetensors",
            "mb": 5.62,
        },
        {
            "axis": "warm_light",
            "family": "Krea2",
            "file": "WarmLightSlider-KREA2_v1.safetensors",
            "mb": 7.20,
        },
    ],
    "installed_video": [
        {
            "axis": "breast_size",
            "family": "Wan2.2",
            "file": "Wan2.2_breast_slider_v2_low_noise.safetensors",
        },
        {
            "axis": "butt_size",
            "family": "Wan2.2",
            "file": "wan2.2_ass_slider_v1_low_noise.safetensors",
        },
        {
            "axis": "weight",
            "family": "Wan2.2",
            "file": "Wan2.2_skinny_fat_slider_v1_low_noise.safetensors",
        },
        {
            "axis": "muscle",
            "family": "Wan2.2",
            "file": "Wan2.2_muscle_slider_v1_high_noise.safetensors",
        },
    ],
    "installed_deleted_tree": [
        {
            "axis": "breast_size",
            "family": "Z-Image",
            "file": "Z-Breast-Slider.safetensors",
        },
        {"axis": "weight", "family": "Z-Image", "file": "Z-Fat-Slider.safetensors"},
        {"axis": "hips", "family": "Z-Image", "file": "Z-Hip-Slider.safetensors"},
        {
            "axis": "muscle",
            "family": "Z-Image",
            "file": "Z-Muscle-Slider-V2.safetensors",
        },
        {"axis": "detail", "family": "Z-Image", "file": "Z-Detail-Slider.safetensors"},
        {"axis": "light", "family": "Z-Image", "file": "Z-Light-Slider.safetensors"},
        {"axis": "mood", "family": "Z-Image", "file": "Z-Mood-Slider.safetensors"},
        {
            "axis": "realism",
            "family": "MMH3",
            "file": "MMH3-RealismSlider-V1.safetensors",
        },
    ],
    "obsidian_without_installed_file": [
        {"name": "Boringness Be Gone Realistic slider for KREA 2", "id": 3015081},
        {"name": "Photorealism Slider MOSS", "id": 3075544},
        {"name": "MMH3 Detail Slider", "id": 2929154},
        {"name": "Klein 9B Detail Slider", "id": 2438659},
    ],
    "download_candidates": [
        {
            "axis": "muscle",
            "family": "Krea2",
            "name": "Muscle Definition Slider - Krea 2",
            "id": 2925605,
            "range": "-3..+3",
            "url": "https://civitai.com/models/2925605/muscle-definition-slider-krea-2",
        },
        {
            "axis": "muscle",
            "family": "Krea2",
            "name": "Krea 2 Muscle Slider",
            "id": 3068088,
            "range": "-2..+2",
            "url": "https://civitai.com/models/3068088/krea-2-muscle-slider",
        },
        {
            "axis": "hips",
            "family": "Krea2",
            "name": "MS_Hips_Slider_KR2",
            "id": 3041815,
            "range": "-1..6",
            "url": "https://civitai.com/models/3041815/mshipssliderkr2",
        },
        {
            "axis": "butt_thighs",
            "family": "Krea2",
            "name": "Ass and Thighs Slider Krea-2 v2 ass only",
            "id": 2554616,
            "range": "-4..6",
            "url": "https://civitai.com/models/2554616/ass-and-thighs-slider-krea-2-zit",
        },
        {
            "axis": "hips",
            "family": "Krea2/MOSS",
            "name": "Hips slider",
            "id": 2546450,
            "range": "0..2+",
            "url": "https://civitai.com/models/2546450/hips-slider",
        },
        {
            "axis": "hip_waist_ratio",
            "family": "Krea2",
            "name": "super hip-waist Krea2 Slider",
            "id": 738727,
            "range": "0.2..1",
            "url": "https://civitai.com/models/738727/super-hip-waist",
        },
        {
            "axis": "breast_size",
            "family": "MOSS",
            "name": "MOSS Image Breast Size Slider",
            "id": 3072770,
            "range": "-2..+2",
            "url": "https://civitai.com/models/3072770/moss-image-breast-size-slider",
        },
        {
            "axis": "breast_size",
            "family": "MOSS",
            "name": "Breast Size Slider MOSS",
            "id": 3060303,
            "range": "negative..positive",
            "url": "https://civitai.com/models/3060303/breast-size-slider",
        },
        {
            "axis": "breast_size",
            "family": "MOSS",
            "name": "Bust Size Slider Extreme-Realistic MOSS",
            "id": 3060962,
            "range": "-6..6",
            "url": "https://civitai.com/models/3060962/bust-size-slider-extreme-realistic-moss",
        },
        {
            "axis": "weight",
            "family": "MOSS",
            "name": "MOSS Image Weight Slider",
            "id": 3070744,
            "range": "-1..+2",
            "url": "https://civitai.com/models/3070744/moss-image-weight-slider",
        },
        {
            "axis": "weight",
            "family": "MOSS",
            "name": "Weight Slider MOSS",
            "id": 3085449,
            "range": "-2..+2",
            "url": "https://civitai.com/models/3085449/weight-slider",
        },
        {
            "axis": "butt_size",
            "family": "MOSS",
            "name": "Ass/booty slider Moss-image",
            "id": 2524206,
            "range": "-2..2+",
            "url": "https://civitai.com/models/2524206/assbooty-slider-flat-greater-huge-ass",
        },
        {
            "axis": "butt_size",
            "family": "MOSS",
            "name": "Ass SLIDER v4 MOSS",
            "id": 3057785,
            "range": "prompt controlled",
            "url": "https://civitai.com/models/3057785/ass-slider",
        },
        {
            "axis": "age",
            "family": "MOSS",
            "name": "Moss base age slider",
            "id": 3008912,
            "range": "-1..1",
            "url": "https://civitai.com/models/3008912/moss-base-age-slider",
        },
        {
            "axis": "age",
            "family": "SDXL",
            "name": "ChronoShift XL Adult Age Slider",
            "id": 2888992,
            "range": "-1..+1 normal",
            "url": "https://internal.civitai.com/models/2888992/chronoshift-xl-adult-age-slider-younger-older",
        },
    ],
    "cross_base_chains": {
        "breast_size": [
            "Moss-BreastSlider-v2 on Jib-MOSS",
            "BreastSlider-KREA2-v2 on Moody-Krea refine",
            "Wan2.2 breast slider for video",
        ],
        "weight": [
            "weight_slider_moss_v5_100 on Jib-MOSS",
            "WeightSlider-KREA2_v2 on Moody-Krea refine",
            "Wan2.2 skinny-fat slider for video",
        ],
        "butt_size": [
            "Moss-AssSlider-v1 on Jib-MOSS",
            "Ass and Thighs Slider candidate on Krea refine",
            "Wan2.2 ass slider for video",
        ],
        "age": [
            "MOSS_age_slider on Jib-MOSS",
            "age prompt plus Noor/MILF/granny tags on Krea",
            "ChronoShift XL candidate on SDXL",
        ],
        "amateur": [
            "Moss-AmateurSlider-v1 plus Casual Snapshot/PureLens",
            "AmateurSlider-KREA2_v1 plus Realistic Snapshot reduced",
        ],
        "realism_detail": [
            "MOSS detail slider plus Realism Enhancer",
            "Krea DetailSlider plus RealismSlider plus Seedra Skin",
        ],
        "wetness": [
            "Moss-WetnessSlider-v1 plus wet/damp/squirt prompt separation",
            "Krea Wet Pussy plus Damp Patch refine",
        ],
        "hips_waist": [
            "Thick MOSS plus hips candidate",
            "super hip-waist or MS hips candidate on Krea refine",
        ],
        "muscle": [
            "Wan muscle video",
            "Krea muscle definition candidate",
            "prompt plus Thick/athletic preset on MOSS",
        ],
    },
    "rule": "One Suite slider drives every compatible base in sequence; first base establishes pose/body, refine base repeats the same axis at reduced strength, prompt wording stays identical in meaning. Never load a slider LoRA on an incompatible base.",
}

# name: category, implementation, low, middle, high
ATTRIBUTE_DICTIONARY = {
    "height": (
        "body",
        "morph+prompt",
        "very short petite adult height",
        "average adult height",
        "very tall long-legged adult height",
    ),
    "weight": (
        "body",
        "morph+slider+prompt",
        "very slim light body",
        "balanced natural weight",
        "very heavy full body",
    ),
    "muscle": (
        "body",
        "morph+slider+prompt",
        "soft body with no visible muscle",
        "light natural muscle tone",
        "very muscular defined body",
    ),
    "body_fat_distribution": (
        "body",
        "morph+prompt",
        "fat concentrated nowhere, lean silhouette",
        "even natural fat distribution",
        "fat concentrated in hips thighs butt and belly",
    ),
    "shoulder_width": (
        "body",
        "morph+prompt",
        "very narrow shoulders",
        "natural shoulder width",
        "very broad shoulders",
    ),
    "neck_length": (
        "body",
        "morph+prompt",
        "short neck",
        "natural neck length",
        "long elegant neck",
    ),
    "torso_length": (
        "body",
        "morph+prompt",
        "short torso",
        "balanced torso length",
        "long torso",
    ),
    "leg_length": (
        "body",
        "morph+prompt",
        "short legs",
        "balanced leg length",
        "very long legs",
    ),
    "arm_length": (
        "body",
        "morph+prompt",
        "short arms",
        "balanced arm length",
        "long arms",
    ),
    "waist": (
        "body",
        "morph+slider+prompt",
        "very narrow waist",
        "natural waist",
        "very wide waist",
    ),
    "hips": (
        "body",
        "morph+slider+prompt",
        "very narrow hips",
        "natural hips",
        "very wide hips",
    ),
    "hip_waist_ratio": (
        "body",
        "morph+slider+prompt",
        "straight waist-hip line",
        "natural hourglass ratio",
        "extreme hourglass hip-waist ratio",
    ),
    "belly": (
        "body",
        "morph+prompt",
        "flat firm belly",
        "soft natural belly",
        "large round belly",
    ),
    "belly_shape": (
        "body",
        "morph+prompt",
        "flat lower abdomen",
        "soft lower belly curve",
        "pronounced hanging belly fold",
    ),
    "back_curve": (
        "body",
        "morph+prompt",
        "straight back",
        "natural spinal curve",
        "strong arched back",
    ),
    "posture": (
        "body",
        "morph+prompt",
        "slouched relaxed posture",
        "upright natural posture",
        "confident arched model posture",
    ),
    "breast_size": (
        "breasts",
        "morph+slider+prompt",
        "completely flat chest",
        "medium natural breasts",
        "gigantic exaggerated breasts",
    ),
    "breast_shape": (
        "breasts",
        "morph+prompt",
        "flat shallow breast shape",
        "round natural breast shape",
        "heavy teardrop breast shape",
    ),
    "breast_firmness": (
        "breasts",
        "morph+prompt",
        "very sagging soft breasts",
        "natural firmness",
        "very firm lifted breasts",
    ),
    "breast_spacing": (
        "breasts",
        "morph+prompt",
        "wide-set breasts",
        "natural breast spacing",
        "close cleavage breasts",
    ),
    "breast_asymmetry": (
        "breasts",
        "morph+prompt",
        "perfectly symmetrical breasts",
        "slight natural asymmetry",
        "clearly asymmetrical breasts",
    ),
    "areola_size": (
        "breasts",
        "morph+slider+prompt",
        "tiny areolae",
        "natural areolae",
        "very large areolae",
    ),
    "areola_puffy": (
        "breasts",
        "morph+prompt",
        "flat areolae",
        "slightly raised areolae",
        "very puffy areolae",
    ),
    "nipple_size": (
        "breasts",
        "morph+prompt",
        "tiny nipples",
        "natural nipples",
        "large prominent nipples",
    ),
    "nipple_inverted": (
        "breasts",
        "morph+prompt",
        "inverted nipples",
        "flat nipples",
        "erect protruding nipples",
    ),
    "butt_size": (
        "butt",
        "morph+slider+prompt",
        "flat small butt",
        "natural round butt",
        "huge exaggerated butt",
    ),
    "butt_shape": (
        "butt",
        "morph+prompt",
        "flat square butt",
        "round natural butt",
        "heart-shaped shelf butt",
    ),
    "butt_firmness": (
        "butt",
        "morph+prompt",
        "soft sagging butt",
        "natural firm butt",
        "very firm lifted butt",
    ),
    "thighs": (
        "legs",
        "morph+prompt",
        "very slim thighs",
        "natural thighs",
        "very thick thighs",
    ),
    "calves": (
        "legs",
        "morph+prompt",
        "very slim calves",
        "natural calves",
        "large muscular calves",
    ),
    "ankles": (
        "legs",
        "morph+prompt",
        "very slim ankles",
        "natural ankles",
        "thick ankles",
    ),
    "feet_size": ("legs", "morph+prompt", "small feet", "natural feet", "large feet"),
    "hands_size": (
        "body",
        "morph+prompt",
        "small delicate hands",
        "natural hands",
        "large hands",
    ),
    "mons_pubis": (
        "anatomy",
        "morph+prompt",
        "flat mons pubis",
        "natural mons pubis",
        "large prominent mons pubis",
    ),
    "labia_type": (
        "anatomy",
        "morph+prompt",
        "closed innie labia",
        "natural labia",
        "large outie meaty labia",
    ),
    "labia_length": (
        "anatomy",
        "morph+prompt",
        "very short labia",
        "natural labia length",
        "very long labia",
    ),
    "labia_asymmetry": (
        "anatomy",
        "morph+prompt",
        "symmetrical labia",
        "slight natural labia asymmetry",
        "clearly asymmetrical labia",
    ),
    "clit_size": (
        "anatomy",
        "morph+prompt",
        "small hidden clitoris",
        "natural visible clitoris",
        "large prominent clitoris",
    ),
    "tight_loose": (
        "anatomy",
        "morph+slider+prompt",
        "very tight closed anatomy",
        "natural anatomy",
        "loose open anatomy",
    ),
    "genital_color": (
        "anatomy",
        "material+prompt",
        "pale pink genitals",
        "natural pink genitals",
        "deep red aroused genitals",
    ),
    "wetness": (
        "material",
        "material+slider+prompt",
        "dry skin and genitals",
        "moist glistening genitals",
        "soaking wet genitals and thighs",
    ),
    "skin_tone": (
        "skin",
        "material+prompt",
        "very pale skin",
        "warm olive skin",
        "very deep dark skin",
    ),
    "skin_undertone": (
        "skin",
        "material+prompt",
        "cool pink undertone",
        "neutral undertone",
        "warm golden undertone",
    ),
    "skin_texture": (
        "skin",
        "material+prompt",
        "smooth plastic-like skin",
        "natural pores and fine texture",
        "rough detailed skin texture",
    ),
    "skin_gloss": (
        "skin",
        "material+prompt",
        "matte dry skin",
        "natural skin sheen",
        "oily glossy wet skin",
    ),
    "skin_roughness": (
        "skin",
        "material+prompt",
        "very smooth skin surface",
        "natural skin roughness",
        "coarse rough skin surface",
    ),
    "freckles": (
        "skin",
        "texture+prompt",
        "no freckles",
        "light freckles",
        "dense freckles",
    ),
    "moles": ("skin", "texture+prompt", "no moles", "few beauty marks", "many moles"),
    "scars": (
        "skin",
        "texture+prompt",
        "no scars",
        "small faint scars",
        "many visible scars",
    ),
    "stretch_marks": (
        "skin",
        "texture+prompt",
        "no stretch marks",
        "faint stretch marks",
        "strong stretch marks",
    ),
    "cellulite": (
        "skin",
        "texture+morph+prompt",
        "no cellulite",
        "light cellulite",
        "strong cellulite",
    ),
    "tan_lines": (
        "skin",
        "texture+prompt",
        "no tan lines",
        "faint bikini tan lines",
        "strong pale bikini tan lines",
    ),
    "tattoos": (
        "skin",
        "texture+prompt",
        "no tattoos",
        "small discreet tattoos",
        "large full-body tattoos",
    ),
    "body_hair_amount": (
        "hair",
        "texture+cards+prompt",
        "completely smooth body",
        "natural amateur body hair",
        "full unshaved body hair",
    ),
    "face_shape": (
        "face",
        "morph+prompt",
        "round soft face",
        "oval natural face",
        "long angular face",
    ),
    "jaw": (
        "face",
        "morph+prompt",
        "soft narrow jaw",
        "natural jawline",
        "strong square jaw",
    ),
    "cheekbones": (
        "face",
        "morph+prompt",
        "flat cheeks",
        "natural cheekbones",
        "high sharp cheekbones",
    ),
    "chin": (
        "face",
        "morph+prompt",
        "small recessed chin",
        "natural chin",
        "strong protruding chin",
    ),
    "forehead": (
        "face",
        "morph+prompt",
        "low small forehead",
        "natural forehead",
        "high large forehead",
    ),
    "eye_size": (
        "face",
        "morph+prompt",
        "small narrow eyes",
        "natural eyes",
        "large wide eyes",
    ),
    "eye_spacing": (
        "face",
        "morph+prompt",
        "close-set eyes",
        "natural eye spacing",
        "wide-set eyes",
    ),
    "eye_tilt": (
        "face",
        "morph+prompt",
        "downturned eyes",
        "neutral eye tilt",
        "strong upturned cat eyes",
    ),
    "eyelids": (
        "face",
        "morph+prompt",
        "hooded eyelids",
        "natural eyelids",
        "deep double eyelids",
    ),
    "eyebrows": (
        "face",
        "morph+texture+prompt",
        "thin light eyebrows",
        "natural eyebrows",
        "thick dark eyebrows",
    ),
    "nose_size": (
        "face",
        "morph+prompt",
        "small button nose",
        "natural nose",
        "large prominent nose",
    ),
    "nose_width": (
        "face",
        "morph+prompt",
        "very narrow nose",
        "natural nose width",
        "wide nose",
    ),
    "lip_fullness": (
        "face",
        "morph+prompt",
        "thin lips",
        "natural lips",
        "very full plump lips",
    ),
    "mouth_width": (
        "face",
        "morph+prompt",
        "small narrow mouth",
        "natural mouth width",
        "wide mouth",
    ),
    "teeth": (
        "face",
        "morph+material+prompt",
        "small teeth",
        "natural teeth",
        "large bright teeth",
    ),
    "ears": (
        "face",
        "morph+prompt",
        "small flat ears",
        "natural ears",
        "large protruding ears",
    ),
    "age": (
        "face_body",
        "morph+slider+prompt",
        "18-year-old adult appearance",
        "35-year-old adult appearance",
        "70-year-old adult appearance",
    ),
    "wrinkles": (
        "face",
        "texture+morph+prompt",
        "no wrinkles",
        "fine natural lines",
        "deep wrinkles",
    ),
    "makeup_amount": (
        "face",
        "texture+prompt",
        "no makeup",
        "natural makeup",
        "heavy glamorous makeup",
    ),
    "hair_length": (
        "hair",
        "mesh+prompt",
        "very short hair",
        "shoulder-length hair",
        "very long waist-length hair",
    ),
    "hair_volume": (
        "hair",
        "mesh+prompt",
        "flat thin hair",
        "natural hair volume",
        "very voluminous thick hair",
    ),
    "hair_texture": (
        "hair",
        "mesh+prompt",
        "straight hair",
        "wavy hair",
        "tight curly afro-textured hair",
    ),
    "hairline": (
        "hair",
        "mesh+prompt",
        "low hairline",
        "natural hairline",
        "high hairline with widow peak",
    ),
    "nail_length": (
        "body",
        "mesh+prompt",
        "short natural nails",
        "medium nails",
        "extremely long stiletto nails",
    ),
    "clothing_coverage": (
        "clothing",
        "mesh+prompt",
        "completely nude",
        "partially clothed",
        "fully clothed",
    ),
    "clothing_tightness": (
        "clothing",
        "mesh+prompt",
        "loose oversized clothing",
        "natural fitted clothing",
        "skin-tight clothing",
    ),
    "clothing_transparency": (
        "clothing",
        "material+prompt",
        "opaque clothing",
        "semi-transparent clothing",
        "transparent clothing",
    ),
    "clothing_wetness": (
        "clothing",
        "material+prompt",
        "dry clothing",
        "damp clothing",
        "soaking wet clinging clothing",
    ),
    "fabric_roughness": (
        "clothing",
        "material+prompt",
        "smooth silk fabric",
        "natural cotton fabric",
        "rough coarse fabric",
    ),
    "fabric_gloss": (
        "clothing",
        "material+prompt",
        "matte fabric",
        "satin sheen fabric",
        "glossy latex fabric",
    ),
    "beauty": (
        "face",
        "morph+texture+prompt",
        "ugly plain asymmetrical face",
        "average natural face",
        "very beautiful symmetrical face",
    ),
    "grooming_messiness": (
        "grooming",
        "texture+mesh+prompt",
        "spotless clean neat appearance",
        "natural everyday appearance",
        "very messy untidy appearance",
    ),
    "acne": (
        "skin",
        "texture+prompt",
        "spotless clear skin no acne",
        "few small blemishes",
        "strong visible acne and pimples",
    ),
    "makeup_intensity": (
        "face",
        "texture+prompt",
        "no makeup bare face",
        "natural makeup",
        "heavy glamorous makeup",
    ),
    "dental_braces": (
        "face",
        "mesh+prompt",
        "no dental braces",
        "simple metal dental braces",
        "very visible colored dental braces",
    ),
    "archetype_intensity": (
        "archetype",
        "mesh+texture+prompt",
        "subtle archetype hint",
        "clear archetype look",
        "extreme archetype costume and styling",
    ),
}

REFERENCE_EXAMPLES = {
    "breast_size": {
        "min": 22,
        "max": 30,
        "countries": ["Lebanon", "Middle East", "Arab"],
        "text": "breast size reference like Mia Khalifa",
        "rule": "optional prompt addition only, never face identity",
    },
    "butt_size": {
        "min": 24,
        "max": 30,
        "countries": ["USA", "Latina", "Brazil"],
        "text": "very large round butt reference like a famous adult performer silhouette",
        "rule": "optional prompt addition only",
    },
}


def attribute_steps(name):
    category, implementation, low, middle, high = ATTRIBUTE_DICTIONARY[name]
    words = [
        "minimum",
        "almost minimum",
        "very low",
        "low",
        "below average",
        "slightly below average",
        "near average low",
        "average",
        "near average high",
        "slightly above average",
        "above average",
        "high",
        "very high",
        "almost maximum",
        "maximum",
    ]
    steps = []
    for index, word in enumerate(words):
        anchor = low if index < 5 else middle if index < 10 else high
        steps.append(
            {
                "step": index,
                "slider_range": [index * 2, index * 2 + 2],
                "label": word,
                "prompt": f"{word}: {anchor}",
            }
        )
    return {
        "category": category,
        "implementation": implementation,
        "low": low,
        "middle": middle,
        "high": high,
        "steps": steps,
    }


def character_dictionary_plan(values=None, country="", use_reference_examples=False):
    values = values or {}
    selected = {}
    for name, value in values.items():
        if name not in ATTRIBUTE_DICTIONARY:
            continue
        step = max(0, min(14, int(float(value) // 2)))
        info = attribute_steps(name)
        selected[name] = {**info, "value": value, "selected_step": info["steps"][step]}
    references = []
    if use_reference_examples:
        for name, ref in REFERENCE_EXAMPLES.items():
            value = float(values.get(name, 0))
            if ref["min"] <= value <= ref["max"] and (
                not country or country in ref["countries"]
            ):
                references.append(ref["text"])
    return {
        "attributes": selected,
        "all_attribute_names": sorted(ATTRIBUTE_DICTIONARY),
        "count": len(ATTRIBUTE_DICTIONARY),
        "reference_examples": references,
        "slider_inventory": SLIDER_INVENTORY,
        "editor_taxonomy": {
            "morph": [
                "body proportions",
                "face structure",
                "breasts",
                "butt",
                "anatomy",
                "hands",
                "feet",
            ],
            "material_texture": [
                "skin tone",
                "roughness",
                "gloss",
                "wetness",
                "freckles",
                "moles",
                "scars",
                "tan lines",
                "tattoos",
                "makeup",
            ],
            "mesh_accessory": ["hair", "clothing", "piercings", "nails", "jewelry"],
            "prompt_only": [
                "reference example",
                "fantasy preference",
                "expression",
                "pose",
            ],
        },
        "rule": "Every fantasy/preference gets one meaningful Suite slider, not 100 axis micro-sliders; Blender receives morph/material/mesh targets for the same dictionary.",
    }


# ---------------------------------------------------------------------------
# Automation categories
#
# Every automation category is a self-contained unit with its own bot, its
# own console, its own changelog and its own queue/ETA state:
#
#   <STACK>/automation/<category-id>/console.jsonl    (own console events)
#   <STACK>/automation/<category-id>/changelog.jsonl  (own changelog)
#   <STACK>/automation/<category-id>/bot.json         (own bot state mirror)
#   <STACK>/automation-console.jsonl                  (global console mirror)
#   <STACK>/automation-changelog.jsonl                (global changelog mirror)
#   <STACK>/automation-queue.json                     (shared manual queue)
#   <STACK>/automation-bots.json                      (shared bot registry)
#   <STACK>/automation-notifications.jsonl            (notification badge feed)
#
# Hard rules, enforced in code below:
#   * Manual-only: nothing ever starts by itself. Enqueue, start, dispatch
#     and stop all require an explicit confirmation (the Start button in the
#     UI, or --confirm on the CLI, or confirm=true via MCP). A finished bot
#     never auto-starts the next queued category; it only reports it as a
#     suggestion and raises a notification badge.
#   * Parallel bots: bots on different primary devices run in parallel.
#     Load is distributed over CPU, iGPU and NVIDIA (see
#     AUTOMATION_DEVICES); a bot occupies one slot on its primary device,
#     secondary devices only carry the documented load share.
#   * GPU lock: while gpu-lock.json is active, NVIDIA bots cannot start and
#     stay queued with a blocked reason; CPU and iGPU bots are unaffected.
#   * This core never runs GPU work itself. Starting a bot registers its
#     state, console and changelog entries; the actual worker (bench,
#     learning, archive, ...) picks the bot up from the registry. Reading
#     categories, queue, ETA or badge never creates files or starts work.
# ---------------------------------------------------------------------------
import time as _time
import uuid as _uuid

AUTOMATION_DIR = STACK / "automation"
AUTOMATION_CONSOLE = STACK / "automation-console.jsonl"
AUTOMATION_CHANGELOG = STACK / "automation-changelog.jsonl"
AUTOMATION_QUEUE_PATH = STACK / "automation-queue.json"
AUTOMATION_BOTS_PATH = STACK / "automation-bots.json"
AUTOMATION_NOTIFICATIONS = STACK / "automation-notifications.jsonl"

AUTOMATION_DEVICES = {
    "cpu": {
        "id": "cpu",
        "label": "CPU",
        "role": "archive import, reports, downloads, diagnostics, orchestration, file and text work",
        "max_parallel": 3,
        "gpu_lock_blocks": False,
        "notes": "Several CPU bots may run in parallel; keep RAM headroom for the 32 GB stack.",
    },
    "igpu": {
        "id": "igpu",
        "label": "iGPU (Intel UHD, dynamic Vulkan device)",
        "role": "BotPsy router, small chat, embeddings, rerank support, small vision",
        "max_parallel": 1,
        "gpu_lock_blocks": False,
        "notes": "One heavy iGPU bot at a time so router and small chat stay responsive.",
    },
    "nvidia": {
        "id": "nvidia",
        "label": "NVIDIA (RTX 4060 Laptop, 8 GB VRAM, CUDA0)",
        "role": "Qwen4, image generation, vision checks, LoRA/bench and video work",
        "max_parallel": 1,
        "gpu_lock_blocks": True,
        "notes": "Exactly one NVIDIA bot at a time; two CUDA models only when combined VRAM fits. GPU lock blocks NVIDIA bots only.",
    },
}

# Console events are structured so UI, CLI and MCP render the same feed.
# kind decides the payload: text, code (with language), image (path/URL plus
# caption), mcp/cli (tool or command plus result), progress (percent + ETA).
AUTOMATION_CONSOLE_EVENT_KINDS = {
    "text": {"payload": ["text"], "description": "Plain console text line."},
    "code": {
        "payload": ["code", "language", "text"],
        "description": "Code, config, prompt or log excerpt with syntax language.",
    },
    "image": {
        "payload": ["image", "images", "text"],
        "description": "Image the bot looks at or produced, with caption; shown in the category gallery.",
    },
    "mcp": {
        "payload": ["tool", "text", "data"],
        "description": "MCP tool call made by or for the bot.",
    },
    "cli": {
        "payload": ["command", "text", "data"],
        "description": "CLI command run by or for the bot.",
    },
    "bot": {
        "payload": ["text", "data"],
        "description": "Bot lifecycle: registered, heartbeat, paused, resumed.",
    },
    "start": {"payload": ["text"], "description": "Manual start of a bot."},
    "queue": {
        "payload": ["text", "data"],
        "description": "Enqueued, dispatched, blocked or waiting in the queue.",
    },
    "progress": {
        "payload": ["percent", "eta_minutes", "text"],
        "description": "Progress update with remaining ETA.",
    },
    "eta": {
        "payload": ["eta_minutes", "text"],
        "description": "ETA estimate or revision.",
    },
    "changelog": {
        "payload": ["text", "data"],
        "description": "Changelog entry mirrored into the console.",
    },
    "notification": {
        "payload": ["text", "data"],
        "description": "Notification badge event.",
    },
    "warning": {
        "payload": ["text"],
        "description": "Warning that does not stop the bot.",
    },
    "error": {
        "payload": ["text", "data"],
        "description": "Error; bot usually ends as failed.",
    },
    "done": {"payload": ["text", "data"], "description": "Bot finished successfully."},
    "system": {"payload": ["text"], "description": "Suite system note."},
}
AUTOMATION_INTERFACES = ("ui", "cli", "mcp", "api", "system")
AUTOMATION_BOT_STATUSES = (
    "idle",
    "queued",
    "running",
    "paused",
    "blocked",
    "done",
    "failed",
    "stopped",
)


def _automation_category(
    category_id,
    name,
    description,
    interval,
    recommended,
    eta_minutes,
    primary_device,
    load_share,
    bot_role,
    priority,
    windows_task="",
    inputs=None,
    outputs=None,
    optional_devices=None,
):
    devices = [primary_device] + [d for d in load_share if d != primary_device]
    return {
        "id": category_id,
        "name": name,
        "description": description,
        "interval": interval,
        "recommended": recommended,
        "eta_minutes": eta_minutes,
        "eta_range_minutes": [
            max(1, round(eta_minutes * 0.6)),
            round(eta_minutes * 1.6),
        ],
        "device": " + ".join(
            AUTOMATION_DEVICES[d]["label"].split(" (")[0] for d in devices
        ),
        "devices": devices,
        "primary_device": primary_device,
        "optional_devices": optional_devices or [],
        "load_share_percent": load_share,
        "bot": {"id": f"{category_id}-bot", "name": f"{name} Bot", "role": bot_role},
        "queue_priority": priority,
        "windows_task": windows_task,
        "inputs": inputs or [],
        "outputs": outputs or [],
        "manual_start_only": True,
        "auto_start": False,
        "parallel_bots": True,
        "console_event_kinds": sorted(AUTOMATION_CONSOLE_EVENT_KINDS),
        "cli_command": f"--cli automation-category-start --text {category_id} --confirm",
        "mcp_tool": "automation_start_category",
        "api_path": "/actions/automation.category.start",
    }


AUTOMATION_CATEGORIES = [
    _automation_category(
        "feedback",
        "Image Feedback Learning",
        "Idle vision analysis of good/bad image feedback; learns prompt strategy and chain rules.",
        "Tue/Thu/Sun idle",
        "3x per week",
        45,
        "nvidia",
        {"nvidia": 70, "cpu": 30},
        "Looks at rated final/stage images, writes what was good or bad into the feedback memory.",
        2,
        inputs=["image-feedback.jsonl", "final and stage images"],
        outputs=[
            "prompt-strategy notes",
            "chain rule updates",
            "console images with verdicts",
        ],
    ),
    _automation_category(
        "experiments",
        "Preset Experiments Seed 42",
        "Preset and chain experiments with fixed seed 42; same prompt and seed for every compared variant.",
        "Tue/Thu/Sun idle",
        "3x per week",
        120,
        "nvidia",
        {"nvidia": 90, "cpu": 10},
        "Runs preset/chain variants, collects example images and scores for the Suite presets.",
        3,
        inputs=["image presets", "tag packages", "seed 42"],
        outputs=[
            "example images",
            "preset scores",
            "changelog of kept/rejected variants",
        ],
    ),
    _automation_category(
        "examples",
        "Preset Example Images",
        "Idle generation of the missing location/lighting/preset example images for the gallery.",
        "idle, when examples are missing",
        "weekly or after new presets",
        60,
        "nvidia",
        {"nvidia": 90, "cpu": 10},
        "Fills preset-examples galleries so tags, locations and lighting show real previews.",
        5,
        inputs=["idle_example_queue", "seed 42"],
        outputs=["preset example images", "gallery updates"],
    ),
    _automation_category(
        "lora",
        "LoRA Interaction Learning",
        "Single/pair/triple LoRA interaction tests per tag with seed 42 and image analysis.",
        "weekly idle",
        "weekly",
        180,
        "nvidia",
        {"nvidia": 85, "cpu": 15},
        "Tests LoRA combinations, records pairwise interactions and promotes successful chains to presets.",
        4,
        inputs=["tag catalog", "module catalog", "Obsidian publisher notes"],
        outputs=[
            "interaction graph",
            "promoted chain presets",
            "console images per combination",
        ],
    ),
    _automation_category(
        "bench",
        "Bench / Chains",
        "Base-model and chain benches on each manufacturer config; speed and correctness judged separately.",
        "manual",
        "after model or config changes",
        90,
        "nvidia",
        {"nvidia": 90, "cpu": 10},
        "Benches bases/chains seed 42, reports VRAM, RAM, time and quality; never one copied config for all.",
        3,
        inputs=["core image models", "manufacturer dials", "seed 42"],
        outputs=["bench table", "comparison images", "keep/drop recommendation"],
    ),
    _automation_category(
        "video",
        "Video Experiments",
        "FramePack/Wan/Yue2 and image-to-video experiments; video stays a separate tree from image bases.",
        "manual idle",
        "weekly or after video model changes",
        120,
        "nvidia",
        {"nvidia": 90, "cpu": 10},
        "Tests image-to-video chains and reports VRAM, time and quality per manufacturer config.",
        4,
        inputs=["video models", "start images", "seed 42"],
        outputs=["example clips", "video chain notes"],
    ),
    _automation_category(
        "vault",
        "Obsidian Vault / Model Knowledge",
        "Model-knowledge rerun: per-model notes, YAML, source pages and example images into QwenArchiv.",
        "weekly / after downloads",
        "weekly or after downloads",
        30,
        "cpu",
        {"cpu": 70, "igpu": 30},
        "Scans C:\\AI\\models and ComfyUI, writes model notes; embeddings run on the iGPU.",
        2,
        inputs=[
            str(STACK.parent / "models"),
            "ComfyUI model folders",
            "Civitai/HF/GitHub source pages",
        ],
        outputs=[r"QwenArchiv\Knowledge\Models", "OK/PENDING inventory"],
    ),
    _automation_category(
        "archive",
        "Archive Import / Hybrid Search",
        "Incremental archive import and hybrid index (embedding + BM25 + reranker) maintenance.",
        "after imports",
        "after every import batch",
        30,
        "cpu",
        {"cpu": 60, "igpu": 40},
        "Imports new sources content-complete, updates the index; embeddings/rerank support on iGPU.",
        2,
        inputs=[str(STACK.parent / "archiv"), "new source files"],
        outputs=["updated hybrid index", "import changelog"],
    ),
    _automation_category(
        "downloads",
        "Downloads / Model Inventory",
        "Queued model downloads with resume, support files and SSD inventory; paid or deleted-tree items stay excluded.",
        "manual",
        "when downloads are queued",
        30,
        "cpu",
        {"cpu": 100},
        "Downloads only the fitting quantization plus support files, verifies size/header, lists deletion candidates for user.",
        3,
        inputs=["download queue", "manufacturer pages"],
        outputs=["installed model files", "inventory with GB and retained copies"],
    ),
    _automation_category(
        "selfconfig",
        "Self-Config From Link",
        "Configure a new model/LoRA/app from a link: Obsidian entry, Suite registration, bench, generate.",
        "manual",
        "per sent link",
        20,
        "cpu",
        {"cpu": 80, "nvidia": 20},
        "Audits the URL, writes the Obsidian entry, adapts the Suite and queues the seed-42 check.",
        2,
        inputs=["Civitai/HF/GitHub URL"],
        outputs=["Obsidian note", "Suite registration", "bench queue entry"],
        optional_devices=["nvidia"],
    ),
    _automation_category(
        "maintenance",
        "Maintenance / Diagnostics",
        "Diagnostics, backup checks, registry/action parity and static tests; reports only, deletes nothing.",
        "weekly",
        "weekly",
        15,
        "cpu",
        {"cpu": 100},
        "Checks paths, settings, actions, MCP/CLI parity and backups; lists problems in its changelog.",
        2,
        inputs=["program-registry.json", "suite-actions.json", "suite-settings.json"],
        outputs=["diagnostics report", "parity results"],
    ),
    _automation_category(
        "report",
        "Qwen4 Daily Report",
        "Daily 08:00 report reminder; the report itself is collected here and never starts work alone.",
        "daily 08:00 reminder only",
        "daily",
        5,
        "cpu",
        {"cpu": 100},
        "Summarises stack health, open work and yesterday's automation changelogs.",
        1,
        windows_task="Qwen4 Daily Report",
        inputs=["health.py report", "automation changelogs"],
        outputs=["daily report text", "notification badge"],
    ),
]
AUTOMATION_CATEGORY_BY_ID = {c["id"]: c for c in AUTOMATION_CATEGORIES}


def automation_manual_only_policy():
    return {
        "manual_start_only": True,
        "auto_start": False,
        "rule": "Nothing starts automatically. Enqueue, start, dispatch and stop require explicit confirmation "
        "(Start button, CLI --confirm, or MCP confirm=true). Intervals are reminders that only raise "
        "the notification badge. A finished bot reports the next queued category as a suggestion; "
        "it never starts it.",
        "confirmation_required_for": [
            "enqueue",
            "start_category",
            "queue_dispatch",
            "stop_category",
        ],
        "gpu_lock_rule": "GPU lock blocks NVIDIA bots only; CPU and iGPU bots keep running in parallel.",
        "parallel_rule": "Bots on different primary devices run in parallel up to each device capacity "
        "(CPU 3, iGPU 1, NVIDIA 1); extra bots wait in the queue with position and ETA.",
        "interfaces": {
            "ui": "Automation tab: one accordion per category with own Start, changelog, console and gallery.",
            "cli": "suite automation list|queue|eta|badge|start <id> --confirm|dispatch --confirm|console <id>",
            "mcp": [
                "automation_categories",
                "automation_queue",
                "automation_eta",
                "automation_badge",
                "automation_start_category",
                "automation_queue_dispatch",
                "automation_console_log",
                "automation_changelog_log",
            ],
            "api": "/api/automation/categories, /api/automation/queue, /api/automation/eta, /api/automation/badge",
        },
    }


def _automation_now():
    return datetime.now(UTC).isoformat()


def _automation_category_or_raise(category):
    key = str(category or "").strip().lower()
    if key not in AUTOMATION_CATEGORY_BY_ID:
        # Accept the display name too, so the legacy task list keeps working.
        for item in AUTOMATION_CATEGORIES:
            if item["name"].lower() == key:
                return item
        raise ValueError(
            f"Unknown automation category: {category!r}. Known: "
            + ", ".join(sorted(AUTOMATION_CATEGORY_BY_ID))
        )
    return AUTOMATION_CATEGORY_BY_ID[key]


def _automation_category_dir(category_id):
    return AUTOMATION_DIR / category_id


def automation_category_paths(category):
    item = _automation_category_or_raise(category)
    folder = _automation_category_dir(item["id"])
    return {
        "folder": str(folder),
        "console": str(folder / "console.jsonl"),
        "changelog": str(folder / "changelog.jsonl"),
        "bot": str(folder / "bot.json"),
        "global_console": str(AUTOMATION_CONSOLE),
        "global_changelog": str(AUTOMATION_CHANGELOG),
        "queue": str(AUTOMATION_QUEUE_PATH),
        "bots": str(AUTOMATION_BOTS_PATH),
        "notifications": str(AUTOMATION_NOTIFICATIONS),
    }


def _automation_append_jsonl(path, row):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(row, ensure_ascii=False) + "\n")
    return row


def _automation_read_jsonl(path, limit=200):
    if not path.exists():
        return []
    lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    if limit:
        lines = lines[-int(limit) :]
    out = []
    for line in lines:
        try:
            out.append(json.loads(line))
        except Exception:
            continue
    return out


def _automation_write_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(
        json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    temporary.replace(path)
    return data


def _automation_load_state(path, default):
    data = load_json(path, default)
    return data if isinstance(data, dict) and "error" not in data else dict(default)


def automation_console_log(
    kind,
    text,
    image="",
    category=None,
    code="",
    language="",
    images=None,
    command="",
    tool="",
    percent=None,
    eta_minutes=None,
    interface="system",
    bot_id=None,
    data=None,
):
    """Append one structured console event to the global and own console.

    kind is one of AUTOMATION_CONSOLE_EVENT_KINDS (text, code, image, mcp,
    cli, progress, ...). Unknown kinds are kept as text events with the
    original kind preserved in data, so no bot output is ever lost.
    """
    if interface not in AUTOMATION_INTERFACES:
        raise ValueError(
            f"Interface must be one of: {', '.join(AUTOMATION_INTERFACES)}"
        )
    item = _automation_category_or_raise(category) if category else None
    event_kind = str(kind or "text").strip().lower()
    payload = dict(data or {})
    if event_kind not in AUTOMATION_CONSOLE_EVENT_KINDS:
        payload.setdefault("original_kind", event_kind)
        event_kind = "text"
    gallery = [str(p) for p in (images or []) if str(p).strip()]
    if image and str(image) not in gallery:
        gallery.insert(0, str(image))
    if event_kind == "image" and not gallery:
        raise ValueError("An image console event needs image= or images=[...].")
    if event_kind == "code" and not str(code).strip():
        raise ValueError("A code console event needs code=....")
    if event_kind == "cli" and not str(command).strip():
        raise ValueError("A cli console event needs command=....")
    if event_kind == "mcp" and not str(tool).strip():
        raise ValueError("An mcp console event needs tool=....")
    row = {
        "id": _uuid.uuid4().hex[:12],
        "timestamp": _automation_now(),
        "unix": _time.time(),
        "category": item["id"] if item else None,
        "bot_id": bot_id or (item["bot"]["id"] if item else None),
        "kind": event_kind,
        "interface": interface,
        "text": str(text or ""),
        "image": gallery[0] if gallery else "",
        "images": gallery,
        "code": str(code or ""),
        "language": str(language or ("text" if event_kind == "code" else "")),
        "command": str(command or ""),
        "tool": str(tool or ""),
        "percent": (max(0, min(100, float(percent))) if percent is not None else None),
        "eta_minutes": eta_minutes,
        "data": payload,
    }
    _automation_append_jsonl(AUTOMATION_CONSOLE, row)
    if item:
        _automation_append_jsonl(
            _automation_category_dir(item["id"]) / "console.jsonl", row
        )
    return row


# Generic alias: bots, CLI and MCP all emit the same event shape.
automation_event = automation_console_log


def automation_console_read(limit=200, category=None):
    if category:
        item = _automation_category_or_raise(category)
        rows = _automation_read_jsonl(
            _automation_category_dir(item["id"]) / "console.jsonl", limit
        )
        if rows:
            return rows
        # Fall back to the global mirror for events logged before own files.
        return [
            r
            for r in _automation_read_jsonl(AUTOMATION_CONSOLE, 2000)
            if r.get("category") == item["id"]
        ][-int(limit) :]
    return _automation_read_jsonl(AUTOMATION_CONSOLE, limit)


def automation_changelog_log(
    category, title, detail="", kind="update", interface="system", data=None
):
    """Append to the category's own changelog (and the global mirror)."""
    if interface not in AUTOMATION_INTERFACES:
        raise ValueError(
            f"Interface must be one of: {', '.join(AUTOMATION_INTERFACES)}"
        )
    item = _automation_category_or_raise(category)
    row = {
        "id": _uuid.uuid4().hex[:12],
        "timestamp": _automation_now(),
        "unix": _time.time(),
        "category": item["id"],
        "bot_id": item["bot"]["id"],
        "kind": str(kind or "update"),
        "interface": interface,
        "title": str(title or ""),
        "detail": str(detail or ""),
        "text": str(title or ""),
        "data": dict(data or {}),
    }
    _automation_append_jsonl(
        _automation_category_dir(item["id"]) / "changelog.jsonl", row
    )
    _automation_append_jsonl(AUTOMATION_CHANGELOG, row)
    return row


def automation_changelog_read(limit=100, category=None):
    if category:
        item = _automation_category_or_raise(category)
        rows = _automation_read_jsonl(
            _automation_category_dir(item["id"]) / "changelog.jsonl", limit
        )
        if rows:
            return rows
        return [
            r
            for r in _automation_read_jsonl(AUTOMATION_CHANGELOG, 2000)
            if r.get("category") == item["id"]
        ][-int(limit) :]
    return _automation_read_jsonl(AUTOMATION_CHANGELOG, limit)


def automation_notify(category, title, body="", level="info", interface="system"):
    item = _automation_category_or_raise(category) if category else None
    row = {
        "id": _uuid.uuid4().hex[:12],
        "timestamp": _automation_now(),
        "unix": _time.time(),
        "category": item["id"] if item else None,
        "level": str(level or "info"),
        "interface": interface,
        "title": str(title or ""),
        "body": str(body or ""),
        "read": False,
    }
    _automation_append_jsonl(AUTOMATION_NOTIFICATIONS, row)
    return row


def automation_notifications_read(limit=100, mark_read=False):
    rows = _automation_read_jsonl(AUTOMATION_NOTIFICATIONS, 0)
    if mark_read and rows:
        rows = [{**row, "read": True} for row in rows]
        AUTOMATION_NOTIFICATIONS.parent.mkdir(parents=True, exist_ok=True)
        AUTOMATION_NOTIFICATIONS.write_text(
            "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows),
            encoding="utf-8",
        )
    return rows[-int(limit) :] if limit else rows


def _automation_bots_state():
    state = _automation_load_state(AUTOMATION_BOTS_PATH, {"bots": {}})
    bots = state.get("bots") if isinstance(state.get("bots"), dict) else {}
    for item in AUTOMATION_CATEGORIES:
        bots.setdefault(
            item["id"],
            {
                "category": item["id"],
                "bot_id": item["bot"]["id"],
                "status": "idle",
                "progress_percent": None,
                "eta_remaining_minutes": None,
                "started_at": None,
                "finished_at": None,
                "heartbeat_at": None,
                "primary_device": item["primary_device"],
                "interface": None,
                "note": "",
            },
        )
    return bots


def _automation_save_bot(bot):
    bots = _automation_bots_state()
    bots[bot["category"]] = bot
    _automation_write_json(
        AUTOMATION_BOTS_PATH, {"bots": bots, "updated_at": _automation_now()}
    )
    _automation_write_json(_automation_category_dir(bot["category"]) / "bot.json", bot)
    return bot


def automation_bots_read():
    bots = _automation_bots_state()
    return {
        "bots": [bots[item["id"]] for item in AUTOMATION_CATEGORIES],
        "running": [b for b in bots.values() if b.get("status") == "running"],
        "parallel_bots": True,
        "manual_start_only": True,
        "auto_start": False,
    }


def _automation_queue_state():
    state = _automation_load_state(AUTOMATION_QUEUE_PATH, {"queue": []})
    queue = state.get("queue") if isinstance(state.get("queue"), list) else []
    return [
        entry
        for entry in queue
        if isinstance(entry, dict)
        and entry.get("category") in AUTOMATION_CATEGORY_BY_ID
    ]


def _automation_save_queue(queue):
    _automation_write_json(
        AUTOMATION_QUEUE_PATH, {"queue": queue, "updated_at": _automation_now()}
    )
    return queue


def _automation_running_by_device(bots=None):
    bots = bots if bots is not None else _automation_bots_state()
    running = {device: [] for device in AUTOMATION_DEVICES}
    for bot in bots.values():
        if bot.get("status") == "running":
            running.setdefault(bot.get("primary_device"), []).append(bot)
    return running


def _automation_bot_remaining_minutes(bot):
    item = AUTOMATION_CATEGORY_BY_ID[bot["category"]]
    if bot.get("eta_remaining_minutes") is not None:
        return max(0.0, float(bot["eta_remaining_minutes"]))
    if bot.get("progress_percent") is not None:
        return round(
            item["eta_minutes"] * (1 - float(bot["progress_percent"]) / 100), 1
        )
    return float(item["eta_minutes"])


def _automation_block_reason(item, bots=None):
    """Why this category cannot start right now, or '' when it can."""
    bots = bots if bots is not None else _automation_bots_state()
    if bots[item["id"]].get("status") == "running":
        return "bot already running"
    device = AUTOMATION_DEVICES[item["primary_device"]]
    if device["gpu_lock_blocks"] and gpu_lock().get("active"):
        return f"GPU lock active; {device['label']} bots wait in the queue"
    running = _automation_running_by_device(bots)[item["primary_device"]]
    if len(running) >= device["max_parallel"]:
        names = ", ".join(b["category"] for b in running)
        return f"{device['label']} capacity {device['max_parallel']} reached ({names} running)"
    return ""


def automation_eta(category=None):
    """Queue/run ETA. Wait time is the bottleneck-device estimate: running
    remainder plus queued work ahead on the same primary device, divided by
    that device's parallel capacity. Parallel makespan is the slowest
    device total, not the sum of all categories."""
    bots = _automation_bots_state()
    queue = _automation_queue_state()
    device_totals = {}
    for device_id, device in AUTOMATION_DEVICES.items():
        running_minutes = sum(
            _automation_bot_remaining_minutes(b)
            for b in _automation_running_by_device(bots)[device_id]
        )
        queued_minutes = sum(
            AUTOMATION_CATEGORY_BY_ID[e["category"]]["eta_minutes"]
            for e in queue
            if AUTOMATION_CATEGORY_BY_ID[e["category"]]["primary_device"] == device_id
        )
        longest_item = max(
            [
                _automation_bot_remaining_minutes(b)
                for b in _automation_running_by_device(bots)[device_id]
            ]
            + [
                AUTOMATION_CATEGORY_BY_ID[e["category"]]["eta_minutes"]
                for e in queue
                if AUTOMATION_CATEGORY_BY_ID[e["category"]]["primary_device"]
                == device_id
            ]
            + [0]
        )
        device_totals[device_id] = {
            "label": device["label"],
            "max_parallel": device["max_parallel"],
            "running_minutes": round(running_minutes, 1),
            "queued_minutes": queued_minutes,
            # Parallel bots share the device, but no bot finishes faster
            # than its own remaining ETA.
            "makespan_minutes": round(
                max(
                    longest_item,
                    (running_minutes + queued_minutes) / device["max_parallel"],
                ),
                1,
            ),
        }
    result = {
        "device_totals": device_totals,
        "parallel_makespan_minutes": max(
            (d["makespan_minutes"] for d in device_totals.values()), default=0
        ),
        "serial_total_minutes": sum(
            AUTOMATION_CATEGORY_BY_ID[e["category"]]["eta_minutes"] for e in queue
        )
        + sum(
            _automation_bot_remaining_minutes(b)
            for b in bots.values()
            if b.get("status") == "running"
        ),
        "queue_length": len(queue),
        "estimate_rule": "wait = (running remainder + queued ahead on primary device) / device parallel capacity",
    }
    if category:
        item = _automation_category_or_raise(category)
        device = AUTOMATION_DEVICES[item["primary_device"]]
        position = next(
            (i + 1 for i, e in enumerate(queue) if e["category"] == item["id"]), None
        )
        ahead = (
            sum(
                AUTOMATION_CATEGORY_BY_ID[e["category"]]["eta_minutes"]
                for e in queue[: position - 1]
                if AUTOMATION_CATEGORY_BY_ID[e["category"]]["primary_device"]
                == item["primary_device"]
            )
            if position
            else 0
        )
        running_minutes = device_totals[item["primary_device"]]["running_minutes"]
        wait = (
            round((running_minutes + ahead) / device["max_parallel"], 1)
            if position
            else 0
        )
        bot = bots[item["id"]]
        remaining = (
            _automation_bot_remaining_minutes(bot)
            if bot.get("status") == "running"
            else item["eta_minutes"]
        )
        finish_in = round(wait + remaining, 1)
        result.update(
            {
                "category": item["id"],
                "status": bot.get("status"),
                "queue_position": position,
                "eta_minutes": item["eta_minutes"],
                "eta_range_minutes": item["eta_range_minutes"],
                "wait_minutes": wait,
                "finish_in_minutes": finish_in,
                "estimated_finish_at": datetime.fromtimestamp(
                    _time.time() + finish_in * 60, UTC
                ).isoformat(),
                "blocked_reason": _automation_block_reason(item, bots),
            }
        )
    return result


def automation_queue_read():
    queue = _automation_queue_state()
    entries = []
    for index, entry in enumerate(queue):
        item = AUTOMATION_CATEGORY_BY_ID[entry["category"]]
        entries.append(
            {
                **entry,
                "position": index + 1,
                "name": item["name"],
                "primary_device": item["primary_device"],
                "eta": automation_eta(item["id"]),
            }
        )
    return {
        "queue": entries,
        "length": len(entries),
        "manual_start_only": True,
        "auto_start": False,
        "eta": automation_eta(),
        "dispatch_rule": "Dispatch is a manual action; it starts every queued bot whose primary "
        "device has a free slot and is not GPU-locked, in queue order.",
    }


def _automation_require_confirm(confirm, action):
    if confirm is not True:
        raise PermissionError(
            f"Manual confirmation required for {action}; automation never starts alone "
            "(Start button, CLI --confirm, or MCP confirm=true)."
        )


def automation_enqueue(category, confirm=False, priority=None, note="", interface="ui"):
    _automation_require_confirm(confirm, "enqueue")
    item = _automation_category_or_raise(category)
    queue = _automation_queue_state()
    bots = _automation_bots_state()
    if bots[item["id"]].get("status") == "running":
        return {
            "queued": False,
            "already_running": True,
            "category": item["id"],
            "eta": automation_eta(item["id"]),
            "badge": automation_notification_badge(),
        }
    existing = next((e for e in queue if e["category"] == item["id"]), None)
    if existing:
        return {
            "queued": True,
            "already_queued": True,
            "entry": existing,
            "eta": automation_eta(item["id"]),
            "badge": automation_notification_badge(),
        }
    entry = {
        "id": _uuid.uuid4().hex[:12],
        "category": item["id"],
        "priority": int(priority) if priority is not None else item["queue_priority"],
        "note": str(note or ""),
        "interface": interface,
        "enqueued_at": _automation_now(),
        "eta_minutes": item["eta_minutes"],
        "primary_device": item["primary_device"],
        "manual": True,
    }
    queue.append(entry)
    queue.sort(key=lambda e: (e.get("priority", 99), e.get("enqueued_at", "")))
    _automation_save_queue(queue)
    bot = {
        **bots[item["id"]],
        "status": "queued",
        "interface": interface,
        "note": entry["note"],
        "heartbeat_at": _automation_now(),
    }
    _automation_save_bot(bot)
    eta = automation_eta(item["id"])
    automation_console_log(
        "queue",
        f"Queued {item['name']} at position {eta['queue_position']} "
        f"(ETA wait {eta['wait_minutes']} min, run {item['eta_minutes']} min).",
        category=item["id"],
        interface=interface,
        eta_minutes=eta["finish_in_minutes"],
        data={
            "position": eta["queue_position"],
            "blocked_reason": eta["blocked_reason"],
        },
    )
    automation_notify(
        item["id"],
        f"{item['name']} queued",
        f"Position {eta['queue_position']}, estimated finish in {eta['finish_in_minutes']} min. "
        "Nothing starts until you dispatch or start it.",
        interface=interface,
    )
    return {
        "queued": True,
        "entry": entry,
        "eta": eta,
        "badge": automation_notification_badge(),
    }


def _automation_start_bot(item, interface, note=""):
    bots = _automation_bots_state()
    bot = {
        **bots[item["id"]],
        "status": "running",
        "progress_percent": 0,
        "eta_remaining_minutes": item["eta_minutes"],
        "started_at": _automation_now(),
        "finished_at": None,
        "heartbeat_at": _automation_now(),
        "primary_device": item["primary_device"],
        "interface": interface,
        "note": str(note or ""),
    }
    _automation_save_bot(bot)
    automation_console_log(
        "start",
        f"Bot started manually: {item['name']} on {item['device']} "
        f"(ETA {item['eta_minutes']} min, range {item['eta_range_minutes'][0]}-"
        f"{item['eta_range_minutes'][1]} min).",
        category=item["id"],
        interface=interface,
        eta_minutes=item["eta_minutes"],
    )
    automation_changelog_log(
        item["id"],
        f"{item['name']} started",
        f"Manual start via {interface}; primary device {item['primary_device']}, "
        f"load share {item['load_share_percent']}.",
        kind="start",
        interface=interface,
    )
    automation_notify(
        item["id"],
        f"{item['name']} running",
        f"ETA {item['eta_minutes']} min on {item['device']}.",
        interface=interface,
    )
    return bot


def automation_start_category(category, confirm=False, interface="ui", note=""):
    """Manual start. Starts immediately when its primary device has a free
    slot; otherwise the category is queued with position, ETA and reason.
    Other bots keep running in parallel."""
    _automation_require_confirm(confirm, "start_category")
    item = _automation_category_or_raise(category)
    bots = _automation_bots_state()
    if bots[item["id"]].get("status") == "running":
        return {
            "started": item,
            "already_running": True,
            "parallel": True,
            "bot": bots[item["id"]],
            "eta": automation_eta(item["id"]),
            "badge": automation_notification_badge(),
        }
    reason = _automation_block_reason(item, bots)
    if reason:
        queued = automation_enqueue(
            item["id"], confirm=True, note=note or reason, interface=interface
        )
        return {
            "started": None,
            "queued": True,
            "blocked_reason": reason,
            "category": item,
            "parallel": True,
            **queued,
        }
    queue = [e for e in _automation_queue_state() if e["category"] != item["id"]]
    _automation_save_queue(queue)
    bot = _automation_start_bot(item, interface, note)
    return {
        "started": item,
        "bot": bot,
        "parallel": True,
        "manual": True,
        "eta": automation_eta(item["id"]),
        "badge": automation_notification_badge(),
        "execution": "bot state registered; the category worker picks it up from automation-bots.json",
    }


def automation_queue_dispatch(confirm=False, interface="ui"):
    """Manual dispatch: start every queued bot that fits its device slot.
    Blocked bots stay queued with their reason; nothing is auto-started."""
    _automation_require_confirm(confirm, "queue_dispatch")
    started, blocked = [], []
    for entry in list(_automation_queue_state()):
        item = AUTOMATION_CATEGORY_BY_ID[entry["category"]]
        reason = _automation_block_reason(item)
        if reason:
            blocked.append(
                {
                    "category": item["id"],
                    "blocked_reason": reason,
                    "eta": automation_eta(item["id"]),
                }
            )
            continue
        _automation_save_queue(
            [e for e in _automation_queue_state() if e["category"] != item["id"]]
        )
        started.append(
            {
                "category": item["id"],
                "bot": _automation_start_bot(item, interface, entry.get("note", "")),
            }
        )
    if started or blocked:
        automation_console_log(
            "queue",
            f"Manual dispatch: started {[s['category'] for s in started]}, "
            f"still queued {[b['category'] for b in blocked]}.",
            interface=interface,
        )
    return {
        "started": started,
        "blocked": blocked,
        "parallel": True,
        "manual": True,
        "queue": automation_queue_read(),
        "badge": automation_notification_badge(),
    }


def automation_bot_update(
    category,
    status=None,
    progress_percent=None,
    eta_remaining_minutes=None,
    text="",
    image="",
    code="",
    language="",
    command="",
    tool="",
    interface="system",
    data=None,
):
    """Worker heartbeat/progress/finish report for one bot. Finishing never
    auto-starts the next queued category; it is returned as a suggestion."""
    item = _automation_category_or_raise(category)
    if status is not None and status not in AUTOMATION_BOT_STATUSES:
        raise ValueError(f"Status must be one of: {', '.join(AUTOMATION_BOT_STATUSES)}")
    bots = _automation_bots_state()
    bot = dict(bots[item["id"]])
    if status:
        bot["status"] = status
    if progress_percent is not None:
        bot["progress_percent"] = max(0, min(100, float(progress_percent)))
        if eta_remaining_minutes is None:
            eta_remaining_minutes = round(
                item["eta_minutes"] * (1 - bot["progress_percent"] / 100), 1
            )
    if eta_remaining_minutes is not None:
        bot["eta_remaining_minutes"] = max(0.0, float(eta_remaining_minutes))
    bot["heartbeat_at"] = _automation_now()
    bot["interface"] = interface
    if status in ("done", "failed", "stopped"):
        bot["finished_at"] = _automation_now()
        bot["eta_remaining_minutes"] = 0
        if status == "done":
            bot["progress_percent"] = 100
    _automation_save_bot(bot)
    kind = {"done": "done", "failed": "error", "stopped": "warning"}.get(
        status, "progress"
    )
    if image:
        kind = "image"
    elif code:
        kind = "code"
    elif command:
        kind = "cli"
    elif tool:
        kind = "mcp"
    event = automation_console_log(
        kind,
        text
        or f"{item['name']} bot: {bot['status']}"
        + (
            f" {bot['progress_percent']}%"
            if bot.get("progress_percent") is not None
            else ""
        ),
        image=image,
        category=item["id"],
        code=code,
        language=language,
        command=command,
        tool=tool,
        percent=bot.get("progress_percent"),
        eta_minutes=bot.get("eta_remaining_minutes"),
        interface=interface,
        data=data,
    )
    next_queued = None
    if status in ("done", "failed", "stopped"):
        automation_changelog_log(
            item["id"],
            f"{item['name']} {status}",
            text,
            kind=status,
            interface=interface,
            data=data,
        )
        automation_notify(
            item["id"],
            f"{item['name']} {status}",
            text,
            level="error" if status == "failed" else "info",
            interface=interface,
        )
        queue = _automation_queue_state()
        if queue:
            nxt = AUTOMATION_CATEGORY_BY_ID[queue[0]["category"]]
            next_queued = {
                "category": nxt["id"],
                "name": nxt["name"],
                "eta": automation_eta(nxt["id"]),
                "rule": "suggestion only; press Start or Dispatch to run it (manual-only)",
            }
    return {
        "bot": bot,
        "event": event,
        "next_queued_suggestion": next_queued,
        "auto_started_next": False,
        "badge": automation_notification_badge(),
    }


def automation_stop_category(category, confirm=False, interface="ui"):
    _automation_require_confirm(confirm, "stop_category")
    item = _automation_category_or_raise(category)
    result = automation_bot_update(
        item["id"],
        status="stopped",
        text=f"{item['name']} stopped manually.",
        interface=interface,
    )
    return {"stopped": item["id"], **result}


def automation_load_distribution():
    bots = _automation_bots_state()
    queue = _automation_queue_state()
    running = _automation_running_by_device(bots)
    devices = {}
    for device_id, device in AUTOMATION_DEVICES.items():
        categories = [
            c["id"] for c in AUTOMATION_CATEGORIES if c["primary_device"] == device_id
        ]
        load = {}
        for item in AUTOMATION_CATEGORIES:
            if bots[item["id"]].get("status") == "running":
                for share_device, percent in item["load_share_percent"].items():
                    load[share_device] = load.get(share_device, 0) + percent
        devices[device_id] = {
            **device,
            "categories": categories,
            "running_bots": [b["category"] for b in running[device_id]],
            "free_slots": max(0, device["max_parallel"] - len(running[device_id])),
            "queued_bots": [
                e["category"]
                for e in queue
                if AUTOMATION_CATEGORY_BY_ID[e["category"]]["primary_device"]
                == device_id
            ],
            "current_load_share_percent": load.get(device_id, 0),
            "blocked_by_gpu_lock": bool(
                device["gpu_lock_blocks"] and gpu_lock().get("active")
            ),
        }
    return {
        "devices": devices,
        "gpu_lock_active": bool(gpu_lock().get("active")),
        "parallel_bots": True,
        "rule": "CPU bots (archive, vault, downloads, report, maintenance, self-config) run parallel to the "
        "single NVIDIA bot (feedback, experiments, examples, LoRA, bench, video); iGPU carries "
        "router/embeddings. A finished bot frees its device slot for the next manual dispatch.",
        "placement": {
            c["id"]: {
                "primary_device": c["primary_device"],
                "load_share_percent": c["load_share_percent"],
                "optional_devices": c["optional_devices"],
            }
            for c in AUTOMATION_CATEGORIES
        },
    }


def _automation_due_categories():
    """Reminder-only due list. Due raises the badge; it never starts work."""
    thresholds = (("daily", 1), ("tue/thu/sun", 3), ("weekly", 7))
    due = []
    bots = _automation_bots_state()
    for item in AUTOMATION_CATEGORIES:
        interval = item["interval"].lower()
        days = next((d for key, d in thresholds if key in interval), None)
        if days is None or bots[item["id"]].get("status") in ("running", "queued"):
            continue
        changelog = automation_changelog_read(1, item["id"])
        last = changelog[-1].get("unix") if changelog else None
        if last is None:
            due.append(
                {
                    "category": item["id"],
                    "name": item["name"],
                    "reason": f"reminder: {item['interval']}, never run yet",
                }
            )
        elif _time.time() - float(last) > days * 86400:
            due.append(
                {
                    "category": item["id"],
                    "name": item["name"],
                    "reason": f"reminder: {item['interval']}, last run over {days} day(s) ago",
                }
            )
    return due


def automation_notification_badge():
    notifications = automation_notifications_read(0)
    unread = sum(1 for row in notifications if not row.get("read"))
    bots = _automation_bots_state()
    queue = _automation_queue_state()
    blocked = [b["category"] for b in bots.values() if b.get("status") == "blocked"]
    failed = [b["category"] for b in bots.values() if b.get("status") == "failed"]
    due = _automation_due_categories()
    # Actionable items only; unread notifications are reported separately
    # so a queued bot is not counted twice (queue entry + its notification).
    count = len(queue) + len(blocked) + len(failed) + len(due)
    return {
        "count": count,
        "show": count > 0,
        "label": f"🔔 {count}" if count else "",
        "unread_notifications": unread,
        "queued": len(queue),
        "running": sum(1 for b in bots.values() if b.get("status") == "running"),
        "blocked": blocked,
        "failed": failed,
        "due_reminders": due,
        "rule": "Badge = queued + blocked + failed + due reminders (unread notifications are "
        "listed separately, not double-counted). Reminders never start anything (manual-only).",
    }


def automation_categories():
    bots = _automation_bots_state()
    queue = _automation_queue_state()
    positions = {entry["category"]: index + 1 for index, entry in enumerate(queue)}
    out = []
    for item in AUTOMATION_CATEGORIES:
        console = automation_console_read(50, item["id"])
        out.append(
            {
                **item,
                "paths": automation_category_paths(item["id"]),
                "bot_state": bots[item["id"]],
                "status": bots[item["id"]].get("status"),
                "queue_position": positions.get(item["id"]),
                "eta": automation_eta(item["id"]),
                "blocked_reason": _automation_block_reason(item, bots),
                "console": console,
                "console_images": [row["image"] for row in console if row.get("image")],
                "console_code": [row for row in console if row.get("kind") == "code"],
                "changelog": automation_changelog_read(50, item["id"]),
                "manual_start_only": True,
                "auto_start": False,
                "parallel_bots": True,
            }
        )
    return {
        "categories": out,
        "count": len(out),
        "manual_start_only": True,
        "auto_start": False,
        "parallel_bots": True,
        "policy": automation_manual_only_policy(),
        "load_distribution": automation_load_distribution(),
        "queue": automation_queue_read(),
        "eta": automation_eta(),
        "notification_badge": automation_notification_badge(),
        "console_event_kinds": AUTOMATION_CONSOLE_EVENT_KINDS,
    }


def automation_page_data():
    categories = automation_categories()
    tasks = [
        {
            "id": item["id"],
            "name": item["name"],
            "windows_task": item["windows_task"],
            "interval": item["interval"],
            "recommended": item["recommended"],
            "eta_minutes": item["eta_minutes"],
            "device": item["device"],
            "primary_device": item["primary_device"],
            "status": item["status"],
            "queue_position": item["queue_position"],
            "manual_start_only": True,
        }
        for item in categories["categories"]
    ]
    badge = categories["notification_badge"]
    return {
        "manual_start_only": True,
        "auto_start": False,
        "parallel_bots": True,
        "notification_badge": badge["count"],
        "notification": badge,
        "tasks": tasks,
        "categories": categories["categories"],
        "total_eta_minutes": sum(t["eta_minutes"] for t in tasks),
        "parallel_eta_minutes": categories["eta"]["parallel_makespan_minutes"],
        "queue": categories["queue"],
        "bots": automation_bots_read(),
        "load_distribution": categories["load_distribution"],
        "policy": categories["policy"],
        "console_event_kinds": AUTOMATION_CONSOLE_EVENT_KINDS,
        "changelog": automation_changelog_read(100),
        "console": automation_console_read(200),
        "vault": (str(Path.home()) + "\\Obsidian\\QwenArchiv"),
        "plans": [
            "OMP/Llama",
            "AI Suite",
            "Downloads/Obsidian",
            "Tags/characters",
            "Bench/chains",
            "Orchestrator",
            "Video",
            "Archive",
        ],
        "open_work": "all planned learning, experiments, vault/archive and bench work is collected here; "
        "nothing starts until user presses Start",
    }


def automation_start(task_name, confirm=False, interface="ui"):
    """Legacy entry point: start by task/category name or id, manual-only."""
    _automation_require_confirm(confirm, "start")
    item = _automation_category_or_raise(task_name)
    result = automation_start_category(item["id"], confirm=True, interface=interface)
    return {
        **result,
        "started": task_name if result.get("started") else None,
        "category": item,
        "queued": bool(result.get("queued")),
        "manual": True,
        "eta_minutes": item["eta_minutes"],
    }


# --- Unified image pipeline parity wrappers ---------------------------------
# unified-image-pipeline.py stays the execution program; these wrappers expose
# it through the shared core so UI, CLI, MCP and API use identical actions.
# Reads/plans never touch the GPU. Writes require explicit confirm=True.
# Install additionally requires a free GPU lock (checked here and again in
# the pipeline module itself).
_PIPELINE_MODULE = None


def _load_pipeline_module():
    global _PIPELINE_MODULE
    candidates = [
        PIPELINE_PATH,
        Path(__file__).resolve().parent / "unified-image-pipeline.py",
    ]
    path = next((candidate for candidate in candidates if candidate.exists()), None)
    if path is None:
        return None
    if _PIPELINE_MODULE is None:
        spec = importlib.util.spec_from_file_location("unified_image_pipeline", path)
        module = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = module  # dataclasses resolve their module namespace
        spec.loader.exec_module(module)
        _PIPELINE_MODULE = module
    module = _PIPELINE_MODULE
    # Point the execution program at the core's (possibly test-patched) paths.
    module.STACK = STACK
    module.GPU_LOCK = GPU_LOCK_PATH
    module.RUN_ROOT = PIPELINE_RUN_ROOT
    module.BENCH_ROOT = PIPELINE_BENCH_ROOT
    module.PRESET_STORE = PIPELINE_PRESET_STORE
    module.FEEDBACK_LOG = FEEDBACK_PATH
    return module


def _require_pipeline():
    module = _load_pipeline_module()
    if module is None:
        raise FileNotFoundError(
            f"unified-image-pipeline.py not found at {PIPELINE_PATH}"
        )
    return module


def pipeline_plan():
    module = _load_pipeline_module()
    stages = [dict(vars(stage)) for stage in module.PIPELINE] if module else []
    return {
        "available": module is not None,
        "module": str(PIPELINE_PATH),
        "stages": stages,
        "stage_count": len(stages),
        "repos": dict(module.REPOS) if module else {},
        "optional_toggles": [
            name for name, _code in getattr(module, "OPTIONAL_TOGGLES", [])
        ]
        if module
        else [],
        "score_dimensions": dict(getattr(module, "SCORE_DIMENSIONS", {}))
        if module
        else {},
        "ai_config_authority": dict(module.AI_CONFIG_AUTHORITY) if module else {},
        "repixel_bench": dict(module.REPIXEL_BENCH) if module else {},
        "final_upscale_plan": final_upscale_plan(),
        "model_settings_plan": model_settings_plan(),
        "gpu_lock": gpu_lock(),
        "execution": "plan only; generation/install require explicit confirmation and a free GPU lock",
    }


def pipeline_experiment_plan(preset_name="current", variable="", candidate=""):
    return _require_pipeline().experiment_plan(preset_name, variable, candidate)


def pipeline_feedback_analyze(limit=500):
    return _require_pipeline().analyze_feedback(int(limit))


def pipeline_install(confirm=False):
    if confirm is not True:
        raise PermissionError("Pipeline install requires explicit confirmation.")
    require_gpu_unlocked("pipeline install")
    return _require_pipeline().install(allow_gpu_lock=False)


def _pipeline_run_path(run):
    text = str(run or "").strip()
    if not text:
        raise ValueError("run id or run folder is required")
    path = Path(text)
    if path.is_absolute():
        return path
    if "/" in text or "\\" in text:
        raise ValueError(
            f"Relative paths are not accepted here, use a plain id: {text}"
        )
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", text) or text in {".", ".."}:
        raise ValueError(f"Invalid pipeline run id: {text}")
    return PIPELINE_RUN_ROOT / text


def pipeline_run_create(run_id, prompt="", tags=None, config=None, confirm=False):
    if confirm is not True:
        raise PermissionError("Creating a pipeline run requires explicit confirmation.")
    run_path = _pipeline_run_path(run_id)
    created = _require_pipeline().create_run(
        run_path.name, prompt or "", list(tags or []), dict(config or {})
    )
    return {
        "run_id": run_path.name,
        "run": str(created),
        "manifest": str(created / "manifest.json"),
    }


def pipeline_stage_record(
    run, stage_name, image, seconds=None, notes="", confirm=False
):
    if confirm is not True:
        raise PermissionError(
            "Recording a pipeline stage requires explicit confirmation."
        )
    module = _require_pipeline()
    if stage_name not in {stage.name for stage in module.PIPELINE}:
        raise ValueError(f"Unknown pipeline stage: {stage_name}")
    image_path = Path(str(image or ""))
    if not image_path.exists():
        raise FileNotFoundError(f"Stage image not found: {image_path}")
    return module.record_stage(
        _pipeline_run_path(run), stage_name, image_path, seconds, notes or ""
    )


def pipeline_feedback_bundle(run, rating, good_text="", bad_text="", confirm=False):
    if confirm is not True:
        raise PermissionError(
            "Saving pipeline feedback requires explicit confirmation."
        )
    bundle = _require_pipeline().save_feedback_and_bundle(
        _pipeline_run_path(run), rating, good_text or "", bad_text or ""
    )
    return {
        "run": str(_pipeline_run_path(run)),
        "bundle": str(bundle),
        "rating": rating,
        "analysis_status": "pending_idle_analysis",
    }


def pipeline_preset_promote(name, config=None, evidence="", confirm=False):
    if confirm is not True:
        raise PermissionError(
            "Promoting a pipeline preset requires explicit confirmation."
        )
    if not str(name or "").strip():
        raise ValueError("preset name is required")
    return _require_pipeline().promote_preset(name, dict(config or {}), evidence)


def pipeline_preset_rollback(name, confirm=False):
    if confirm is not True:
        raise PermissionError(
            "Rolling back a pipeline preset requires explicit confirmation."
        )
    if not str(name or "").strip():
        raise ValueError("preset name is required")
    return _require_pipeline().rollback_preset(name)


def _pipeline_bench_summary(plan, include_combinations=False):
    summary = {
        key: plan.get(key)
        for key in (
            "schema",
            "bench_id",
            "seed",
            "prompt_builder",
            "config",
            "toggles",
            "mandatory_stages",
            "coupled_downsamples",
            "named_variants",
            "eta",
            "scoring",
            "execution",
            "learning_bundle",
            "ranking",
            "eta_calibration",
        )
    }
    summary["combination_count"] = len(plan.get("combinations") or [])
    summary["first_combinations"] = [
        {
            key: combo.get(key)
            for key in (
                "combination_id",
                "enabled",
                "disabled",
                "omitted_count",
                "is_baseline_full_pipeline",
                "final_size",
                "eta_seconds",
                "status",
            )
        }
        for combo in (plan.get("combinations") or [])[:12]
    ]
    if include_combinations:
        summary["combinations"] = plan.get("combinations") or []
    return summary


def pipeline_bench_plan(
    prompt_spec=None, tags=None, config=None, include_combinations=False
):
    plan = _require_pipeline().build_bench_plan(
        prompt_spec or {}, list(tags or []), dict(config or {})
    )
    return _pipeline_bench_summary(plan, include_combinations)


def pipeline_combinations(config=None, include_combinations=False):
    module = _require_pipeline()
    combos = module.generate_ablation_combinations(dict(config or {}))
    result = {
        "seed": module.SEED,
        "combination_count": len(combos),
        "named_variants": module.named_variants(combos),
        "eta": module.bench_eta(combos),
        "first_combinations": [
            {
                key: combo.get(key)
                for key in ("combination_id", "disabled", "final_size", "eta_seconds")
            }
            for combo in combos[:12]
        ],
    }
    if include_combinations:
        result["combinations"] = combos
    return result


def pipeline_prompt_build(prompt_spec=None, tags=None):
    return _require_pipeline().build_ai_prompt(prompt_spec or {}, list(tags or []))


def pipeline_stage_plan(enabled=None, config=None):
    module = _require_pipeline()
    stages = module.build_stage_plan(
        set(enabled) if enabled is not None else None, dict(config or {})
    )
    return {
        "enabled": sorted(enabled)
        if enabled is not None
        else list(module.TOGGLE_NAMES),
        "stages": stages,
        "stage_names": [stage["name"] for stage in stages],
        "final_size": stages[-1]["output_size"] if stages else None,
        "eta_seconds": round(sum(stage.get("eta_seconds", 0) for stage in stages), 1),
    }


def pipeline_score(scores=None, user_verdict=""):
    return _require_pipeline().score_combination(dict(scores or {}), user_verdict or "")


def pipeline_rank(combinations=None):
    return _require_pipeline().rank_combinations(list(combinations or []))


def _pipeline_bench_path(bench):
    text = str(bench or "").strip()
    if not text:
        raise ValueError("bench id or bench folder is required")
    path = Path(text)
    if path.is_absolute():
        return path
    if "/" in text or "\\" in text:
        raise ValueError(
            f"Relative paths are not accepted here, use a plain id: {text}"
        )
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", text) or text in {".", ".."}:
        raise ValueError(f"Invalid pipeline bench id: {text}")
    return PIPELINE_BENCH_ROOT / text


def pipeline_bench_write(prompt_spec=None, tags=None, config=None, confirm=False):
    if confirm is not True:
        raise PermissionError(
            "Writing a pipeline bench plan requires explicit confirmation."
        )
    module = _require_pipeline()
    plan = module.build_bench_plan(
        prompt_spec or {}, list(tags or []), dict(config or {})
    )
    bench_dir = module.write_bench_plan(plan, root=PIPELINE_BENCH_ROOT)
    return {
        "bench_id": plan["bench_id"],
        "bench_dir": str(bench_dir),
        **_pipeline_bench_summary(plan),
    }


def pipeline_bench_read(bench):
    module = _require_pipeline()
    bench_dir = _pipeline_bench_path(bench)
    plan = module.load_bench(bench_dir)
    nxt = module.next_combination(plan)
    return {
        "bench_dir": str(bench_dir),
        **_pipeline_bench_summary(plan),
        "next_combination": (nxt or {}).get("combination_id"),
    }


def pipeline_bench_mark(
    bench,
    combination_id,
    stage_seconds=None,
    scores=None,
    user_verdict="",
    learning_bundle="",
    failed=False,
    confirm=False,
):
    if confirm is not True:
        raise PermissionError(
            "Marking a pipeline bench result requires explicit confirmation."
        )
    return _require_pipeline().mark_combination_result(
        _pipeline_bench_path(bench),
        combination_id,
        stage_seconds,
        scores,
        user_verdict or "",
        learning_bundle or "",
        bool(failed),
    )


def pipeline_bench_bundle(bench, confirm=False):
    if confirm is not True:
        raise PermissionError(
            "Creating a bench learning bundle requires explicit confirmation."
        )
    bundle = _require_pipeline().create_bench_learning_bundle(
        _pipeline_bench_path(bench)
    )
    return {"bench_dir": str(_pipeline_bench_path(bench)), "bundle": str(bundle)}
