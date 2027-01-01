import json
import pathlib

ROOT = pathlib.Path(r"C:\AI\qwen4-stack")
MODELS = [
    "qwen4-35b-a3b-iq2s",
    "qwen4-vision",
    "qwen3-embedding",
    "qwen3-reranker",
    "qwen3-asr",
    "botpsy-0.8b",
    "qwen35-0.8b-vision-heretic",
    "lfm25-1.2b-heretic",
    "granite-1b",
    "qwen35-2b-abl",
    "qwen35-4b-abl",
    "qwen35-2b-vision-heretic",
    "ornith-9b",
    "ui-tars-7b",
    "open-skydive-reflex-4b",
]
TASKS = [
    "code",
    "german_prose",
    "turkish",
    "english_chat",
    "security",
    "tool_use",
    "vision_ocr",
    "computer_use",
    "embedding",
    "rerank",
    "asr",
    "image_prompt",
    "long_context",
    "low_ram_parallel",
    "max_quality",
    "fast_chat",
]
VARIANTS = [
    "baseline",
    "moe_cache_fit",
    "dflash2_aggressive",
    "mtp_balanced",
    "vision_lora",
    "cpu",
    "vulkan1",
    "low_ram",
]


def build_registry():
    presets = [
        {
            "id": f"{m}::{v}",
            "model": m,
            "variant": v,
            "version": 1,
            "rollback_to": f"{m}::baseline",
            "delete": False,
            "vision": v == "vision_lora" or "vision" in m,
            "lora": "omp-v3" if "qwen4" in m else None,
            "moe_cache_fit": v == "moe_cache_fit",
            "dflash2": v == "dflash2_aggressive",
            "mtp": v in ("baseline", "mtp_balanced"),
            "bench_status": "pending",
        }
        for m in MODELS
        for v in VARIANTS
    ]
    return {
        "version": 1,
        "tasks": {
            t: {
                "preferred_variant": "dflash2_aggressive"
                if t == "code"
                else "mtp_balanced"
                if t in ("security", "tool_use")
                else "baseline",
                "switch_rule": "task_boundary_only",
            }
            for t in TASKS
        },
        "presets": presets,
        "combination_bench": {
            "warning": "moe-cache-fit can fill system RAM when several models load; measure RAM+VRAM",
            "combos": [
                ["qwen4-35b-a3b-iq2s", "botpsy-0.8b", "qwen35-2b-vision-heretic"],
                ["qwen4-vision", "qwen3-embedding", "qwen3-reranker"],
                ["ui-tars-7b", "qwen35-2b-abl"],
                ["open-skydive-reflex-4b", "qwen35-2b-abl"],
            ],
        },
        "batch_prompt_encoding": {
            "cache": "--cache-classic",
            "rule": "encode all prompts first, then images one by one with identical inert encoder nodes",
        },
        "moss_b2": {
            "node": "Load MOSS Qwen3.5-2B Text Encoder (B2 Bridge)",
            "encoder": "Qwen3.5-2B-Uncensored-MOSS-TE-int-quality.safetensors",
            "bridge_name": "embedded (встроен в файл)",
        },
        "automation": {
            "manual_start_only": True,
            "workers": [
                "image_feedback",
                "preset_experiments",
                "obsidian",
                "lora_interactions",
                "daily_report",
                "archive",
                "bench_chains",
                "self_config",
                "batch_encoding",
                "preset_bench",
                "cpu_vulkan_bench",
                "moss_b2_bench",
            ],
        },
        "selection_logic": "AI subagent classifies task, reads Obsidian bench stats, checks GPU lock and free RAM/VRAM, chooses preset, rollback if worse, never deletes presets.",
    }


def rollback(preset_id):
    """Rollback target for a preset: its model's baseline variant.

    Presets are never deleted; rollback only changes which preset is
    selected/loaded, back to "<model>::baseline".
    """
    return str(preset_id).split("::")[0] + "::baseline"


# Alias: some Suite modules call the rollback helper by this name.
rollback_preset = rollback

if __name__ == "__main__":
    p = ROOT / "preset-registry-2026-12-22.json"
    p.write_text(json.dumps(build_registry(), indent=2), encoding="utf-8")
    print(p)
