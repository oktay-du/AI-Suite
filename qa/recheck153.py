"""Run from the private source tree using the Suite Python and local Go."""

import os
import subprocess
import sys
from pathlib import Path

root = Path(__file__).resolve().parents[1]
env = {
    **os.environ,
    "QA_BASE": str(root),
    "PYTHON_JIT": "1",
    "HF_HUB_OFFLINE": "1",
    "GRADIO_ANALYTICS_ENABLED": "False",
    "SUITE_FUNCTIONAL_ONLY": "1",
    "PYTHONDONTWRITEBYTECODE": "1",
}
for group in (
    "runtime314",
    "scheduling",
    "install",
    "legacy",
    "legacy_tools",
    "desktop",
    "shared152",
    "migration153",
):
    subprocess.run(
        [
            sys.executable,
            "-B",
            "-m",
            "unittest",
            "discover",
            "-s",
            "qa",
            "-p",
            f"test_{group}.py",
        ],
        cwd=root,
        env=env,
        check=True,
    )
for command in ("check_public", "check_offline"):
    subprocess.run(
        [sys.executable, "-B", f"scripts/{command}.py"],
        cwd=root / "app",
        env=env,
        check=True,
    )
