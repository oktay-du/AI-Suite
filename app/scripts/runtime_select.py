"""Resolve a compatible runtime without installing or modifying any packages."""

import hashlib
import json
import os
import platform
import re
import runpy
import subprocess
import sys
import sysconfig
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BUNDLED = ROOT / ".suite-runtime-31411/Scripts/python.exe"


UI_DIGEST = "@UI_SHA256@"
UI_SITE = BUNDLED.parents[1] / "Lib/site-packages"


def verify_layer(site, lock, expected):
    raw = lock.read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError("UI manifest mismatch")
    remaining = json.loads(raw)
    if not remaining or site.resolve() != site:
        raise ValueError("Invalid UI directory")
    for path in site.rglob("*"):
        if path.is_symlink() or path.is_junction():
            raise ValueError("Unexpected UI link")
        if path.is_dir():
            continue
        name = path.relative_to(site).as_posix()
        # Gradio generates one data-only UUID on its first launch.
        if (
            name == "gradio/hash_seed.txt"
            and name not in remaining
            and path.stat().st_size == 32
            and re.fullmatch(rb"[0-9a-f]{32}", path.read_bytes())
        ):
            continue
        with path.open("rb") as stream:
            digest = hashlib.file_digest(stream, "sha256").hexdigest()
        if remaining.pop(name, None) != digest:
            raise ValueError("Unexpected or changed UI file")
    if remaining:
        raise ValueError("Incomplete UI layer")


def validate(expected):
    jit = getattr(sys, "_jit", None)
    if not (
        sys.implementation.name == "cpython"
        and sys.version_info[:3] == (3, 14, 11)
        and sys.maxsize == 2**63 - 1
        and platform.machine().lower() in {"amd64", "x86_64"}
        and not sysconfig.get_config_var("Py_GIL_DISABLED")
        and sys._is_gil_enabled()
        and jit
        and jit.is_enabled() == (os.getenv("SUITE_JIT") != "0")
        and Path(sys.executable).samefile(expected)
    ):
        raise SystemExit("CPython 3.14.11 x64 GIL with requested JIT state required")
    if Path(sys.executable).absolute() != Path(expected):
        raise SystemExit("Interpreter path changed")
    if Path(expected) == BUNDLED:
        return
    root = Path(sys.prefix).resolve()
    cfg = root / "pyvenv.cfg"
    if (
        sys.prefix == sys.base_prefix
        or not cfg.is_file()
        or (
            "include-system-site-packages=false"
            not in cfg.read_text("utf8").lower().replace(" ", "").splitlines()
        )
    ):
        raise SystemExit("Isolated virtual environment required")
    import cryptography
    import psutil

    for module in (psutil, cryptography):
        if not Path(module.__file__).resolve().is_relative_to(root):
            raise SystemExit("External core package")


def role_python(role, **kwargs):
    try:
        guard = runpy.run_path(str(ROOT / "scripts/role_guard.py"))
        return guard["authorize"](role, **kwargs)
    except Exception:
        raise SystemExit("ROLE_DENIED") from None


def public_status():
    return runpy.run_path(str(ROOT / "qwen4-stack/suite_v3.py"))["report"]()


