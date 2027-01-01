"""Prepare a fresh desktop folder. Keep previous installations as rollback copies."""

import argparse
import configparser
import os
import platform
import subprocess
import sys
import sysconfig
from pathlib import Path

ROOT = Path(__file__).absolute().parent
sys.path.insert(0, str(ROOT / "update"))
import av_update as av

PROFILES = tuple(
    "models/llm/qwen4-35b-a3b/" + p
    for p in ("models.ini", "models-lu.ini", "models-omp.ini")
)
MODE = "qwen4-stack/suite-runtime-mode.json"


def verify(root):
    manifest = av.decode(av.read(root / "distribution.json"))
    platform = "windows" if os.name == "nt" else "linux"
    av.require(manifest["platform"] == platform, "WRONG_PLATFORM")
    hashes = manifest["sha256"]
    required = set(av.read(root / "scripts/source-files.txt").decode().splitlines())
    required.update(
        ["AI-Suite.exe", "AI-Suite-CLI.exe"] if platform == "windows" else ["AI-Suite"]
    )
    av.require(required == hashes.keys(), "INCOMPLETE_MANIFEST")
    for name, digest in hashes.items():
        av.require(
            av.sha(av.read(root / av.relative(name))) == digest, "CHANGED_FILE " + name
        )
    return hashes


def plan(root, old):
    for name in (av.SETTINGS, av.PIN, MODE):
        av.require(not av.plain(root / name, missing=True), "USE_A_FRESH_FOLDER")
    if old is None:
        return {}
    av.plain(old, directory=True)
    av.require(
        not old.is_relative_to(root) and not root.is_relative_to(old),
        "SEPARATE_FOLDERS_REQUIRED",
    )
    av.plain(old / "AI-Suite-WebUI.py")
    changes = {}
    for name in (av.SETTINGS, av.PIN, MODE, *PROFILES):
        if not av.plain(old / name, missing=True):
            continue
        raw = av.read(old / name)
        if name == av.SETTINGS:
            raw = av.Suite().migrate(raw)
            av.require(av.Suite().migrate(raw) == raw, "NOT_IDEMPOTENT")
        elif name == MODE:
            av.require(av.decode(raw).get("mode") in ("omp", "lu"), "MODE_CONFLICT")
        elif name == av.PIN:
            pins = av.decode(raw)
            for key, vendor in (("intel", "intel"), ("rtx", "nvidia")):
                av.require(
                    isinstance(pins.get(key), str) and vendor in pins[key].lower(),
                    "DEVICE_CONFLICT",
                )
        else:
            config = configparser.ConfigParser(interpolation=None, delimiters=("=",))
            config.read_string("[header]\n" + raw.decode("utf-8-sig"))
            av.require(
                {"qwen4-35b-a3b-iq2s", "qwen4-vision", "botpsy-0.8b"}
                <= set(config.sections()),
                "PROFILE_CONFLICT",
            )
        changes[name] = raw
    av.require(changes, "NO_LOCAL_SETTINGS")
    return changes


def prepare(root, old):
    changes = plan(root, old)
    # Only the bundled defaults are relocatable. Existing paths remain exact.
    for name in PROFILES:
        if name not in changes:
            text = av.read(root / name).decode("utf-8-sig")
            prefix = "C:\\AI\\models\\"
            lines = []
            for line in text.splitlines(keepends=True):
                key, eq, value = line.partition("=")
                if value.strip().startswith(prefix):
                    suffix = value.strip()[len(prefix) :].replace("\\", "/")
                    line = key + eq + " " + str(root / "models" / suffix) + "\n"
                lines.append(line)
            changes[name] = "".join(lines).encode()
    return changes


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--from-install", type=Path, help="Previous Suite folder on this computer"
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="Check package and migration without installing",
    )
    args = parser.parse_args()
    av.require(
        sys.version_info[:3] == (3, 14, 11)
        and sys.implementation.name == "cpython"
        and sys.maxsize == 2**63 - 1
        and sys._is_gil_enabled()
        and platform.machine().lower() in ("amd64", "x86_64")
        and not sysconfig.get_config_var("Py_GIL_DISABLED"),
        "PYTHON_31411_X64_REQUIRED",
    )
    print(
        "Setup runtime: JIT available/enabled",
        bool(getattr(sys, "_jit", None) and sys._jit.is_available()),
        bool(getattr(sys, "_jit", None) and sys._jit.is_enabled()),
        "GIL",
        sys._is_gil_enabled(),
    )
    hashes = verify(ROOT)
    if args.from_install and ".." in args.from_install.parts:
        raise av.Stop("USE_FULL_PREVIOUS_FOLDER_PATH")
    old = args.from_install.absolute() if args.from_install else None
    changes = prepare(ROOT, old)
    env = ROOT / ".venv"
    av.require(not av.plain(env, directory=True, missing=True), "USE_A_FRESH_FOLDER")
    print(
        "Package verified. Local settings and profiles to prepare:",
        len(changes),
        flush=True,
    )
    for name in changes:
        print(name)
    if args.check:
        return
    try:
        import ensurepip
        import venv

        ensurepip.version()
    except ImportError as exc:
        raise av.Stop("FULL_PYTHON_WITH_VENV_AND_PIP_REQUIRED") from exc
    env.mkdir(mode=0o700)
    venv.EnvBuilder(with_pip=True).create(env)
    python = env / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    pip = [str(python), "-I", "-m", "pip", "--isolated", "--disable-pip-version-check"]
    subprocess.run(
        [
            *pip,
            "install",
            "--only-binary=:all:",
            "--require-hashes",
            "-r",
            str(ROOT / "requirements.lock"),
        ],
        check=True,
    )
    subprocess.run([*pip, "check"], check=True)
    av.require(
        verify(ROOT) == hashes and prepare(ROOT, old) == changes, "SOURCE_CHANGED"
    )
    for name, data in changes.items():
        if name in hashes:
            av.replace(ROOT / name, data, hashes[name])
        else:
            av.write_new(ROOT / name, data)
    for name, data in changes.items():
        av.require(av.read(ROOT / name) == data, "VERIFY_FAILED")
    print("Ready. No services started. Keep your old folder for rollback.")


if __name__ == "__main__":
    # The first isolated stage discards inherited Python configuration. Only
    # the verified script directory and the interpreter's own paths are used.
    if (
        sys.flags.ignore_environment
        and os.getenv("PYTHON_JIT") == "1"
        and not sys.flags.no_site
        and sys.version_info[:3] == (3, 14, 11)
        and not bool(getattr(sys, "_jit", None) and sys._jit.is_enabled())
        and not os.getenv("SUITE_SETUP_STAGE")
    ):
        clean = {
            k: v for k, v in os.environ.items() if not k.upper().startswith("PYTHON")
        }
        clean.update(PYTHON_JIT="1", SUITE_SETUP_STAGE="1")
        sys.exit(
            subprocess.call(
                [
                    sys.executable,
                    "-s",
                    "-P",
                    "-B",
                    str(ROOT / "desktop_setup.py"),
                    *sys.argv[1:],
                ],
                env=clean,
            )
        )

    try:
        main()
    except (
        av.Stop,
        OSError,
        configparser.Error,
        UnicodeError,
        subprocess.CalledProcessError,
    ) as error:
        sys.exit(
            "Setup stopped ("
            + (str(error) if isinstance(error, av.Stop) else type(error).__name__)
            + "). Retry in a fresh folder."
        )
