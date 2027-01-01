"""System Assistant for AI Suite.

Maintenance, updates, config migration and self-configuration planning.
English source language. Dry-run by default. No GPU work, no downloads,
no deletion and no process control are executed by this module.
"""

from __future__ import annotations

import argparse
import json
from dataclasses import asdict, dataclass
from typing import Any

DEFAULT_SEED = 42
OBSIDIAN_REQUIRED = True
PAID_CIVITAI_IDS = {118111, 897413, 2257360, 720280, 3081585}


@dataclass(frozen=True)
class Program:
    id: str
    name: str
    role: str
    discovery: tuple[str, ...]
    config_paths: tuple[str, ...]
    update_source: str
    migration: str
    gpu_heavy: bool = False


PROGRAMS: dict[str, Program] = {
    "ai-suite": Program(
        "ai-suite",
        "AI Suite Manager",
        "central manager and Jarvis hub",
        ("AI-Suite-WebUI.py", "Start-AI-Suite.py"),
        ("suite-settings.json", "suite-actions.json", "program-registry.json"),
        "local release / repository check",
        "settings, actions, presets, audit schema",
    ),
    "omp-studio": Program(
        "omp-studio",
        "OMP Studio",
        "coding and workspaces; only one part of AI Suite",
        (".omp/agent/config.yml", ".omp/agent/models.yml"),
        ("config.yml", "models.yml", "RULES.md", "APPEND_SYSTEM.md"),
        "OMP canary channel",
        "roles, rules, model registry, thinking settings",
    ),
    "locally-uncensored": Program(
        "locally-uncensored",
        "Locally Uncensored",
        "chat and trainer; models load only on click/selection",
        ("AppData/Roaming/locally-uncensored/config.json",),
        ("config.json",),
        "application update check",
        "orchestrator endpoint, ComfyUI path, trainer settings",
    ),
    "llama-cpp": Program(
        "llama-cpp",
        "llama.cpp Router",
        "17 GGUF models, CUDA RTX + Vulkan1 Intel, sleep-idle 30 s",
        ("llama-server.exe", "models.ini", "models-lu.ini"),
        ("models.ini", "models-lu.ini"),
        "ggml-org/llama.cpp releases",
        "both OMP and LU profiles together; never change only one mode",
        True,
    ),
    "orchestrator": Program(
        "orchestrator",
        "Orchestrator auto",
        "small iGPU chat first, escalate to Qwen4 when needed",
        ("orchestrator.py", "orchestrator-spec.yml"),
        ("orchestrator-spec.yml", "tool-registry.yml"),
        "local stack version",
        "task presets, routing thresholds, guard/PII marking",
    ),
    "comfyui": Program(
        "comfyui",
        "ComfyUI",
        "image/video generation, MOSS B2, Krea2, batch prompt encoding",
        ("ComfyUI/main.py", "custom_nodes"),
        ("extra_model_paths.yaml", "user/default/comfy.settings.json"),
        "ComfyUI and custom-node repositories",
        "flags --cache-classic --disable-pinned-memory --reserve-vram 1.5; restart only after GPU lock release",
        True,
    ),
    "artcraft": Program(
        "artcraft",
        "ArtCraft",
        "20 media/document apps through CLI/MCP inside Media Studio",
        ("artcraft-launcher.exe", "craft-ai-mcp.exe"),
        ("launcher settings", "per-app settings"),
        "ArtCraft Launcher update check",
        "per-app CLI/MCP registration; no separate Media Studio block",
    ),
    "blender": Program(
        "blender",
        "Blender",
        "3D models/textures inside Media Studio; newest installed version wins",
        ("Blender Foundation/Blender */blender.exe",),
        (
            "%APPDATA%/Blender Foundation/Blender/<version>/config",
            "%APPDATA%/Blender Foundation/Blender/<version>/scripts",
        ),
        "Blender Foundation releases",
        "copy preferences/startup/keymaps/addons/presets/scripts from previous version; keep old versions; test addon compatibility first",
        True,
    ),
    "unsloth": Program(
        "unsloth",
        "Unsloth Studio",
        "LoRA/QLoRA and character training, manual start, GPU lock",
        (".unsloth/studio", "bin/unsloth.exe"),
        ("studio settings", "trainer presets"),
        "Unsloth Studio update check",
        "trainer presets, datasets, exports; API remains planned until verified",
        True,
    ),
    "obsidian": Program(
        "obsidian",
        "Obsidian QwenArchiv",
        "mandatory long-term memory, archive and model knowledge",
        ("Obsidian/QwenArchiv", "Knowledge/Apps"),
        ("vault settings", "importer/index configuration"),
        "Obsidian update check",
        "vault/index migration only after index test; never delete old vault without explicit decision",
    ),
}

