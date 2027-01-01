"""Explicit offline CPU worker for the locally installed Unsloth Studio package."""

import importlib.util
import json
import sys
from pathlib import Path


def main():
    spec = importlib.util.find_spec("studio")
    if not spec or not spec.submodule_search_locations:
        raise RuntimeError("Unsloth Studio is missing")
    root = Path(next(iter(spec.submodule_search_locations)))
    sys.path[:0] = [str(root / "backend"), str(root)]
    from core.training.diffusion_lora_trainer import run_diffusion_lora_training
    from core.training.diffusion_train_common import DiffusionLoraConfig
    from models.training import DiffusionTrainingStartRequest

    args = json.load(sys.stdin)
    DiffusionTrainingStartRequest(**args)
    run_diffusion_lora_training(DiffusionLoraConfig(**args))


if __name__ == "__main__":
    # Do not add the script folder to sys.path in isolated workers.
    jit = getattr(sys, "_jit", None)
    import os
    import platform
    import sysconfig

    if (
        sys.implementation.name != "cpython"
        or sys.version_info[:3] != (3, 14, 11)
        or sys.maxsize != 2**63 - 1
        or platform.machine().lower() not in ("amd64", "x86_64")
        or sysconfig.get_config_var("Py_GIL_DISABLED")
        or not jit
        or jit.is_enabled() != (os.getenv("SUITE_JIT") != "0")
    ):
        raise SystemExit(
            "Training requires CPython 3.14.11 x64 with selected JIT state"
        )
    if not getattr(sys, "_is_gil_enabled", lambda: True)():
        raise SystemExit("The worker requires the GIL")
    if __import__("os").getenv("SUITE_RUNTIME_TRACE") == "1":
        print(
            "worker",
            bool(jit and jit.is_available()),
            bool(jit and jit.is_enabled()),
            "GIL",
            True,
            file=sys.stderr,
        )

    main()
