# MCP stdio server for user's AI Suite.
# Static registry/profile reads never start programs or load models.
# GPU-heavy tools refuse to run while C:\AI\qwen4-stack\gpu-lock.json is active.
import importlib.util
import json
import os
import sys
from datetime import UTC, datetime
from pathlib import Path

import suite_operations as operations
from suite_guard import read_gpu_lock

STACK = Path(os.environ.get("SUITE_STACK_DIR") or Path(__file__).resolve().parent)
REGISTRY_PATH = STACK / "program-registry.json"
GPU_LOCK_PATH = STACK / "gpu-lock.json"
ACTIONS_PATH = STACK / "suite-actions.json"
SETTINGS_PATH = STACK / "suite-settings.json"
CAPABILITIES_PATH = STACK / "suite-capabilities.json"
I18N_PATH = STACK / "suite-i18n.json"
AUDIT_PATH = STACK / "suite-audit.jsonl"
OPENAPI_PATH = STACK / "suite-openapi.json"
CORE_PATH = Path(__file__).with_name("suite-core.py")
MODEL_ROOT = STACK.parent / "models" / "llm" / "qwen4-35b-a3b"
PROFILE_PATHS = {mode: MODEL_ROOT / f"models-{mode}.ini" for mode in ("omp", "lu")}
SCRIPT_TOOLS = operations.SCRIPTS


def availability(tool):
    return operations.availability(tool, Path(__file__).resolve().parent)


def load_core():
    spec = importlib.util.spec_from_file_location("suite_core", CORE_PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.REGISTRY_PATH = REGISTRY_PATH
    module.ACTIONS_PATH = ACTIONS_PATH
    module.SETTINGS_PATH = SETTINGS_PATH
    module.CAPABILITIES_PATH = CAPABILITIES_PATH
    module.I18N_PATH = I18N_PATH
    module.OPENAPI_PATH = OPENAPI_PATH
    module.AUDIT_PATH = AUDIT_PATH
    module.GPU_LOCK_PATH = GPU_LOCK_PATH
    return module


def load_json(path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"))
    except Exception as exc:
        return {**default, "error": str(exc), "path": str(path)}


def gpu_lock():
    return read_gpu_lock(GPU_LOCK_PATH)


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
    from suite_guard import runtime_settings

    data = load_json(
        SETTINGS_PATH,
        {
            "language": "en",
            "source_language": "en",
            "audit_log": True,
            "audit_include_content": False,
        },
    )
    return runtime_settings(data)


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


def load_capabilities():
    return load_core().load_capabilities()


def audit_action(action, status, error=None):
    try:
        if not load_settings().get("audit_log", True):
            return
        record = {
            "timestamp": datetime.now(UTC).isoformat(),
            "action": action,
            "interface": "mcp",
            "status": status,
            "gpu_lock_active": bool(gpu_lock().get("active")),
        }
        if error:
            record["error_type"] = type(error).__name__
        with AUDIT_PATH.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")
    except Exception:
        pass


def result_envelope(action, data=None, error=None):
    blocked = bool(error and "GPU lock active" in str(error))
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
            "interface": "mcp",
        },
    }


def tree_lines(node, depth=0):
    if not isinstance(node, dict):
        return []
    paths = node.get("paths") or {}
    mark = (
        "OK" if paths and all(Path(str(v)).exists() for v in paths.values()) else "--"
    )
    endpoint = f" · {node['endpoint']}" if node.get("endpoint") else ""
    safety = f" · {node['safety']}" if node.get("safety") else ""
    lines = [
        f"{'  ' * depth}- [{mark}] {node.get('name', node.get('id', '?'))} ({node.get('kind', '')}){endpoint}{safety}"
    ]
    for key, value in paths.items():
        exists = "exists" if Path(str(value)).exists() else "missing"
        lines.append(f"{'  ' * (depth + 1)}  {key}: {value} [{exists}]")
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
    return lines


def program_tree():
    lock = gpu_lock()
    lines = [
        f"GPU lock: {'ACTIVE' if lock.get('active') else 'inactive'}",
        str(lock.get("reason", "")),
        "",
    ]
    lines.extend(tree_lines(load_registry().get("tree") or {}))
    return "\n".join(lines)