MAINTENANCE_AREAS = {
    "discovery": "find installed programs/models on all SSD locations before assuming fixed paths",
    "health": "check versions, paths, ports, config drift, GPU lock, RAM/VRAM headroom and stale entries",
    "updates": "find updates, show changelog/risk, migrate configs/addons after confirmation, keep old version for rollback",
    "migration": "copy configs to the new version/location, never overwrite existing files silently, verify, then switch active pointer",
    "self_config": "add a model/app from a link: manufacturer page, exact files, support files, free/paid check, placement, registration, Obsidian note, manual Seed-42 bench",
    "repair": "diagnose first from documentation/GitHub/manufacturer pages; smallest verified fix; backup before change; rollback plan",
    "cleanup": "inventory first with path, size, retained copy and OMP/LU access; deletion only after explicit user decision",
}

MODEL_PLACEMENT = {
    "gguf_llm": "models/llm/<model>/ plus mmproj/chat-template/tokenizer/adapter support files",
    "diffusion_safetensors": "models/comfyui/diffusion_models/",
    "checkpoint": "models/comfyui/checkpoints/",
    "lora": "models/comfyui/loras/<base>/",
    "text_encoder": "models/comfyui/text_encoders/",
    "vae": "models/comfyui/vae/",
    "controlnet": "models/comfyui/controlnet/",
    "upscale": "models/comfyui/upscale_models/",
    "embedding": "models/comfyui/embeddings/ or router GGUF embedding model",
    "character_3d": "qwen4-stack/character-3d/",
    "obsidian_note": "QwenArchiv/Knowledge/Models/ or Knowledge/Apps/",
}

ACTIONS = [
    {
        "id": "system.discover",
        "safety": "read",
        "interfaces": ["ui", "cli", "mcp", "api"],
    },
    {
        "id": "system.health",
        "safety": "read",
        "interfaces": ["ui", "cli", "mcp", "api"],
    },
    {
        "id": "system.check_updates",
        "safety": "read",
        "interfaces": ["ui", "cli", "mcp", "api"],
    },
    {
        "id": "system.plan_update",
        "safety": "read",
        "interfaces": ["ui", "cli", "mcp", "api"],
    },
    {
        "id": "system.apply_update",
        "safety": "confirm",
        "interfaces": ["ui", "cli", "mcp", "api"],
    },
    {
        "id": "system.plan_migration",
        "safety": "read",
        "interfaces": ["ui", "cli", "mcp", "api"],
    },
    {
        "id": "system.apply_migration",
        "safety": "confirm",
        "interfaces": ["ui", "cli", "mcp", "api"],
    },
    {
        "id": "system.self_config_plan",
        "safety": "read",
        "interfaces": ["ui", "cli", "mcp", "api"],
    },
    {
        "id": "system.self_config_apply",
        "safety": "confirm",
        "interfaces": ["ui", "cli", "mcp", "api"],
    },
    {
        "id": "system.cleanup_inventory",
        "safety": "read",
        "interfaces": ["ui", "cli", "mcp", "api"],
    },
    {
        "id": "system.rollback_plan",
        "safety": "read",
        "interfaces": ["ui", "cli", "mcp", "api"],
    },
    {
        "id": "system.obsidian_note_plan",
        "safety": "read",
        "interfaces": ["ui", "cli", "mcp", "api"],
    },
]


def _program(program_id: str) -> Program:
    try:
        return PROGRAMS[program_id]
    except KeyError as exc:
        raise ValueError(f"unknown program: {program_id}") from exc


