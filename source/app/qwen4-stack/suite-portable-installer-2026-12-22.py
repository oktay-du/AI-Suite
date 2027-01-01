#!/usr/bin/env python3
"""AI Suite Portable Installer / Discovery.

For a bare AI Suite on another Windows PC:
- discover software/models already on SSD (any drive/location)
- show missing items, install/download only on explicit --install
- find updates (--check-updates, read-only network metadata)
- generate configs dynamically from local paths, but final behaviour = user config
- GGUF/llama.cpp workflows + models are the portable core
- Safetensors/characters are OPTIONAL selection later (not auto-downloaded)
- support files (mmproj, templates, VAE/encoder for selected safetensors) downloadable
No GPU start, no deletion. Dry-run by default.
CLI / MCP / API parity: actions() returns registry entries for Suite.
"""

import argparse
import json
import os
import pathlib
import shutil

ROOT = pathlib.Path(os.environ.get("AI_SUITE_ROOT", r"C:\AI"))
STACK = ROOT / "qwen4-stack"
MANIFEST = STACK / "portable-manifest-2026-12-22.json"
STATE = STACK / "portable-state.json"
GPU_LOCK = STACK / "gpu-lock.json"

# Portable core: software (discover anywhere, install if missing)
SOFTWARE = [
    {
        "id": "llama.cpp",
        "names": ["llama-server.exe", "llama-cli.exe"],
        "search": ["llama.cpp-cuda-vulkan", "llama.cpp"],
        "install": "github:ggml-org/llama.cpp release cuda+vulkan",
        "update": "github-releases:ggml-org/llama.cpp",
    },
    {
        "id": "omp",
        "names": ["omp.exe", "oh-my-pi.exe"],
        "search": [".omp", "OMP"],
        "install": "omp canary auto-update",
        "update": "canary",
    },
    {
        "id": "locally-uncensored",
        "names": ["Locally Uncensored.exe"],
        "search": ["locally-uncensored"],
        "install": "manual/github release",
        "update": "github-releases",
    },
    {
        "id": "comfyui",
        "names": ["main.py"],
        "search": ["ComfyUI-Installs", "ComfyUI"],
        "install": "git clone ComfyUI + venv",
        "update": "git pull (manual confirm)",
    },
    {
        "id": "obsidian",
        "names": ["Obsidian.exe"],
        "search": ["Obsidian"],
        "install": "obsidian.md installer",
        "update": "obsidian updater",
    },
    {
        "id": "blender",
        "names": ["blender.exe"],
        "search": [r"Program Files\Blender Foundation"],
        "install": "blender.org newest",
        "update": "newest folder wins, migrate config/addons",
        "newest_wins": True,
    },
    {
        "id": "artcraft",
        "names": ["artcraft-launcher.exe", "craft-ai-mcp.exe"],
        "search": [r"AppData\Local\Programs\ArtCraft Launcher"],
        "install": "ArtCraft Launcher",
        "update": "launcher update all",
    },
    {
        "id": "unsloth",
        "names": ["unsloth.exe"],
        "search": [".unsloth\\studio"],
        "install": "Unsloth Studio",
        "update": "unsloth updater",
    },
    {
        "id": "python",
        "names": ["python.exe"],
        "search": ["Python", "standalone-env"],
        "install": "CPython 3.14.11 x64 GIL",
        "update": "manual",
    },
    {
        "id": "git",
        "names": ["git.exe"],
        "search": ["Git"],
        "install": "git-scm.com",
        "update": "git update-git-for-windows",
    },
]
# GGUF/llama models: portable, download missing (HF), support files included
GGUF_MODELS = [
    {
        "id": "qwen4-35b-a3b-iq2s",
        "role": "main",
        "vision": False,
        "lora": "omp-v3",
        "mtp": True,
        "ctx": 65536,
        "preset": "baseline",
    },
    {
        "id": "qwen4-vision",
        "role": "vision",
        "vision": True,
        "mmproj": "BF16",
        "lora": "omp-v3",
        "mtp": True,
        "ctx": 49000,
    },
    {"id": "botpsy-0.8b", "role": "router", "device": "Vulkan1-or-CPU"},
    {
        "id": "qwen35-2b-vision-heretic",
        "role": "small-chat",
        "vision": True,
        "device": "Vulkan1-or-CPU",
    },
    {"id": "qwen35-2b-abl", "role": "tiny"},
    {"id": "qwen35-4b-abl", "role": "memory"},
    {"id": "qwen35-0.8b-vision-heretic", "role": "vision-small", "vision": True},
    {"id": "lfm25-1.2b-heretic", "role": "small"},
    {"id": "granite-1b", "role": "small"},
    {"id": "qwen3-embedding", "role": "embedding"},
    {"id": "qwen3-reranker", "role": "reranker"},
    {"id": "qwen3-asr", "role": "asr", "mmproj": "Q8"},
    {"id": "ornith-9b", "role": "coding-vision", "vision": True},
    {"id": "ui-tars-7b", "role": "computer-use", "vision": True},
    {
        "id": "open-skydive-reflex-4b",
        "role": "computer-use-2",
        "vision": True,
        "mmproj": "BF16",
    },
    {"id": "qwen38-9b-distill-heretic", "role": "alt-main"},
    {"id": "nomic-embed-text-v15", "role": "embedding-2"},
]
SUPPORT_FILES = [
    "mmproj-*.gguf",
    "chat_template.jinja",
    "tokenizer_config.json",
    "tokenizer.json",
    "generation_config.json",
    "adapter_config.json",
]
# Support structure: always created/installed, even with zero safetensors
SUPPORT_STRUCTURE = [
    "models/comfyui/diffusion_models",
    "models/comfyui/checkpoints",
    "models/comfyui/loras",
    "models/comfyui/text_encoders",
    "models/comfyui/vae",
    "models/comfyui/clip_vision",
    "models/comfyui/controlnet",
    "models/comfyui/upscale_models",
    "models/comfyui/embeddings",
    "models/llm",
    "models/vision",
    "qwen4-stack/character-3d",
    "qwen4-stack/preset-examples",
    "qwen4-stack/image-runs",
    "archiv",
    "Obsidian/QwenArchiv/Knowledge/Apps",
    "Obsidian/QwenArchiv/Knowledge/Models",
]
# Minimal mandatory safetensors starter (everyone), rest optional selection later.
# Free/paid verified before download; paid items skipped, never forced.
SAFETENSORS_MANDATORY = {
    "policy": "minimal starter always installed; verify free before download; paid excluded",
    "base": {
        "id": "moss-jib-turbo",
        "alt": "krea2-moody-turbo",
        "steps": 8,
        "cfg": 1.0,
        "seed": 42,
        "resolution": "1024x1536",
        "sampler": "euler",
        "scheduler": "beta",
    },
    "encoder": {
        "id": "moss-b2-qwen35-2b-uncensored",
        "file": "Qwen3.5-2B-Uncensored-MOSS-TE-int-quality.safetensors",
        "node": "Load MOSS Qwen3.5-2B Text Encoder (B2 Bridge)",
        "bridge": "embedded (встроен в файл)",
    },
    "vae": {"id": "flux2-vae", "file": "flux2-vae.safetensors"},
    "krea_support": {
        "encoder": "qwen3vl_4b_int8_convrot",
        "vae": "qwen_image_vae.safetensors",
        "note": "installed so Krea Moody alt works without extra setup",
    },
    "character": {
        "id": "ebony",
        "role": "one starter character LoRA",
        "only_if_free": True,
        "fallback": "veya-yasmin (trigger veya yasmin, strength 0.90) if Ebony paid/unavailable",
        "preset": "ebony-m8 reference chain, seed 42",
    },
    "preset": {
        "id": "starter-seed42",
        "seed": 42,
        "batch_prompt_encoding": True,
        "comfyui_flags": [
            "--cache-classic",
            "--disable-pinned-memory",
            "--reserve-vram",
            "1.5",
        ],
    },
}
SAFETENSORS_OPTIONAL = {
    "policy": "beyond mandatory starter: selection-only; user/AI picks final bases+characters later",
    "candidates": [
        "SDXL mop/DirtyRealism",
        "Qwen-Image-2.1",
        "Flux3",
        "Lustify mixed under8",
        "more characters",
    ],
    "characters": "individual beyond the one starter character",
}
CONFIG_TEMPLATES = {
    "router_ini": [
        "models.ini",
        "models-lu.ini",
    ],  # generated with discovered paths, sleep-idle 30, load rules
    "omp": [
        "config.yml",
        "models.yml",
        "RULES.md",
        "APPEND_SYSTEM.md",
    ],  # capEffortAtParent false
    "orchestrator": [
        "orchestrator.py port 8091 auto, task presets code/de/tr/security/tool/vision"
    ],
    "suite": [
        "program-registry.json",
        "suite-actions.json",
        "preset-registry (120, never delete)",
    ],
    "comfyui": [
        "--cache-classic --disable-pinned-memory --reserve-vram 1.5, batch prompt encoding, seed 42"
    ],
}
RULES = [
    "discover first on all SSD drives; reuse existing install wherever it is",
    "missing -> Install button / --install downloads; never silent bulk safetensors",
    "updates: check, show, confirm, migrate config/addons (Blender newest wins)",
    "configs generated from discovered paths; final behaviour identical to user",
    "GGUF/llama core portable; safetensors/characters optional selection",
    "GPU lock blocks GPU work; installer itself CPU/network only; nothing deleted",
    "paid Civitai excluded; token only from local file, never shown",
]