def role_process(role, binding, argv):
    python, _ = role_python(role, final=True, expected=binding)
    if not argv:
        raise SystemExit("ROLE_DENIED")
    if argv == ["--runtime-check"]:
        print(
            json.dumps(
                dict(
                    role=role,
                    **public_status(),
                    python=sys.version.split()[0],
                    gil=sys._is_gil_enabled(),
                    jit=sys._jit.is_enabled(),
                )
            )
        )
        return
    script, *args = argv
    allowed = [
        ROOT / name
        for name in (
            "suite.py",
            "Start-AI-Suite.py",
            "qwen4-stack/orchestrator.py",
            "qwen4-stack/suite-api.py",
            "qwen4-stack/feedback-learning.py",
            "qwen4-stack/unified-image-pipeline.py",
            "qwen4-stack/lora-bench.py",
            "qwen4-stack/preset-examples.py",
            "qwen4-stack/image-bench-v3.py",
            "qwen4-stack/video-bench.py",
            "qwen4-stack/model-knowledge.py",
            "qwen4-stack/import-documents.py",
            "qwen4-stack/model-maintenance.py",
            "qwen4-stack/verify-installed.py",
            "qwen4-stack/suite-self-maintenance-2026-12-22.py",
            "qwen4-stack/health.py",
            "qwen4-stack/suite_daily_report.py",
            "qwen4-stack/suite_lora_classifier.py",
            "qwen4-stack/moss-tts.py",
            "qwen4-stack/archive-search.py",
            "qwen4-stack/suite_image_tail.py",
            "qwen4-stack/suite_astra_controls.py",
            "qwen4-stack/suite_unsloth_worker.py",
        )
    ]
    if role == "training":
        if argv not in (
            [str(allowed[-1])],
            [str(allowed[0]), "--compute-profile", "training"],
        ):
            raise SystemExit("ROLE_DENIED")
    elif role != "ai" or Path(script) == allowed[-1]:
        raise SystemExit("ROLE_DENIED")
    if (
        Path(script) == allowed[0]
        and args[:1] == ["--compute-profile"]
        and args != ["--compute-profile", role]
    ):
        raise SystemExit("ROLE_DENIED")
    if (
        Path(script) not in allowed
        or Path(script).resolve() != Path(script)
        or Path(script).is_symlink()
    ):
        raise SystemExit("ROLE_DENIED")
    ui = (args == ["--ui-check"] and Path(script) == allowed[0]) or (
        Path(script) == ROOT / "Start-AI-Suite.py" and "--check" not in args
    )
    if ui:
        if role != "ai":
            raise SystemExit("ROLE_DENIED")
        return desktop(args)
    sys.path.append(sysconfig.get_path("purelib"))
    if role == "ai":
        validate(str(python))
    if Path(script) == ROOT / "qwen4-stack/suite_astra_controls.py":
        deps = ROOT / "tools/astra-control-deps"
        if deps.is_dir() and deps.resolve() == deps:
            sys.path.append(str(deps))
    sys.path.insert(0, str(Path(script).parent))
    sys.argv = [script, *args]
    runpy.run_path(script, run_name="__main__")


def select():
    # Inventory and registry records are hints, never authorization to run code.
    explicit = os.getenv("SUITE_PYTHON")
    local = ROOT / (
        ".venv/Scripts/python.exe" if os.name == "nt" else ".venv/bin/python"
    )
    if os.name == "nt" and (
        not BUNDLED.is_file() or (explicit and Path(explicit) != BUNDLED)
    ):
        raise SystemExit("ROLE_DENIED")
    choices = [Path(explicit)] if explicit else []
    choices.append(BUNDLED if BUNDLED.is_file() else local)
    for path in dict.fromkeys(choices):
        if (
            not path.is_absolute()
            or path.drive.startswith(chr(92) * 2)
            or ".." in path.parts
            or not path.is_file()
        ):
            continue
        try:
            probe = subprocess.run(
                [str(path), "-sP", "-B", __file__, "--probe", str(path)],
                check=False,
                capture_output=True,
                timeout=15,
                cwd=ROOT,
            )
        except (OSError, subprocess.TimeoutExpired):
            continue
        if probe.returncode == 0:
            if explicit and path != Path(explicit):
                print(
                    "Selected Python unavailable or incompatible. Using Suite Python. "
                    "Requires isolated CPython 3.14.11 x64 GIL, requested JIT, "
                    "psutil and cryptography.",
                    file=sys.stderr,
                )
            return path
    raise SystemExit("No compatible Suite runtime. Check SUITE_PYTHON and SUITE_JIT.")