def discover_plan(root: str | None = None) -> dict[str, Any]:
    """Return a read-only SSD discovery plan; this function does not scan."""
    return {
        "dry_run": True,
        "root": root or "all local drives",
        "programs": [asdict(p) for p in PROGRAMS.values()],
        "rules": [
            "prefer an existing installation over a new download",
            "newest Blender version wins; older versions remain installed",
            "record the discovered path; generate configs from local paths",
            "final behaviour must match user's configuration on another PC",
            "Obsidian QwenArchiv is mandatory for AI Suite",
        ],
    }


def health_plan(program_id: str | None = None) -> dict[str, Any]:
    programs = [PROGRAMS[program_id]] if program_id else list(PROGRAMS.values())
    if program_id:
        _program(program_id)
    return {
        "dry_run": True,
        "checks": [
            "installed path and version",
            "config files present and parseable",
            "ports/endpoints if applicable",
            "GPU lock state before GPU-heavy work",
            "RAM/VRAM headroom",
            "stale model/program entries",
            "OMP and LU profiles consistent",
            "Obsidian note present",
        ],
        "programs": [p.id for p in programs],
        "seed": DEFAULT_SEED,
    }


def update_plan(program_id: str, target_version: str | None = None) -> dict[str, Any]:
    program = _program(program_id)
    return {
        "dry_run": True,
        "program": asdict(program),
        "target_version": target_version or "latest verified",
        "steps": [
            f"check update source: {program.update_source}",
            "read changelog and known issues before installing",
            "inventory current version, configs, addons and support files",
            "back up configs; install beside the old version when possible",
            f"migrate: {program.migration}",
            "run static/config tests, then a manual runtime test",
            "keep the old version and a rollback pointer; delete nothing",
            "write the result and version history to Obsidian",
        ],
        "requires_confirmation": True,
        "gpu_lock_required": program.gpu_heavy,
    }


def migration_plan(program_id: str, source: str, target: str) -> dict[str, Any]:
    program = _program(program_id)
    return {
        "dry_run": True,
        "program": program.id,
        "source": source,
        "target": target,
        "config_paths": list(program.config_paths),
        "steps": [
            "inventory source and target; list sizes and existing target files",
            "never overwrite an existing target file silently",
            "copy configs/addons/presets/scripts; originals remain untouched",
            "test compatibility in the target version before switching",
            "switch only the active pointer/executable after verification",
            "keep the source version for rollback; delete nothing",
            "record source, target, copied items and failures in Obsidian",
        ],
        "requires_confirmation": True,
    }


def self_config_plan(
    url: str, kind: str = "model", civitai_id: int | None = None
) -> dict[str, Any]:
    if kind not in {"model", "app", "lora", "encoder", "workflow"}:
        raise ValueError(f"unknown kind: {kind}")
    paid_blocked = civitai_id in PAID_CIVITAI_IDS if civitai_id is not None else False
    return {
        "dry_run": True,
        "url": url,
        "kind": kind,
        "civitai_id": civitai_id,
        "paid_blocked": paid_blocked,
        "steps": [
            "open the manufacturer page first (civitai.red for safetensors, official repo for software/GGUF)",
            "verify exact files, licence, free/paid status, base compatibility, trigger, dials and support files",
            "check SSD discovery and model knowledge so nothing is downloaded twice",
            "offer the download and wait for confirmation; paid content stays excluded",
            "download with resume/parallel chunks for large files; verify size and hash/header",
            "place files according to MODEL_PLACEMENT and sort existing files on disk",
            "register tag/module/chain/preset/router entry and UI/CLI/MCP/API action parity",
            "save the original source page and a machine-readable note in Obsidian",
            f"benchmark manually with Seed {DEFAULT_SEED} against the baseline; promote only on evidence",
            "keep rollback and never delete presets or replaced files without a separate decision",
        ],
        "placement": MODEL_PLACEMENT,
        "obsidian_required": OBSIDIAN_REQUIRED,
        "seed": DEFAULT_SEED,
        "requires_confirmation": True,
    }