def parse_ini(path):
    sections = {}
    current = None
    for raw in path.read_text(encoding="utf-8", errors="replace").splitlines():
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


def model_roles(node=None):
    roles = {}
    node = load_registry().get("tree") or {} if node is None else node
    if isinstance(node, dict):
        if isinstance(node.get("model_roles"), dict):
            roles.update(node["model_roles"])
        for child in node.get("children") or []:
            roles.update(model_roles(child))
    return roles


def llama_profiles(profile="omp"):
    profile = "lu" if str(profile).lower() == "lu" else "omp"
    path = PROFILE_PATHS[profile]
    roles = model_roles()
    lines = [f"Profile: {profile}", f"INI: {path}", ""]
    try:
        parsed = parse_ini(path)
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
            f"- {name}: {cfg.get('device', '?')} · ctx {cfg.get('ctx-size', '?')} · startup {cfg.get('load-on-startup', '?')} · sleep {cfg.get('sleep-idle-seconds', '?')}s · {', '.join(flags) or 'text'}"
        )
        lines.append(f"  role: {roles.get(name, '')}")
        lines.append(f"  model: {Path(cfg.get('model', '')).name}")
    return "\n".join(lines)


def call(name, args, interface="mcp"):
    from suite_commands import validate
    from suite_handlers import handlers

    action = next(
        (a for a in load_actions()["actions"] if a["interfaces"]["mcp"] == name), None
    )
    if not action or name == "planned":
        raise ValueError("Unknown tool")
    if interface not in {"mcp", "cli", "ui"}:
        raise PermissionError("Content cannot invoke a tool")
    validate(action, args)
    if name in SCRIPT_TOOLS:
        require_gpu_unlocked(name)
    state = availability(name)
    if state != "registered":
        raise PermissionError(state)
    common = handlers(load_core(), interface)
    if action["id"] in common:
        return common[action["id"]](args)
    raise ValueError(name)


