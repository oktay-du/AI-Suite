"""Private Windows diagnostic. No application, package import or fallback."""

import hashlib
import json
import os
import re
import runpy
import stat
import subprocess
import sys
import sysconfig
from importlib import machinery, metadata
from pathlib import Path

PINS = {
    "ai": {
        "torch": "2.17.0.dev20261228+cu135",
        "unsloth": "2024.8",
        "unsloth_zoo": None,
    },
    "training": {
        "torch": "2.14.1+cu132",
        "unsloth": "2026.12.17",
        "unsloth_zoo": "2026.12.14",
    },
}


def require(ok):
    if not ok:
        raise ValueError("DENIED")


def local(path):
    p = Path(path)
    require(p.is_absolute() and ".." not in p.parts)
    if os.name == "nt":
        require(re.fullmatch(r"[a-zA-Z]:", p.drive))
        require(
            all(
                ":" not in part and not part.endswith((" ", "."))
                for part in p.parts[1:]
            )
        )
        import ctypes

        require(ctypes.windll.kernel32.GetDriveTypeW(p.anchor) == 3)
    for part in (*reversed(p.parents), p):
        s = part.lstat()
        require(
            not stat.S_ISLNK(s.st_mode)
            and not (getattr(s, "st_file_attributes", 0) & 0x400)
        )
    require(p.resolve(strict=True) == p)
    return p


def digest(p):
    with local(p).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def policy(path, pin):
    raw = local(path).read_bytes()
    require(hashlib.sha256(raw).hexdigest() == pin)
    data = json.loads(raw)
    require("schema" not in data or data["schema"] != 3)
    return data


def packages(site, role, *, machine=False):
    site = local(site)
    expected = PINS[role]
    if machine and role == "ai":
        expected = {"torch": expected["torch"]}
    versions = {k: [] for k in expected}
    for entry in site.iterdir():
        if entry.name.lower().endswith((".dist-info", ".egg-info")):
            local(entry)
            if entry.is_dir():
                local(
                    entry
                    / (
                        "METADATA"
                        if entry.name.lower().endswith(".dist-info")
                        else "PKG-INFO"
                    )
                )
            dist = metadata.PathDistribution(entry)
            name = re.sub(r"[-_.]+", "_", dist.metadata["Name"].lower())
            if name in versions:
                versions[name].append(dist.version)
    for name, version in expected.items():
        spec = machinery.PathFinder.find_spec(name, [str(site)])
        if version is None:
            require(not versions[name] and spec is None)
        else:
            require(versions[name] == [version] and spec is not None and spec.origin)
            require(local(spec.origin) == local(site / name / "__init__.py"))


def preflight(cfg, role, requested):
    require(role in PINS)
    # Compare spelling before any filesystem operation on an untrusted request.
    require(requested == cfg[role]["exe"])
    paths = {k: local(cfg[k]["exe"]) for k in ("base", *PINS)}
    base = paths["base"].parent
    require(paths["base"] == base / "python.exe")
    roots = [paths[k].parents[1] for k in PINS]
    require(len({base, *roots}) == 3)
    require(not paths["ai"].samefile(paths["training"]))
    exe = paths[role]
    root = exe.parents[1]
    require(exe == root / "Scripts" / "python.exe")
    # The Windows redirector can consult a nearer config before the venv root.
    for folder in (exe.parent, base, base.parent):
        require(not os.path.lexists(folder / "pyvenv.cfg"))
    for name in ("python314.dll", "python3.dll", "python.exe.local"):
        require(not os.path.lexists(exe.parent / name))
    for k in ("base", role):
        require(digest(paths[k]) == cfg[k]["sha256"])
    require(digest(base / "python314.dll") == cfg["base"]["dll_sha256"])
    for folder in (exe.parent, base, root):
        for name in ("python._pth", "python314._pth"):
            require(not os.path.lexists(folder / name))
    settings = local(root / "pyvenv.cfg")
    require(digest(settings) == cfg[role]["cfg_sha256"])
    values = {}
    for line in settings.read_text("utf-8").splitlines():
        if not line.strip():
            continue
        key, sep, value = line.partition("=")
        key = key.strip().lower()
        require(sep and key not in values)
        values[key] = value.strip()
    require(local(values["home"]) == base)
    require(values["include-system-site-packages"].lower() == "false")
    if "executable" in values:
        require(local(values["executable"]) == paths["base"])
    packages(root / "Lib/site-packages", role, machine=cfg.get("schema") == 3)
    return exe, root, base


def match_paths(actual, expected):
    require(len(actual) == len(expected))
    for value, trusted in zip(actual, expected, strict=True):
        require(local(value) == trusted and trusted.samefile(value))


def identity(exe, root, base, actual):
    expected = (
        exe,
        root,
        base,
        base / "python.exe",
        root / "Lib/site-packages",
        base / "python314.dll",
    )
    match_paths(actual, expected)