def missing_capability_plan(capability: str) -> dict[str, Any]:
    """Example: user asks for gaping but no suitable model is installed."""
    return {
        "dry_run": True,
        "capability": capability,
        "steps": [
            "search installed LoRAs, tags, chains and Obsidian model knowledge first",
            "include indirect support, not only exact-name matches",
            "if nothing fits, present free candidates with base, size, trigger and licence",
            "after confirmation, download, place in loras/<base>, register tag/module/chain",
            "write the Obsidian note and benchmark manually with Seed 42 against the baseline",
        ],
        "paid_content_excluded": True,
        "obsidian_required": True,
    }


def cleanup_inventory_plan(paths: list[str] | None = None) -> dict[str, Any]:
    return {
        "dry_run": True,
        "paths": paths or [],
        "inventory_fields": [
            "path",
            "size_gb",
            "contents",
            "retained_copy",
            "omp_access",
            "lu_access",
            "reason",
        ],
        "rule": "inventory first; user decides; this module never deletes",
    }


def apply_plan(
    action_id: str, *, confirm: bool = False, dry_run: bool = True
) -> dict[str, Any]:
    """Gate for future execution. This module intentionally executes nothing."""
    known = {a["id"] for a in ACTIONS}
    if action_id not in known:
        raise ValueError(f"unknown action: {action_id}")
    if dry_run or not confirm:
        return {
            "action": action_id,
            "status": "planned",
            "executed": False,
            "reason": "dry-run default; explicit confirmation required",
        }
    return {
        "action": action_id,
        "status": "ready_for_manual_runtime_step",
        "executed": False,
        "reason": "static planning module; execution belongs to the confirmed Suite runtime action",
    }


def status() -> dict[str, Any]:
    return {
        "programs": len(PROGRAMS),
        "maintenance_areas": MAINTENANCE_AREAS,
        "actions": ACTIONS,
        "seed": DEFAULT_SEED,
        "obsidian_required": OBSIDIAN_REQUIRED,
        "gpu_work_executed": False,
        "deletion_executed": False,
    }


def self_test() -> dict[str, Any]:
    checks: list[bool] = []
    checks.append(len(PROGRAMS) == 10)
    checks.append(PROGRAMS["blender"].migration.find("previous version") >= 0)
    checks.append("both OMP and LU" in PROGRAMS["llama-cpp"].migration)
    checks.append(update_plan("blender")["requires_confirmation"] is True)
    checks.append(migration_plan("blender", "5.2", "5.3")["dry_run"] is True)
    checks.append(
        self_config_plan("https://example.invalid/model", civitai_id=118111)[
            "paid_blocked"
        ]
        is True
    )
    checks.append(self_config_plan("https://example.invalid/model")["seed"] == 42)
    checks.append(missing_capability_plan("gaping")["paid_content_excluded"] is True)
    checks.append(apply_plan("system.apply_update")["executed"] is False)
    checks.append(
        apply_plan("system.apply_update", confirm=True, dry_run=False)["executed"]
        is False
    )
    checks.append(all(a["interfaces"] == ["ui", "cli", "mcp", "api"] for a in ACTIONS))
    checks.append(status()["deletion_executed"] is False)
    return {"ok": all(checks), "checks": len(checks), "passed": sum(checks)}


def main() -> None:
    parser = argparse.ArgumentParser(
        description="AI Suite System Assistant planning module"
    )
    parser.add_argument(
        "command",
        choices=[
            "status",
            "discover",
            "health",
            "update",
            "migrate",
            "self-config",
            "missing",
            "cleanup",
            "self-test",
        ],
    )
    parser.add_argument("value", nargs="?", default=None)
    parser.add_argument("--target", default=None)
    args = parser.parse_args()

    if args.command == "status":
        result: Any = status()
    elif args.command == "discover":
        result = discover_plan(args.value)
    elif args.command == "health":
        result = health_plan(args.value)
    elif args.command == "update":
        result = update_plan(args.value or "ai-suite", args.target)
    elif args.command == "migrate":
        result = migration_plan(
            args.value or "blender", "previous", args.target or "newest"
        )
    elif args.command == "self-config":
        result = self_config_plan(args.value or "https://example.invalid/model")
    elif args.command == "missing":
        result = missing_capability_plan(args.value or "gaping")
    elif args.command == "cleanup":
        result = cleanup_inventory_plan([args.value] if args.value else [])
    else:
        result = self_test()
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
