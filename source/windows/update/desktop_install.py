"""Fresh, offline Windows setup. Publish a complete directory only after verification."""

import argparse
import io
import os
import shutil
import sys
import tempfile
import zipfile
from pathlib import Path

import av_update as av
import updater
from install_digest import DIGEST


def archive():
    data = av.read(Path(sys.argv[0]).absolute().with_name("setup.zip"))
    av.require(av.sha(data) == DIGEST, "INSTALLATION_HASH")
    return zipfile.ZipFile(io.BytesIO(data))


def destination(root, runtime):
    av.require(
        root.is_absolute() and root.parent != root and ".." not in root.parts,
        "INVALID_ROOT",
    )
    av.relative(root.name)
    if runtime:
        root = updater.discover(root, [])
        target = root / ".venv"
        av.require(not av.plain(target, directory=True, missing=True), "RUNTIME_EXISTS")
    else:
        target = root
        if av.plain(target, directory=True, missing=True):
            av.require(not any(target.iterdir()), "FOLDER_NOT_EMPTY")
        for parent in root.parents:
            if (parent / "AI-Suite-WebUI.py").is_file():
                raise av.Stop("NESTED_INSTALLATION")
    return target


def plan(root, runtime, bundle):
    target = destination(root, runtime)
    parent = target.parent
    default = updater.home().parent / "Programs"
    if not av.plain(parent, directory=True, missing=True):
        av.require(parent == default, "PARENT_MISSING")
        av.plain(parent.parent, directory=True)
        parent = parent.parent
    rows = []
    seen = set()
    total = 0
    for entry in bundle.infolist():
        name = av.relative(entry.filename)
        if runtime:
            if not name.startswith(".venv/"):
                continue
            name = name[6:]
        av.require(not entry.is_dir() and name.casefold() not in seen, "INVALID_MEMBER")
        seen.add(name.casefold())
        rows.append((entry, name))
        total += entry.file_size
    av.require(
        ("scripts/python.exe" if runtime else ".venv/scripts/python.exe") in seen,
        "INCOMPLETE_INSTALLER",
    )
    if not runtime:
        av.require(
            {"ai-suite.exe", "ai-suite-cli.exe", "ai-suite-webui.py", av.SETTINGS}
            <= seen,
            "INCOMPLETE_INSTALLER",
        )
    av.require(
        total < 600 * 1024**2
        and shutil.disk_usage(parent).free > total + 128 * 1024**2,
        "DISK_SPACE",
    )
    av.require(
        len(str(target)) + max(len(n) for _, n in rows) + 25 < 255,
        "SHORTER_PATH_REQUIRED",
    )
    return target, rows, total


def publish(root, runtime, bundle, rows, target, launcher):
    if runtime:
        av.stopped([root], launcher=launcher)
    target.parent.mkdir(exist_ok=True)
    av.plain(target.parent, directory=True)
    staging = Path(tempfile.mkdtemp(dir=target.parent, prefix=".suite-"))
    try:
        av.plain(staging, directory=True)
        for i, (entry, name) in enumerate(rows):
            if i % 1500 == 0:
                print(f"Einrichtung läuft … {i * 100 // len(rows)} %", flush=True)
            body = bundle.read(entry)
            if name.startswith("models/") and name.endswith(".ini"):
                text = body.decode("utf-8-sig")
                body = text.replace(
                    "C:\\AI\\models\\", str(root / "models") + "\\"
                ).encode()
            path = staging / name
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("xb") as stream:
                stream.write(body)
            av.require(av.sha(path.read_bytes()) == av.sha(body), "POSTCHECK")
        av.require(destination(root, runtime) == target, "TARGET_CHANGED")
        av.plain(target.parent, directory=True)
        existed = target.exists()
        if existed:
            target.rmdir()
        try:
            # On Windows rename never replaces an existing destination.
            os.rename(staging, target)
        except BaseException:
            if existed and not target.exists():
                target.mkdir()
            raise
    finally:
        if staging.exists():
            shutil.rmtree(staging)
    print("Einrichtung abgeschlossen. Keine Dienste gestartet.")
    print("Start per Doppelklick:", root / "AI-Suite.exe")


def run(argv, ask=input, launcher=None):
    parser = argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument("--root", type=Path, required=True)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--install", action="store_true")
    mode.add_argument("--runtime", action="store_true")
    action = parser.add_mutually_exclusive_group()
    action.add_argument("--check", action="store_true")
    action.add_argument("--apply", action="store_true")
    args = parser.parse_args(argv)
    av.require(sys.platform == "win32" and sys.maxsize > 2**32, "WINDOWS_X64_REQUIRED")
    with archive() as bundle:
        target, rows, total = plan(args.root, args.runtime, bundle)
        print(
            "Offline-Einrichtung",
            updater.TAG,
            "|",
            target,
            "|",
            round(total / 1024**2),
            "MiB",
        )
        if args.runtime:
            print(
                "Nur die lokale Python-Umgebung wird hinzugefügt. Keine bestehenden Dateien werden ersetzt."
            )
        else:
            print(
                "Neue AI Suite mit Python 3.14.11. Modelle und externe Programme sind separat."
            )
        if args.check:
            av.require(bundle.testzip() is None, "INSTALLATION_HASH")
            print("Nur Vorschau. Keine Installation.")
            return False
        if (
            args.apply
            or ask("Zum Einrichten INSTALL eingeben, sonst Enter: ").strip()
            == "INSTALL"
        ):
            publish(args.root, args.runtime, bundle, rows, target, launcher)
            return True
        print("Abgebrochen. Keine Dateien installiert.")
        return False
