"""Read-only machine approval and safe public discovery, with no package imports."""

import hashlib
import json
import os
import re
import sys
from pathlib import Path, PureWindowsPath

KEY = r"SOFTWARE\App-Verbund\SharedSetup\v3"
VALUE = "PythonApproval"
ROLES = ("ai", "training")
PINS = {
    "base": {},
    "ai": {"torch": "2.17.0.dev20261228+cu135", "cuda": "13.5"},
    "training": {
        "torch": "2.14.1+cu132",
        "cuda": "13.2",
        "unsloth": "2026.12.17",
        "unsloth_zoo": "2026.12.14",
    },
}


GUI = ("obsidian", "omp-studio", "lu", "kiri", "readest", "kiwix-desktop")


def paths(apps, windows):
    exe = ".exe" if windows else ""

    def binary(folder, name):
        return apps / folder / (name + exe)

    config = {
        "comfy": apps
        / "ComfyUI"
        / ".venv"
        / ("Scripts/python.exe" if windows else "bin/python"),
        "unsloth": binary("unsloth/Scripts" if windows else "unsloth/bin", "unsloth"),
        "kiwix": binary("bin", "kiwix-serve"),
        "omp": binary("bin", "omp"),
    }
    for name in GUI:
        config[name] = binary(
            name, name if windows or name == "obsidian" else "squashfs-root/AppRun"
        )
    return config


def inventory(root):
    """Report only local file presence, never readiness, URLs or user locations."""
    from functools import cache

    @cache
    def safe(path):
        if not path.is_absolute() or str(path).startswith(("//", chr(92) * 2)):
            return False
        if path.parent != path and not safe(path.parent):
            return False
        return (
            not path.is_symlink() and not getattr(path, "is_junction", lambda: False)()
        )

    def present(path):
        try:
            return safe(path) and path.is_file()
        except OSError:
            return False

    result = {
        name: present(path) for name, path in paths(root, os.name == "nt").items()
    }
    result["comfy"] &= present(root / "ComfyUI/main.py")
    return result


def require(ok):
    if not ok:
        raise ValueError("INVALID_APPROVAL")


def unique(pairs):
    data = dict(pairs)
    require(len(data) == len(pairs))
    return data


def executable(raw, role):
    require(type(raw) is str and 0 < len(raw) <= 32767)
    require(re.fullmatch(r"[a-zA-Z]:\\[^:*?\"<>|/\x00-\x1f]+", raw))
    raw.encode("utf-8")
    path = PureWindowsPath(raw)
    require(str(path) == raw and ".." not in path.parts)
    for part in path.parts[1:]:
        require(not part.endswith((" ", ".")))
        require(
            not re.fullmatch(r"(?i)(con|prn|aux|nul|com[0-9]|lpt[0-9])(?:\..*)?", part)
        )
    require(path.name.lower() == "python.exe")
    if role != "base":
        require(path.parent.name.lower() == "scripts")
    return path.parent if role == "base" else path.parents[1]


def decode(raw):
    require(type(raw) is str and len(raw.encode("utf-8")) <= 131072)
    doc = json.loads(raw, object_pairs_hook=unique)
    require(
        type(doc) is dict and doc.keys() == {"schema", "python", "gil", "jit", *PINS}
    )
    require(type(doc["schema"]) is int and doc["schema"] == 3)
    require(doc["python"] == "3.14.11" and doc["gil"] is True and doc["jit"] is True)
    roots = set()
    for role, pins in PINS.items():
        row = doc[role]
        extra = "dll_sha256" if role == "base" else "cfg_sha256"
        require(type(row) is dict and row.keys() == {"exe", "sha256", extra, *pins})
        require(all(row[k] == v for k, v in pins.items()))
        for key in ("sha256", extra):
            require(type(row[key]) is str and re.fullmatch("[0-9a-f]{64}", row[key]))
        roots.add(executable(row["exe"], role))
    require(len(roots) == 3)
    return doc


def read_value():
    import winreg

    with winreg.OpenKey(
        winreg.HKEY_LOCAL_MACHINE,
        KEY,
        0,
        winreg.KEY_QUERY_VALUE | winreg.KEY_WOW64_64KEY,
    ) as key:
        raw, kind = winreg.QueryValueEx(key, VALUE)
    require(kind == winreg.REG_SZ)
    return raw