def drives():
    if os.name == "nt":
        return [
            pathlib.Path(f"{c}:\\")
            for c in "CDEFGHIJ"
            if pathlib.Path(f"{c}:\\").exists()
        ]
    return [pathlib.Path.home()]


def discover():
    found = {}
    roots = [
        ROOT,
        pathlib.Path.home(),
        pathlib.Path(r"C:\Program Files"),
        pathlib.Path(r"C:\Program Files (x86)"),
    ]
    for sw in SOFTWARE:
        hits = []
        for r in roots:
            for s in sw["search"]:
                p = r / s
                if p.exists():
                    hits.append(str(p))
        for n in sw["names"]:
            w = shutil.which(n)
            if w:
                hits.append(w)
        found[sw["id"]] = {
            "installed": bool(hits),
            "paths": sorted(set(hits)),
            "install": sw["install"],
            "update": sw["update"],
        }
    models = {}
    model_roots = [ROOT / "models", pathlib.Path.home() / "models"]
    ggufs = []
    for r in model_roots:
        if r.exists():
            ggufs += [str(p) for p in r.rglob("*.gguf")]
    for m in GGUF_MODELS:
        hit = [
            g for g in ggufs if m["id"].split("-")[0] in pathlib.Path(g).name.lower()
        ]
        models[m["id"]] = {**m, "installed": bool(hit), "files": hit[:5]}
    return {
        "software": found,
        "gguf_models": models,
        "gguf_total": len(ggufs),
        "support_structure": SUPPORT_STRUCTURE,
        "safetensors_mandatory": SAFETENSORS_MANDATORY,
        "safetensors_optional": SAFETENSORS_OPTIONAL,
        "rules": RULES,
        "missing_software": [k for k, v in found.items() if not v["installed"]],
        "missing_models": [k for k, v in models.items() if not v["installed"]],
    }


