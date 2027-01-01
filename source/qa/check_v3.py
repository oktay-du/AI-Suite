"""Repeat the 1.5.5 Linux offline regression run in a disposable copy with Go available."""

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    if (
        sys.version_info[:3] != (3, 14, 11)
        or sys.platform != "linux"
        or not sys._jit.is_enabled()
        or not sys._is_gil_enabled()
    ):
        raise SystemExit("Use Linux CPython 3.14.11 x64 GIL with PYTHON_JIT=1")
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder).resolve()
        for name in ("app", "qa", "windows"):
            shutil.copytree(
                ROOT / name,
                root / name,
                ignore=shutil.ignore_patterns(
                    "__pycache__", ".ruff_cache", ".coverage", "test-report.json"
                ),
            )
        env = {
            k: v
            for k, v in os.environ.items()
            if not k.startswith(("SUITE_", "PYTHON", "HF_"))
            and not k.endswith(("_KEY", "_TOKEN", "_PASSWORD", "_SECRET"))
        }
        env.update(
            QA_BASE=str(root),
            HOME=str(root),
            TMPDIR=str(root),
            GOTMPDIR=str(root),
            PYTHON_JIT="1",
            PYTHONDONTWRITEBYTECODE="1",
            HF_HUB_OFFLINE="1",
            GRADIO_ANALYTICS_ENABLED="False",
            SUITE_FUNCTIONAL_ONLY="1",
            GOPROXY="off",
            GOTOOLCHAIN="local",
            GOTELEMETRY="off",
            SUITE_GO=os.environ.get("SUITE_GO", "go"),
        )
        counts = {}

        def run(*args, group=None, cwd=root):
            output = subprocess.run(
                [sys.executable, "-B", *args],
                cwd=cwd,
                env=env,
                capture_output=True,
                timeout=420,
            )
            text = (output.stdout + output.stderr).decode("utf8", "replace")
            if output.returncode:
                raise SystemExit(text[-2500:] or output.returncode)
            if group:
                count = re.search(r"Ran (\d+) tests?", text)
                if not count or not int(count[1]) or "skipped=" in text:
                    raise SystemExit("Missing or incomplete tests in " + group)
                counts[group] = int(count[1])
                print(group, count[1], flush=True)
            else:
                print(text.strip()[-450:], flush=True)
            return text

        run("app/scripts/check_public.py")
        run("-I", "-S", "qa/test_guard.py", group="guard")
        for group in (
            "scheduling",
            "migration153",
            "runtime314",
            "shared152",
            "desktop",
            "install",
            "legacy",
            "legacy_tools",
            "154",
            "155",
            "v3",
        ):
            run(
                "-m",
                "unittest",
                "discover",
                "-s",
                "qa",
                "-p",
                "test_" + group + ".py",
                group=group,
            )
        run(
            "-m",
            "unittest",
            "discover",
            "-s",
            "app/scripts",
            "-p",
            "test_setup.py",
            group="setup",
        )
        run("app/scripts/build_desktop.py", str(root / "build"), "--platform", "both")
        shutil.copytree(root / "app", root / "updater")
        with zipfile.ZipFile(root / "build/AI-Suite-Windows-x64.zip") as z:
            for name in ("AI-Suite.exe", "AI-Suite-CLI.exe"):
                (root / "updater" / name).write_bytes(z.read("AI-Suite/" + name))
        run(
            "-m",
            "unittest",
            "test_update",
            "test_updater",
            "test_windows_menu",
            "test_matrix",
            cwd=root / "updater/update",
            group="updater",
        )
        output = run("app/run_tests.py", "--strict")
        result = re.search(r"Tests: (\d+) passed, 0 skipped", output)
        if not result or "Status: passed" not in output:
            raise SystemExit("Application test results incomplete")
        counts["application"] = int(result[1])
        print(json.dumps(dict(groups=counts, total=sum(counts.values()), skipped=0)))


if __name__ == "__main__":
    main()
