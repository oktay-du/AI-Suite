#!/usr/bin/env python3
"""AI Suite self-maintenance and adaptation registry.
Dry-run by default. No GPU work, no deletion, no paid downloads.
The local AI must know these commands and procedures via Suite UI, CLI, MCP,
localhost API, Open-Skydive-Reflex and UI-TARS computer-use presets.
Obsidian QwenArchiv is mandatory for the Suite.
"""

import argparse
import json

REGISTRY = {
    "obsidian_mandatory": True,
    "obsidian_vault": (
        str(__import__("pathlib").Path.home()) + "\\Obsidian\\QwenArchiv"
    ),
    "controllers": [
        "suite-ui",
        "suite-cli",
        "suite-mcp",
        "suite-api",
        "open-skydive-reflex-4b",
        "ui-tars-7b",
        "orchestrator-auto",
    ],
    "model_destinations": {
        "gguf_llm": r"C:\AI\models\llm\<model>",
        "gguf_vision": r"C:\AI\models\vision\<model>",
        "diffusion_safetensors": r"C:\AI\models\comfyui\diffusion_models",
        "checkpoint": r"C:\AI\models\comfyui\checkpoints",
        "lora": r"C:\AI\models\comfyui\loras\<base>",
        "text_encoder": r"C:\AI\models\comfyui\text_encoders",
        "vae": r"C:\AI\models\comfyui\vae",
        "controlnet": r"C:\AI\models\comfyui\controlnet",
        "upscale": r"C:\AI\models\comfyui\upscale_models",
        "embedding": r"C:\AI\models\comfyui\embeddings",
        "character_3d": r"C:\AI\qwen4-stack\character-3d",
        "obsidian_model_note": (
            str(__import__("pathlib").Path.home())
            + "\\Obsidian\\QwenArchiv\\Knowledge\\Models\\<model>.md"
        ),
    },
    "procedures": {
        "add_model": [
            "classify type/base/license/free-or-paid",
            "check existing SSD locations",
            "download only free/support files with resume",
            "place in model_destinations",
            "register Suite/CLI/MCP/API/Orchestrator/router INIs if GGUF",
            "write Obsidian note with source, trigger, dials, support files, bench fields",
            "seed-42 bench later, manual start",
        ],
        "missing_capability_example_gaping": [
            "user asks image with gaping",
            "search installed LoRAs/tags/Obsidian for gaping/open/spread support",
            "if none: offer free download candidates, never paid",
            "after approval download, place in loras/<base>, register tag/module/chain",
            "write Obsidian interaction/model note",
            "bench seed 42 against baseline, user judges visual",
        ],
        "self_maintenance": [
            "discover installed software/models on SSD",
            "check updates",
            "install missing mandatory programs/support structure",
            "migrate configs/addons e.g. Blender newest",
            "monitor configs, rollback preset on worse bench",
            "respect GPU lock, manual start, never delete without inventory+approval",
        ],
    },
    "actions": [
        "maintenance.discover",
        "maintenance.check_updates",
        "maintenance.install_missing",
        "maintenance.add_model",
        "maintenance.missing_capability",
        "maintenance.register_obsidian",
        "maintenance.apply_config",
        "maintenance.rollback",
    ],
    "safety": [
        "dry-run default",
        "confirmation before download/install/config",
        "paid Civitai excluded",
        "token never shown",
        "no deletion without inventory and approval",
        "GPU lock respected",
    ],
}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--json", action="store_true")
    p.parse_args()
    print(json.dumps(REGISTRY, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
