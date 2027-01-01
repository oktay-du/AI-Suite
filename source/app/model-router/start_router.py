"""Visible, user-invoked launcher for the saved local model routing service."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "qwen4-stack"))
import json
import pathlib
import runpy

from suite_transport import local_open

try:
    with local_open("http://127.0.0.1:8844/health", timeout=2) as response:
        health = json.load(response)
except OSError:
    health = {}
if health.get("service") == "local-model-router":
    print("Model router already running at http://127.0.0.1:8844")
else:
    print("Model router at http://127.0.0.1:8844")
    print("Keep this window open. Press Ctrl+C to stop the router.")
    runpy.run_path(
        str(pathlib.Path(__file__).with_name("model_router.py")), run_name="__main__"
    )
