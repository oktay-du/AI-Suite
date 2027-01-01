"""Create the Windows app directory without invoking an installer or launching the app."""

import argparse
import ast
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

from create_payload import av, create

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / "app"
PROFILE = ROOT / "windows/sharedsetup/suite.json"
RUNTIME = "d9bfc43e4e15fede92bde2340bf48924ac52c9230f8cf6538603bd129d09e449"
EMBED = "52b9775fe08eb7344068fb2ea161482cd78fdccbbe921603271cd60aaaec5964"
PREFIX = ".suite-runtime-31411/Lib/site-packages/"


def verify(path, expected):
    with path.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != expected:
            raise ValueError(f"Hash mismatch: {path.name}")


def reuse(archive, wheels):
    # Reuse only the approved UI layer, never stale app code or local settings.
    verify(archive, RUNTIME)
    with zipfile.ZipFile(archive) as source:
        for name, digest in json.loads(source.read("scripts/ui-lock.json")).items():
            av.relative(name)
            data = source.read(PREFIX + name)
            if av.sha(data) != digest:
                raise ValueError("Invalid cached dependency")
            path = wheels / name
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("xb") as output:
                output.write(data)


def unpack(packed, target, profile):
    with zipfile.ZipFile(packed) as source:
        names = set(source.namelist())
        required = {
            profile["Entry"],
            "AI-Suite-CLI.exe",
            "scripts/role_guard.py",
            "scripts/runtime_select.py",
            "qwen4-stack/suite_v3.py",
            ".suite-runtime-31411/Scripts/python.exe",
            *profile["Licenses"],
        }
        if not required <= names or any(n.startswith(".venv/") for n in names):
            raise ValueError("Incomplete or unexpected payload")
        for name in sorted(names):
            av.relative(name)
            path = target / name
            path.parent.mkdir(exist_ok=True, parents=True)
            with source.open(name) as stream, path.open("xb") as output:
                shutil.copyfileobj(stream, output)
    lock = (target / "scripts/ui-lock.json").read_bytes()
    if av.sha(lock).encode() not in (target / "scripts/runtime_select.py").read_bytes():
        raise ValueError("UI lock mismatch")
    for name, digest in json.loads(lock).items():
        av.relative(name)
        verify(target / PREFIX / name, digest)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--embedded", type=Path, required=True)
    parser.add_argument(
        "--locked-runtime", type=Path, help="Optional, pinned private test archive"
    )
    args = parser.parse_args()
    if not __debug__ or sys.version_info[:3] != (3, 14, 11) or sys.maxsize < 2**32:
        raise SystemExit("Use Python 3.14.11 x64 without -O")
    target = args.destination.absolute()
    if os.path.lexists(target) or target.resolve().is_relative_to(APP):
        raise SystemExit("Provide a new destination outside app/")
    verify(args.embedded, EMBED)
    profile = json.loads(PROFILE.read_bytes())
    (version,) = [
        ast.literal_eval(node.value)
        for node in ast.parse((APP / "suite_updates.py").read_bytes()).body
        if isinstance(node, ast.Assign)
        and any(isinstance(n, ast.Name) and n.id == "VERSION" for n in node.targets)
    ]
    if profile["Id"] != "suite" or profile["Version"] != version:
        raise ValueError("SharedSetup profile mismatch")
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
        work = Path(tmp).resolve()
        output = work / "desktop"
        subprocess.run(
            [sys.executable, "-B", str(APP / "scripts/check_public.py")], check=True
        )
        subprocess.run(
            [
                sys.executable,
                "-B",
                str(APP / "scripts/build_desktop.py"),
                str(output),
                "--platform",
                "windows",
            ],
            check=True,
        )
        wheels = work / "deps"
        if args.locked_runtime:
            reuse(args.locked_runtime, wheels)
        else:
            subprocess.run(
                [
                    "uv",
                    "pip",
                    "install",
                    "--python-platform",
                    "x86_64-pc-windows-msvc",
                    "--python-version",
                    "3.14.11",
                    "--only-binary",
                    ":all:",
                    "--require-hashes",
                    "--target",
                    str(wheels),
                    "--link-mode",
                    "copy",
                    "-r",
                    str(APP / "requirements.lock"),
                ],
                check=True,
                env={**os.environ, "UV_PYTHON_DOWNLOADS": "never"},
            )
        packed = work / "payload.zip"
        create(
            output / "AI-Suite-Windows-x64.zip",
            wheels,
            args.embedded,
            packed,
            shared=True,
        )
        shutil.rmtree(wheels)
        shutil.rmtree(output)
        payload = work / "payload"
        unpack(packed, payload, profile)
        if os.path.lexists(target):
            raise FileExistsError(target)
        payload.rename(target)
    print(f"AI Suite {version} ready at {target}")


if __name__ == "__main__":
    main()
