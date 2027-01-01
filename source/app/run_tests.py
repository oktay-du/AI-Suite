"""Isolated AI Suite test run. No installer, model server, or production launcher."""

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent
STACK = ROOT / "qwen4-stack"


def unit_tests():
    tests = unittest.defaultTestLoader.discover(str(STACK))
    result = unittest.TextTestRunner(verbosity=1).run(tests)
    failed = [case.id() for case, _ in result.failures + result.errors]
    skipped = {case.id(): reason for case, reason in result.skipped}
    print(
        json.dumps(
            dict(
                ok=result.wasSuccessful() and result.testsRun > 0,
                total=result.testsRun,
                passed=result.testsRun - len(failed) - len(skipped),
                skipped=skipped,
                failed=failed,
            )
        )
    )
    return int(not result.wasSuccessful())


def stage(folder):
    counts = {"py": 0, "json": 0}
    for source in (
        ROOT,
        STACK,
        ROOT / "model-router",
        ROOT / "models/llm/qwen4-35b-a3b",
        ROOT / "config",
    ):
        destination = folder / source.relative_to(ROOT)
        destination.mkdir(parents=True, exist_ok=True)
        for path in source.iterdir():
            if (
                path.suffix not in {".py", ".json", ".ini", ".css", ".js"}
                or not path.is_file()
            ):
                continue
            if path.name in {
                "gpu-lock.json",
                "test-report.json",
                "suite-settings.json",
            }:
                continue
            if path.suffix == ".py":
                compile(path.read_bytes(), str(path), "exec")
                counts["py"] += 1
            elif path.suffix == ".json":
                json.loads(path.read_bytes())
                counts["json"] += 1
            shutil.copyfile(path, destination / path.name)
    defaults = folder / "qwen4-stack" / "suite-settings.example.json"
    shutil.copyfile(defaults, defaults.with_name("suite-settings.json"))
    return counts


def check(folder, name, command):
    env = dict(
        os.environ,
        SUITE_STACK_DIR=str(folder / "qwen4-stack"),
        PYTHONUTF8="1",
        TMPDIR=str(folder),
        TMP=str(folder),
        TEMP=str(folder),
        GRADIO_ANALYTICS_ENABLED="False",
        HF_HUB_OFFLINE="1",
        CUDA_VISIBLE_DEVICES="",
        NO_PROXY="127.0.0.1,localhost",
    )
    try:
        proc = subprocess.run(
            [sys.executable, "-B", *command],
            cwd=folder,
            env=env,
            timeout=120,
            capture_output=True,
            encoding="utf8",
            errors="replace",
        )
        data = json.loads(proc.stdout)
        if proc.returncode not in (0, 1) or (proc.returncode == 0) != (
            data["ok"] is True
        ):
            raise ValueError("Unexpected process status")
        if not data["ok"]:
            print(proc.stderr[-2500:], file=sys.stderr)
        return data
    except subprocess.TimeoutExpired:
        return {"ok": False, "error": "Timeout after 120 seconds"}
    except (ValueError, KeyError, TypeError) as exc:
        print(proc.stderr[-2500:], proc.stdout[-500:], file=sys.stderr)
        return {
            "ok": False,
            "error": f"{name}: invalid test output ({type(exc).__name__})",
        }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--browser", action="store_true", help="Check tabs in a local headless Chromium"
    )
    parser.add_argument(
        "--strict",
        action="store_true",
        help="Fail also on skipped tests and known interface gaps",
    )
    opts = parser.parse_args()
    jobs = {
        "unit": ["run_tests.py", "--unit"],
        "modules": ["qwen4-stack/suite-module-tests.py"],
        "core": ["qwen4-stack/suite-static-tests.py"],
        "security": ["qwen4-stack/suite-security-tests.py"],
        "accessibility": ["qwen4-stack/suite-accessibility-tests.py"],
        "interfaces": ["qwen4-stack/suite-parity-tests.py"],
        "ui": ["check_ui.py"] + (["--browser"] if opts.browser else []),
    }
    results = {}
    # Chromium needs a short Unix socket path even in deeply nested checkouts.
    base = tempfile.gettempdir()
    with tempfile.TemporaryDirectory(dir=base, prefix="suite-") as work:
        folder = Path(work)
        files = stage(folder)
        print(f"Syntax: {files['py']} Python, {files['json']} JSON", flush=True)
        for name, command in jobs.items():
            data = results[name] = check(folder, name, command)
            print(name, "OK" if data["ok"] else "PENDING", flush=True)
    unit = results["unit"]
    parity = results["interfaces"]
    failed = [name for name, data in results.items() if not data["ok"]]
    incomplete = bool(
        unit.get("skipped")
        or not parity["ok"]
        or results["core"].get("legacy_ui_missing")
    )
    status = "failed" if failed else "incomplete" if incomplete else "passed"
    report = {"status": status, "files": files, "failures": failed, "results": results}
    (ROOT / "test-report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf8"
    )
    print(
        f"Tests: {unit.get('passed', 0)} passed, {len(unit.get('skipped', {}))} skipped"
    )
    print("Interfaces:", parity.get("counts", {}))
    print(f"Status: {status} · test-report.json")
    return int(bool(failed) or (opts.strict and incomplete))


if __name__ == "__main__":
    sys.exit(unit_tests() if sys.argv[1:] == ["--unit"] else main())