def runtime():
    require(
        sys.implementation.name == "cpython"
        and sys.version_info[:3] == (3, 14, 11)
        and sys.flags.no_site
        and sys.flags.safe_path
        and sys.flags.no_user_site
        and sys.maxsize == 2**63 - 1
        and not sysconfig.get_config_var("Py_GIL_DISABLED")
        and sys._is_gil_enabled()
        and sys._jit.is_enabled()
    )


def child(exe, root, base):
    import ctypes

    runtime()
    require(sysconfig.get_platform() == "win-amd64")
    buf = ctypes.create_unicode_buffer(32768)
    size = ctypes.windll.kernel32.GetModuleFileNameW(
        ctypes.c_void_p(sys.dllhandle), buf, len(buf)
    )
    require(0 < size < len(buf))
    identity(
        exe,
        root,
        base,
        (
            sys.executable,
            sys.prefix,
            sys.base_prefix,
            sys._base_executable,
            sysconfig.get_path("purelib"),
            buf.value,
        ),
    )


def v3():
    return runpy.run_path(
        str(Path(__file__).resolve().parents[1] / "qwen4-stack/suite_v3.py")
    )


def selection(args):
    mode, file, pin, role, *rest = args
    if mode == "check":
        require(not rest and sys.flags.isolated)
        variable = {"ai": "SUITE_PYTHON", "training": "SUITE_UNSLOTH_PYTHON"}[role]
        requested = os.environ[variable]
    else:
        require(mode == "_child" and len(rest) == 1)
        requested = rest[0]
    state, cfg = v3()["machine"]()
    require(state != "invalid")
    if state != "approved":
        cfg = policy(file, pin)
    return preflight(cfg, role, requested)


def run(args):
    mode, file, pin, role, *_ = args
    require(mode in ("check", "_child") and os.name == "nt")
    require(
        sys.flags.no_site
        and sys.flags.safe_path
        and sys.flags.no_user_site
        and sys.dont_write_bytecode
    )
    exe, root, base = selection(args)
    if mode == "_child":
        child(exe, root, base)
        print("PASS", role)
        return
    require(sys.flags.isolated and Path(sys.executable).is_absolute())
    launch(file, pin, role, exe, base)


def system_directory():
    import ctypes

    buf = ctypes.create_unicode_buffer(32768)
    size = ctypes.windll.kernel32.GetSystemDirectoryW(buf, len(buf))
    require(0 < size < len(buf))
    return local(buf.value)


def launch(file, pin, role, exe, base):
    system = system_directory()
    env = {"SystemRoot": str(system.parent), "PYTHON_JIT": "1", "PATH": str(system)}
    result = subprocess.run(
        [
            str(exe),
            "-sP",
            "-S",
            "-B",
            str(local(__file__)),
            "_child",
            file,
            pin,
            role,
            str(exe),
        ],
        env=env,
        cwd=base,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        timeout=30,
        check=False,
    )
    require(
        result.returncode == 0
        and not result.stderr
        and result.stdout.strip() == f"PASS {role}".encode()
    )
    print("PASS", role)


if __name__ == "__main__":
    try:
        run(sys.argv[1:])
    except Exception:
        print("DENIED", file=sys.stderr)
        sys.exit(1)


def authorize(role, *, final=False, expected=None, machine_only=False):
    """Select a trusted external role. Registry denial cannot fall through to v2."""
    root = Path(__file__).resolve().parents[1]
    try:
        require(sys.platform == "win32" and os.getenv("SUITE_JIT") != "0")
        api = v3()
        state, cfg = api["machine"]()
        key = {"ai": "SUITE_PYTHON", "training": "SUITE_UNSLOTH_PYTHON"}[role]
        if state == "approved":
            requested = os.environ.get(key, cfg[role]["exe"])
            if role == "ai" and requested == str(
                root / ".suite-runtime-31411/Scripts/python.exe"
            ):
                requested = cfg[role]["exe"]
            binding = "v3-" + api["fingerprint"](cfg).hex()
        else:
            require(state == "missing" and not machine_only and key in os.environ)
            require(expected is None or expected.startswith("v2-"))
            pin = local(root / "runtime-approval.sha256").read_text("ascii").strip()
            cfg = policy(root / "config/runtime-approval.json", pin)
            requested = os.environ[key]
            binding = "v2-" + pin
        require(not final or expected == binding)
        require(not final or expected.startswith(("v2-", "v3-")))
        exe, prefix, base = preflight(cfg, role, requested)
        if final:
            child(exe, prefix, base)
            if state == "approved":
                sys._suite_v3_verified = api["receipt"](cfg, role)
        return exe, binding
    except Exception:
        raise PermissionError("ROLE_DENIED") from None


def approved(role, *, final=False, expected=None):
    return authorize(role, final=final, expected=expected)[0]
