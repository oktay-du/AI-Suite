"""Reject drift in app release metadata, including the archived program sources."""

import ast
import hashlib
import sys
import json
import re
import tarfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def literal(raw: bytes, name: str) -> str:
    values = [
        ast.literal_eval(node.value)
        for node in ast.parse(raw).body
        if isinstance(node, ast.Assign)
        and any(isinstance(t, ast.Name) and t.id == name for t in node.targets)
    ]
    if len(values) != 1 or not isinstance(values[0], str):
        raise ValueError(f"Use a single string literal for {name}")
    return values[0]


def verify() -> None:
    app = ROOT / "app"
    version = literal((app / "suite_updates.py").read_bytes(), "VERSION")
    if not re.fullmatch(r"(?:0|[1-9]\d*)(?:\.(?:0|[1-9]\d*)){2}", version):
        raise ValueError("The app needs a stable three-part version")
    files = [
        "qwen4-stack/suite-core.py",
        "suite_updates.py",
        "qwen4-stack/suite-openapi.json",
    ]
    if literal((app / files[0]).read_bytes(), "SUITE_VERSION") != version:
        raise ValueError("Core metadata differs from the app")
    if json.loads((app / files[2]).read_bytes())["info"]["version"] != version:
        raise ValueError("OpenAPI metadata differs from the app")
    for tree in (app, ROOT / "windows"):
        if literal((tree / "update/updater.py").read_bytes(), "TAG") != "v" + version:
            raise ValueError(f"Incorrect release tag in {tree.name}")
    for path in (
        "app/scripts/launcher.go",
        "app/update/desktop_windows.go",
        "windows/update/desktop_windows.go",
    ):
        if re.findall(r'"AI Suite (\d+\.\d+\.\d+)"', (ROOT / path).read_text()) != [
            version
        ]:
            raise ValueError(f"Incorrect version in {path}")
    artifacts = Path(sys.argv[1]) if len(sys.argv) == 2 else ROOT / "artifacts"
    with (
        zipfile.ZipFile(artifacts / "AI-Suite-Windows-x64.zip") as win,
        tarfile.open(artifacts / "AI-Suite-Linux-x64.tar.gz") as linux,
    ):
        for name in files:
            raw = (app / name).read_bytes()
            path = "AI-Suite/" + name
            stream = linux.extractfile(path)
            if stream is None or stream.read() != raw or win.read(path) != raw:
                raise ValueError(f"Archive source mismatch for {name}")
    if len(sys.argv) == 2:
        installer = artifacts / f"AI-Suite-v{version}-SharedSetup-v2-win-x64.exe"
        lock = json.loads(installer.with_suffix(".exe.lock.json").read_bytes())
        if lock["appVersion"] != version or lock["appId"] != "suite":
            raise ValueError("SharedSetup identity mismatch")
        if hashlib.sha256(installer.read_bytes()).hexdigest() != lock["installerDigest"].lower():
            raise ValueError("Installer checksum mismatch")
        print(f"AI Suite {version} desktop, installer and lock verified")
        return
    installers = list((ROOT / "windows").glob("*/*.exe"))
    if installers != [
        ROOT / "windows" / version / f"AI-Suite-v{version}-Setup-Update-win-x64.exe"
    ]:
        raise ValueError("Expected a single installer matching the app")
    print(
        f"AI Suite {version} | core, OpenAPI, launchers, release tags, archives and installer name agree"
    )


if __name__ == "__main__":
    verify()
