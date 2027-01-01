r"""Jarvis system for AI Suite.

AI Suite is the hub. Jarvis is the small always-on chat/popup that orchestrates
and routes to OMP Studio, LU, llama.cpp, ComfyUI, ArtCraft, Blender, Unsloth
and Obsidian. It runs on iGPU/CPU small models and escalates to Qwen4 only
when needed. It reports status/ETA and can cancel jobs on user command.
MCP/CLI/API control is available from everywhere via llama.cpp/orchestrator.
Memory is universal: mnemopi plus Obsidian QwenArchiv long-term/archive.
"""

import json
import pathlib

ROOT = pathlib.Path(r"C:\AI\qwen4-stack")
CONFIG = ROOT / "jarvis-system-2026-12-22.json"
ACTIONS = [
    "jarvis.chat",
    "jarvis.status",
    "jarvis.eta",
    "jarvis.cancel_job",
    "jarvis.open_tool",
    "jarvis.recommend_tool",
    "jarvis.route",
    "jarvis.memory_recall",
    "jarvis.archive_search",
    "jarvis.popup",
]
ROUTES = {
    "coding": "OMP Studio",
    "workspace": "OMP Studio",
    "security": "OMP Studio",
    "image": "AI Suite/ComfyUI",
    "video": "AI Suite/ComfyUI/ArtCraft FilmCraft",
    "3d": "Blender newest/ArtCraft TextureCraft MaterialCraft SolidCraft",
    "training": "Unsloth Studio",
    "chat": "Jarvis small chat -> orchestrator auto",
    "memory": "Obsidian QwenArchiv + mnemopi",
}


def load():
    return json.loads(CONFIG.read_text(encoding="utf-8")) if CONFIG.exists() else {}


def recommend(task):
    t = task.lower()
    for key, tool in ROUTES.items():
        if key in t:
            return tool
    return "Jarvis routes via orchestrator auto; AI recommends tool"


def status(jobs=None):
    return {
        "hub": "AI Suite",
        "jarvis": "always-on popup",
        "jobs": jobs or [],
        "eta": "from automation console/bench calibration",
        "cancel": "user command only",
    }


if __name__ == "__main__":
    print(
        json.dumps(
            {"actions": ACTIONS, "routes": ROUTES, "config": load()},
            indent=2,
            ensure_ascii=False,
        )
    )