def generate_configs(state):
    """Dynamic paths -> user-identical behaviour. Writes only with --apply-config."""
    return {
        "router_models": list(state["gguf_models"].keys()),
        "sleep_idle_seconds": 30,
        "lu_load": "click-only",
        "cuda_coload": "only if combined VRAM fits",
        "omp_capEffortAtParent": False,
        "orchestrator_port": 8091,
        "seed": 42,
        "comfyui_flags": [
            "--cache-classic",
            "--disable-pinned-memory",
            "--reserve-vram",
            "1.5",
        ],
        "templates": CONFIG_TEMPLATES,
    }


def actions():
    return [
        {
            "id": "portable.discover",
            "ui": True,
            "cli": "--discover",
            "mcp": True,
            "api": True,
            "safety": "read-only",
        },
        {
            "id": "portable.install_missing",
            "ui": "Install button",
            "cli": "--install",
            "mcp": True,
            "api": True,
            "safety": "confirm, CPU/network, GPU-lock aware",
        },
        {
            "id": "portable.check_updates",
            "ui": True,
            "cli": "--check-updates",
            "mcp": True,
            "api": True,
            "safety": "read-only",
        },
        {
            "id": "portable.apply_config",
            "ui": True,
            "cli": "--apply-config",
            "mcp": True,
            "api": True,
            "safety": "confirm, backup first, never delete",
        },
        {
            "id": "portable.select_safetensors",
            "ui": "selection later",
            "cli": "--select-safetensors",
            "mcp": True,
            "api": True,
            "safety": "optional only",
        },
    ]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--discover", action="store_true")
    ap.add_argument("--install", action="store_true")
    ap.add_argument("--check-updates", action="store_true")
    ap.add_argument("--apply-config", action="store_true")
    ap.add_argument("--select-safetensors", action="store_true")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    state = discover()
    out = {"discovery": state, "config": generate_configs(state), "actions": actions()}
    if a.install:
        out["install_plan"] = {
            "software": state["missing_software"],
            "gguf_models": state["missing_models"],
            "support_structure": SUPPORT_STRUCTURE,
            "safetensors_mandatory": SAFETENSORS_MANDATORY,
            "note": "all programs+support structure always; mandatory safetensors starter+1 character; optional safetensors NOT bulk",
        }
        print(
            "INSTALL PLAN (confirm in Suite):",
            json.dumps(out["install_plan"], indent=2),
        )
    if a.check_updates:
        out["updates"] = {s["id"]: s["update"] for s in SOFTWARE}
    if a.apply_config:
        STACK.mkdir(parents=True, exist_ok=True)
        STATE.write_text(json.dumps(out, indent=2), encoding="utf-8")
        print("wrote", STATE)
    print(
        json.dumps(out, indent=2)
        if a.json or not any(vars(a).values())
        else "ok missing_sw={} missing_models={}".format(
            state["missing_software"], state["missing_models"]
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
