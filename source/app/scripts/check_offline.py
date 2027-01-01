"""Run reviewed tests only, with synthetic settings and ephemeral loopback fixtures."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TESTS = [
    "test_suite_release",
    "test_suite_native",
    "test_suite_operations",
    "test_suite_stability",
    "test_suite_profiles",
    "test_suite_astra",
    "test_suite_astra_support",
    "test_suite_commands",
    "test_suite_interfaces",
    "test_suite_apps",
    "test_suite_offline",
]
GUARD = """
import os,sys
def guard(event, args):
    if event in ('socket.connect','socket.bind'):
        endpoint=args[1]
        if not isinstance(endpoint,tuple) or endpoint[0] not in ('127.0.0.1','::1'):
            raise AssertionError("Remote connection forbidden")
        if endpoint[1] and endpoint[1]<10240:
            raise AssertionError("Only high test ports allowed")
    if event == 'subprocess.Popen':
        argv=args[1]
        if argv[0] != sys.executable or not any(os.path.basename(s) in ('suite.py','suite-mcp.py') for s in argv):
            raise AssertionError("Unexpected child")
    if event == 'os.system':
        raise AssertionError("Unexpected shell")
sys.addaudithook(guard)
"""


def main():
    failures = []
    with tempfile.TemporaryDirectory(prefix="isolated-") as directory:
        base = Path(directory).resolve()
        stack = base / "qwen4-stack"
        for item in (ROOT / "scripts/source-files.txt").read_text("utf8").splitlines():
            path = ROOT / item
            if path.suffix in {".py", ".ini", ".json", ".js", ".css"}:
                if path.is_symlink() or not path.resolve().is_relative_to(ROOT):
                    raise ValueError("Unsafe source path")
                (base / item).parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(path, base / item)
        shutil.copyfile(
            stack / "suite-settings.example.json", stack / "suite-settings.json"
        )
        (base / "sitecustomize.py").write_text(GUARD, encoding="utf8")
        env = {
            k: v
            for k, v in os.environ.items()
            if k.upper() in ("SYSTEMROOT", "WINDIR", "PATH", "LANG", "SYSTEMDRIVE")
        }
        env.update(
            dict.fromkeys(
                (
                    "TEMP",
                    "TMP",
                    "TMPDIR",
                    "HOME",
                    "USERPROFILE",
                    "LOCALAPPDATA",
                    "APPDATA",
                    "PYTHONPATH",
                ),
                str(base),
            )
        )
        env.update(
            PYTHONUTF8="1",
            PYTHON_JIT=os.getenv("PYTHON_JIT", "1"),
            SUITE_STACK_DIR=str(stack),
            PYTHONDONTWRITEBYTECODE="1",
            OBSIDIAN_VAULT=str(base / "demo"),
            SUITE_ARCHIVE_INDEX=str(base / "index"),
            HF_HUB_OFFLINE="1",
            GRADIO_ANALYTICS_ENABLED="False",
            NO_PROXY="*",
        )
        jobs = {name: ["-m", "unittest", name] for name in TESTS}
        for name in ("static", "security", "parity", "accessibility"):
            jobs[name] = [f"suite-{name}-tests.py"]
        for name, args in jobs.items():
            try:
                proc = subprocess.run(
                    [sys.executable, "-B", *args],
                    cwd=stack,
                    env=env,
                    capture_output=True,
                    encoding="utf8",
                    timeout=90,
                )
                if proc.returncode:
                    failures.append(name)
                    print(name, "FAIL", file=sys.stderr)
                    if name == "static" and proc.stdout.strip().startswith("{"):
                        print(
                            json.loads(proc.stdout).get("failed", []), file=sys.stderr
                        )
                    for line in proc.stderr.splitlines():
                        if line.startswith(
                            (
                                "ERROR:",
                                "FAIL:",
                                "AssertionError:",
                                "ValueError:",
                                "TypeError:",
                            )
                        ):
                            print(line[:160], file=sys.stderr)
                elif name in TESTS:
                    print(name, " ".join(proc.stderr.strip().splitlines()[-3:]))
                    if "Ran 0 tests" in proc.stderr:
                        failures.append(name)
                else:
                    result = json.loads(proc.stdout)
                    print(
                        name,
                        result["ok"],
                        "legacy gaps",
                        len(result.get("legacy_ui_missing", [])),
                    )
                    if not result["ok"]:
                        failures.append(name)
            except (subprocess.TimeoutExpired, ValueError) as error:
                failures.append(name)
                print(name, type(error).__name__)
    return int(bool(failures))


if __name__ == "__main__":
    sys.exit(main())