TOOLS = [
    {
        "name": name,
        "description": description,
        "inputSchema": {
            "type": "object",
            "properties": {
                "category": {"type": "string"},
                "task_name": {"type": "string"},
                "note": {"type": "string"},
                "priority": {"type": "integer"},
                "mark_read": {"type": "boolean"},
                "status": {"type": "string"},
                "progress_percent": {"type": "number"},
                "eta_remaining_minutes": {"type": "number"},
                "image": {"type": "string"},
                "prompt_spec": {"type": "object"},
                "config": {"type": "object"},
                "include_combinations": {"type": "boolean"},
                "enabled": {"type": "array", "items": {"type": "string"}},
                "preset_name": {"type": "string"},
                "variable": {"type": "string"},
                "candidate": {"type": "string"},
                "scores": {"type": "object"},
                "user_verdict": {"type": "string"},
                "combinations": {"type": "array"},
                "bench": {"type": "string"},
                "combination_id": {"type": "string"},
                "stage_seconds": {"type": "object"},
                "failed": {"type": "boolean"},
                "run": {"type": "string"},
                "run_id": {"type": "string"},
                "stage_name": {"type": "string"},
                "seconds": {"type": "number"},
                "notes": {"type": "string"},
                "rating": {"type": "string"},
                "good_text": {"type": "string"},
                "bad_text": {"type": "string"},
                "name": {"type": "string"},
                "evidence": {"type": "string"},
                "stage_images": {"type": "array", "items": {"type": "string"}},
                "country": {"type": "string"},
                "country_mix": {"type": "string"},
                "learning_bundle": {"type": "string"},
                "prompt": {"type": "string"},
                "query": {"type": "string"},
                "preset": {"type": "string"},
                "profile": {"type": "string", "enum": ["omp", "lu"]},
                "id": {"type": "string"},
                "action_id": {"type": "string"},
                "text": {"type": "string"},
                "tags": {"type": "array", "items": {"type": "string"}},
                "characters": {"type": "array", "items": {"type": "string"}},
                "changes": {"type": "object"},
                "confirm": {"type": "boolean"},
                "filename": {"type": "string"},
                "presets": {"type": "object"},
                "url": {"type": "string"},
                "folder": {"type": "string"},
                "program": {"type": "string"},
                "action": {"type": "string"},
                "limit": {"type": "integer"},
            },
        },
    }
    for name, description in [
        (
            "health",
            "Static health while GPU lock is active; HTTP health only when unlocked.",
        ),
        (
            "list_actions",
            "List the shared UI/CLI/MCP action registry with safety and confirmation rules.",
        ),
        ("describe_action", "Describe one action from suite-actions.json by id."),
        ("settings_read", "Read Suite settings without changing them."),
        ("capabilities", "Read the capability and acceptance matrix."),
        (
            "translations_read",
            "Read the English source strings and translation registry.",
        ),
        ("openapi_read", "Read the planned localhost OpenAPI contract."),
        (
            "tags_catalog",
            "List the 102-entry tag catalog with categories and chain rules.",
        ),
        (
            "tags_build",
            "Build a tag and character chain configuration without generating an image.",
        ),
        (
            "settings_update",
            "Update validated Suite settings; explicit confirm=true is required.",
        ),
        (
            "self_config_plan",
            "Plan self-configuration from a Civitai, Hugging Face, GitHub or web link without downloading.",
        ),
        (
            "trainer_dataset_check",
            "Check a character trainer dataset folder without training.",
        ),
        (
            "program_control_plan",
            "Plan program start, stop, restart or status without executing it.",
        ),
        (
            "runtime_acceptance_plan",
            "Return the exact runtime acceptance commands and checks after quantization.",
        ),
        ("audit_read", "Read the content-free audit log."),
        ("maintenance_plan", "Return the incremental maintenance plan."),
        ("lustify_bench_plan", "Return the Lustify INT4 bench plan."),
        ("backup_plan", "Return the backup and restore plan."),
        (
            "diagnostics_read",
            "Read the diagnostics inventory with file sizes and hashes.",
        ),
        ("settings_export", "Export Suite settings to the qwen4-stack folder."),
        (
            "settings_import",
            "Import validated Suite settings; explicit confirm=true is required.",
        ),
        ("version_read", "Read Suite version information."),
        ("system_summary", "Read the static system summary."),
        ("changelog_read", "Read the Suite changelog."),
        ("open_items_read", "Read runtime-unverified and planned open items."),
        ("acceptance_checklist", "Read the structured acceptance checklist."),
        (
            "mode_switch_plan",
            "Plan an OMP, LU or Stop All mode switch with process warning.",
        ),
        (
            "mode_switch",
            "Switch AI mode after explicit confirmation; blocked by GPU lock.",
        ),
        (
            "router_check",
            "Check router models, orchestrator routing and scheduled tasks.",
        ),
        ("processes_check", "Check open AI processes before switching."),
        ("mode_auto_recommend", "Recommend OMP, LU or Stop All for a task or app."),
        ("scheduled_tasks_check", "Check scheduled AI tasks and verification command."),
        ("notification_plan", "Plan a Suite popup notification."),
        (
            "mode_state_read",
            "Read inferred AI mode state, policy, processes and history.",
        ),
        ("mode_history_read", "Read AI mode switch history from content-free audit."),
        ("mode_health_gate", "Read health checks before and after a mode switch."),
        ("mode_rollback_plan", "Plan rollback to the previous AI mode."),
        (
            "mode_preflight",
            "Preflight an AI mode switch with decision, popup and block reasons.",
        ),
        (
            "tags_package_plan",
            "Plan Visual-Studio-style tag packages, modules, conflicts, bases and weights.",
        ),
        (
            "tags_obsidian_discover",
            "Discover candidate tags/modules from Obsidian model notes.",
        ),
        (
            "tags_learning_plan",
            "Plan idle seed-42 LoRA/tag-chain learning with image analysis.",
        ),
        ("tags_memory_read", "Read learned tag-chain presets."),
        (
            "tags_interactions",
            "Read anatomy/state/pose dimensions, sequential synergies and pairwise module interactions.",
        ),
        (
            "tags_publisher_notes",
            "Read publisher incompatibility, fix and order notes from Obsidian.",
        ),
        (
            "characters_list",
            "List graphical character cards with preview, country, ethnicity, description, trigger and trained files.",
        ),
        ("presets_export", "Export chain presets to the qwen4-stack folder."),
        ("presets_import", "Import chain presets from the qwen4-stack folder."),
        ("gpu_lock", "Read the current GPU lock without touching the GPU."),
        (
            "program_tree",
            "Read the static AI Suite/OMP/LU/Unsloth/ComfyUI/llama.cpp program tree.",
        ),
        (
            "llama_profiles",
            "Read the OMP or LU llama.cpp INI profile, devices, roles and sleep-30 settings.",
        ),
        ("chat", "Orchestrator chat; blocked while GPU lock is active."),
        ("archive_search", "Hybrid archive search; blocked while GPU lock is active."),
        ("chain_presets", "List verified image chain presets."),
        ("run_chain", "Run an image chain; blocked while GPU lock is active."),
        ("classify_loras", "Classify LoRAs; blocked while GPU lock is active."),
        ("comfy_free", "Free ComfyUI VRAM; blocked while GPU lock is active."),
        (
            "list_models",
            "List current core image bases; Lustify INT4 is added only after its bench.",
        ),
        ("daily_report", "Run the daily report; blocked while GPU lock is active."),
        (
            "automation_page",
            "Read Automation page data. Safety: static_read; confirmation: none; GPU lock: allowed.",
        ),
        (
            "automation_categories",
            "List automation categories and bots. Safety: static_read; confirmation: none; GPU lock: allowed.",
        ),
        (
            "automation_console_read",
            "Read automation console. Safety: static_read; confirmation: none; GPU lock: allowed.",
        ),
        (
            "automation_changelog_read",
            "Read automation changelog. Safety: static_read; confirmation: none; GPU lock: allowed.",
        ),
        (
            "automation_notifications_read",
            "Read automation notifications. Safety: static_read; confirmation: explicit_user_action; GPU lock: allowed.",
        ),
        (
            "automation_bots_read",
            "Read automation bot states. Safety: static_read; confirmation: none; GPU lock: allowed.",
        ),
        (
            "automation_queue_read",
            "Read automation queue. Safety: static_read; confirmation: none; GPU lock: allowed.",
        ),
        (
            "automation_eta",
            "Read automation ETA. Safety: static_read; confirmation: none; GPU lock: allowed.",
        ),
        (
            "automation_badge",
            "Read automation notification badge. Safety: static_read; confirmation: none; GPU lock: allowed.",
        ),
        (
            "automation_policy",
            "Read automation manual-only policy. Safety: static_read; confirmation: none; GPU lock: allowed.",
        ),
        (
            "automation_load",
            "Read automation load distribution. Safety: static_read; confirmation: none; GPU lock: allowed.",
        ),
        (
            "automation_enqueue",
            "Queue an automation category. Safety: program_control; confirmation: explicit_confirmation; GPU lock: allowed_queue_only.",
        ),
        (
            "automation_start_category",
            "Start an automation category bot. Safety: program_control; confirmation: explicit_confirmation; GPU lock: blocked_for_nvidia_bots.",
        ),
        (
            "automation_queue_dispatch",
            "Dispatch queued automation bots. Safety: program_control; confirmation: explicit_confirmation; GPU lock: blocked_for_nvidia_bots.",
        ),
        (
            "automation_stop_category",
            "Stop an automation category bot. Safety: program_control; confirmation: explicit_confirmation; GPU lock: allowed.",
        ),
        (
            "automation_bot_update",
            "Report automation bot progress. Safety: program_control; confirmation: explicit_user_action; GPU lock: allowed.",
        ),
        (
            "automation_start",
            "Start an automation task by name. Safety: program_control; confirmation: explicit_confirmation; GPU lock: blocked_for_nvidia_bots.",
        ),
        (
            "pipeline_plan",
            "Read unified image pipeline plan. Safety: static_read; confirmation: none; GPU lock: allowed.",
        ),
        (
            "pipeline_bench_plan",
            "Plan seed-42 pipeline ablation bench. Safety: static_read; confirmation: none_for_plan; GPU lock: allowed.",
        ),
        (
            "pipeline_combinations",
            "List pipeline ablation combinations. Safety: static_read; confirmation: none; GPU lock: allowed.",
        ),
        (
            "pipeline_prompt_build",
            "Build ordered pipeline prompt. Safety: static_read; confirmation: none; GPU lock: allowed_config_only.",
        ),
        (
            "pipeline_stage_plan",
            "Plan pipeline stages for enabled toggles. Safety: static_read; confirmation: none_for_plan; GPU lock: allowed.",
        ),
        (
            "pipeline_experiment_plan",
            "Plan pipeline preset experiment. Safety: static_read; confirmation: none_for_plan; GPU lock: allowed.",
        ),
        (
            "pipeline_feedback_analyze",
            "Analyze pipeline feedback log. Safety: static_read; confirmation: none; GPU lock: allowed.",
        ),
        (
            "pipeline_score",
            "Score a pipeline combination. Safety: static_read; confirmation: none; GPU lock: allowed_config_only.",
        ),
        (
            "pipeline_rank",
            "Rank scored pipeline combinations. Safety: static_read; confirmation: none; GPU lock: allowed_config_only.",
        ),
        (
            "pipeline_bench_read",
            "Read a written pipeline bench. Safety: static_read; confirmation: none; GPU lock: allowed.",
        ),
        (
            "pipeline_install",
            "Install pipeline node packs. Safety: program_control; confirmation: explicit_confirmation; GPU lock: blocked.",
        ),
        (
            "pipeline_run_create",
            "Create pipeline run manifest. Safety: static_read; confirmation: explicit_confirmation; GPU lock: allowed_config_only.",
        ),
        (
            "pipeline_stage_record",
            "Record a pipeline stage image. Safety: static_read; confirmation: explicit_confirmation; GPU lock: allowed_config_only.",
        ),
        (
            "pipeline_feedback_bundle",
            "Save pipeline feedback learning bundle. Safety: static_read; confirmation: explicit_confirmation; GPU lock: allowed_config_only.",
        ),
        (
            "pipeline_preset_promote",
            "Promote pipeline preset with evidence. Safety: static_read; confirmation: explicit_confirmation; GPU lock: allowed_config_only.",
        ),
        (
            "pipeline_preset_rollback",
            "Roll back pipeline preset. Safety: static_read; confirmation: explicit_confirmation; GPU lock: allowed_config_only.",
        ),
        (
            "pipeline_bench_write",
            "Write pipeline bench plan to disk. Safety: static_read; confirmation: explicit_confirmation; GPU lock: allowed_config_only.",
        ),
        (
            "pipeline_bench_mark",
            "Mark pipeline bench combination result. Safety: static_read; confirmation: explicit_confirmation; GPU lock: allowed_config_only.",
        ),
        (
            "pipeline_bench_bundle",
            "Create bench learning bundle. Safety: static_read; confirmation: explicit_confirmation; GPU lock: allowed_config_only.",
        ),
        (
            "image_feedback_record",
            "Record good/bad image feedback. Safety: static_read; confirmation: explicit_confirmation; GPU lock: allowed_config_only.",
        ),
        (
            "image_feedback_read",
            "Read image feedback records. Safety: static_read; confirmation: none; GPU lock: allowed.",
        ),
        (
            "prompt_learning_plan",
            "Plan prompt learning from feedback. Safety: static_read; confirmation: none_for_plan; GPU lock: allowed.",
        ),
        (
            "prompt_story_plan",
            "Build ordered prompt story. Safety: static_read; confirmation: none; GPU lock: allowed_config_only.",
        ),
        ("train_character", "Train character LoRA. Explicit confirmation required."),
        ("verify_unsloth_api", "Verify Unsloth API. Explicit confirmation required."),
        (
            "program_start",
            "Start a registered program. Explicit confirmation required.",
        ),
        ("program_stop", "Stop a registered program. Explicit confirmation required."),
        (
            "prompt_stage_plan",
            "Build per-stage prompt plan. Safety: static_read; confirmation: none; GPU lock: allowed_config_only.",
        ),
    ]
]


def main():
    from suite_transport import report_runtime

    report_runtime("mcp")
    from suite_commands import Commands

    Commands(sys.modules[__name__]).serve(legacy=True)


if __name__ == "__main__":
    main()