def machine():
    if sys.platform != "win32":
        return "unsupported", None
    try:
        raw = read_value()
    except FileNotFoundError:
        return "missing", None
    except (OSError, ValueError, TypeError, ImportError):
        return "invalid", None
    try:
        return "approved", decode(raw)
    except (ValueError, TypeError, RecursionError, OverflowError):
        return "invalid", None


def fingerprint(doc):
    return hashlib.sha256(
        json.dumps(doc, sort_keys=True, separators=(",", ":")).encode()
    ).digest()


def receipt(doc, role):
    return (
        os.getpid(),
        role,
        sys.executable,
        sys.prefix,
        sys.base_prefix,
        fingerprint(doc),
    )


def status():
    state, doc = machine()
    verified = bool(
        doc
        and any(
            getattr(sys, "_suite_v3_verified", None) == receipt(doc, role)
            for role in ROLES
        )
    )
    return {
        "schema": 3,
        "appId": "suite",
        "roles": list(ROLES),
        "approval": state,
        "verified": verified,
    }


def report():
    return {
        "sharedSetupV3": status(),
        "systemDiscovery": {
            "platform": sys.platform if sys.platform in ("win32", "linux") else "other",
            "python": ".".join(map(str, sys.version_info[:3])),
            "bits": 64 if sys.maxsize > 2**32 else 32,
            "portableFiles": inventory(
                Path(__file__).resolve().parents[2] / "AI-Suite-runtime/apps"
            ),
            "gil": getattr(sys, "_is_gil_enabled", lambda: None)(),
            "jit": getattr(getattr(sys, "_jit", None), "is_enabled", lambda: None)(),
        },
    }


def worker_command(script, interpreter=None, flags=()):
    """Keep the direct child handle for cancellation, recheck external roles in it."""
    import runpy

    root = Path(__file__).resolve().parents[1]
    python = Path(interpreter or sys.executable)
    if sys.platform != "win32":
        return [str(python), *flags, str(script)]
    if (
        not python.is_absolute()
        or python.drive.startswith(chr(92) * 2)
        or ".." in python.parts
    ):
        raise PermissionError("ROLE_DENIED")
    if python == root / ".suite-runtime-31411/Scripts/python.exe":
        if python.is_symlink() or python.resolve() != python:
            raise PermissionError("ROLE_DENIED")
        return [str(python), *flags, str(script)]
    guard = runpy.run_path(str(root / "scripts/role_guard.py"))
    exe, binding = guard["authorize"]("ai")
    if (
        getattr(sys, "_suite_v3_verified", None) is not None
        and not status()["verified"]
    ):
        raise PermissionError("ROLE_DENIED")
    if python != exe:
        raise PermissionError("ROLE_DENIED")
    return [
        str(exe),
        "-sP",
        "-S",
        "-B",
        "-X",
        "utf8",
        str(root / "scripts/runtime_select.py"),
        "--approved-process",
        "ai",
        binding,
        str(script),
    ]


def private_environment(env):
    """Do not propagate credentials or an inherited management identity."""
    return {
        key: value
        for key, value in env.items()
        if key.upper()
        not in {
            "SUITE_MANAGED_ID",
            "SUITE_LOCAL_CONTROL",
            "AWS_SECRET_ACCESS_KEY",
            "SSH_AUTH_SOCK",
            "GITHUB_TOKEN",
            "HF_TOKEN",
            "OPENAI_API_KEY",
            "ANTHROPIC_API_KEY",
        }
        and not key.upper().endswith(("_TOKEN", "_KEY", "_SECRET", "_PASSWORD"))
    }


def companion(path, *, python=False):
    """A vendor-owned executable is never a fallback for an approved Suite role."""
    if sys.platform != "win32":
        return
    path = Path(path)
    if (
        not path.is_absolute()
        or path.drive.startswith(chr(92) * 2)
        or ".." in path.parts
    ):
        raise PermissionError("LOCAL_EXECUTABLE_REQUIRED")
    state, doc = machine()
    if python and state == "invalid":
        raise PermissionError("ROLE_DENIED")
    try:
        import runpy

        local = runpy.run_path(
            str(Path(__file__).resolve().parents[1] / "scripts/role_guard.py")
        )["local"]
        if not local(path).is_file():
            raise ValueError("Missing executable")
    except (OSError, ValueError):
        raise PermissionError("LOCAL_EXECUTABLE_REQUIRED") from None
    if doc and (
        any(path == Path(doc[k]["exe"]) for k in PINS)
        or (python and path.stat().st_nlink != 1)
    ):
        raise PermissionError("Use the role-specific Suite launcher")