def desktop(args):
    # -S retains the venv prefix on CPython 3.14. Only this process gets the
    # locked UI wheels. No .pth execution, environment injection or module swaps.
    isolated = bool(sys.flags.no_site)
    if isolated:
        try:
            verify_layer(UI_SITE, ROOT / "scripts/ui-lock.json", UI_DIGEST)
        except (ValueError, OSError):
            raise SystemExit(
                "UI package verification failed. Repair the Suite installation."
            ) from None
        sys.path.append(str(UI_SITE))
    os.environ["GRADIO_ANALYTICS_ENABLED"] = "False"
    import gradio
    import tomlkit

    if gradio.__version__ != "6.34.0" or tomlkit.__version__ != "0.14.0":
        raise SystemExit(
            "Expected Gradio 6.34.0 and tomlkit 0.14.0 in the UI environment."
        )
    if isolated:
        for module in (gradio, tomlkit):
            if not Path(module.__file__).resolve().is_relative_to(UI_SITE):
                raise SystemExit("Unexpected UI package origin")
        # Give optional AI integrations access to this interpreter's own packages.
        sys.path.append(sysconfig.get_path("purelib"))
    if args == ["--ui-check"]:
        print(
            json.dumps(
                {
                    **public_status(),
                    "gradio": gradio.__version__,
                    "tomlkit": tomlkit.__version__,
                    "layer": isolated,
                    "jit": sys._jit.is_enabled(),
                }
            )
        )
        return
    script = str(ROOT / "Start-AI-Suite.py")
    sys.path.insert(0, str(ROOT))
    if "--api" in args and "--desktop" not in args and "--webui" not in args:
        args.append("--webui")
    sys.argv = [script, *args]
    runpy.run_path(script, run_name="__main__")


if __name__ == "__main__":
    os.environ.pop("PYTHONPATH", None)
    if len(sys.argv) == 3 and sys.argv[1] == "--probe":
        validate(sys.argv[2])
    elif sys.argv[1:2] == ["--approved-process"]:
        role_process(sys.argv[2], sys.argv[3], sys.argv[4:])
    elif sys.argv[1:] == [str(ROOT / "suite.py"), "--system"]:
        print(json.dumps(public_status()))
    elif sys.argv[1:2] == ["--ui-process"]:
        desktop(sys.argv[2:])
    else:
        launch = sys.argv[1:]
        check = launch[:2] == [str(ROOT / "suite.py"), "--runtime-check"]
        profile = launch[:2] == [str(ROOT / "suite.py"), "--compute-profile"]
        if check or profile:
            if len(launch) != 3 or launch[2] not in ("ai", "training"):
                raise SystemExit("ROLE_DENIED")
            role = launch[2]
            if check:
                if os.name != "nt":
                    raise SystemExit("ROLE_UNSUPPORTED")
                launch = ["--runtime-check"]
        else:
            role = "ai"
        key = "SUITE_UNSLOTH_PYTHON" if role == "training" else "SUITE_PYTHON"
        if os.name == "nt" and (
            check or profile or (key in os.environ and os.environ[key] != str(BUNDLED))
        ):
            python, binding = role_python(role, machine_only=check)
            env = {
                k: v
                for k, v in os.environ.items()
                if not k.upper().startswith("PYTHON")
            }
            env.update(PYTHON_JIT="1", SUITE_VERIFIED_RUNTIME="1")
            raise SystemExit(
                subprocess.call(
                    [
                        str(python),
                        "-sP",
                        "-S",
                        "-B",
                        __file__,
                        "--approved-process",
                        role,
                        binding,
                        *launch,
                    ],
                    cwd=ROOT,
                    env=env,
                )
            )
        python = select()
        os.environ["SUITE_PYTHON"] = str(python)
        os.environ["SUITE_VERIFIED_RUNTIME"] = "1"
        if sys.argv[1:] == ["--runtime-check"]:
            code = (
                "import json,sys,runpy; status=runpy.run_path(sys.argv[1])['report'](); "
                "print(json.dumps(dict(**status,python=sys.version.split()[0],"
                "gil=sys._is_gil_enabled(),jit=sys._jit.is_enabled())))"
            )
            raise SystemExit(
                subprocess.call(
                    [
                        str(python),
                        "-sP",
                        "-B",
                        "-c",
                        code,
                        str(ROOT / "qwen4-stack/suite_v3.py"),
                    ]
                )
            )
        script, *args = sys.argv[1:]
        if args == ["--ui-check"] or (
            Path(script) == ROOT / "Start-AI-Suite.py"
            and ("--desktop" in args or "--webui" in args or "--api" in args)
            and "--check" not in args
        ):
            flags = ["-S"] if BUNDLED.is_file() and python != BUNDLED else []
            raise SystemExit(
                subprocess.call(
                    [str(python), "-sP", "-B", *flags, __file__, "--ui-process", *args],
                    cwd=ROOT,
                )
            )
        raise SystemExit(
            subprocess.call([str(python), "-s", "-B", script, *args], cwd=ROOT)
        )
