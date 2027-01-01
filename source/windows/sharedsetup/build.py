"""Build private AI Suite desktop archives and package Windows with pinned SharedSetup."""
import argparse
import ast
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import http.client
import ssl
import zipfile

WINDOWS = Path(__file__).resolve().parents[1]
ROOT = WINDOWS.parent
REPO = "oktay-du/SharedSetup"
TAG = "v2"
RELEASE = "20f0a15ff538a1cf357650c1f1ef338d671fe5a5f34de6fb9a9b8a8bc17f5398"
ENGINE = "ae4ee28c659efdd6b86be05d7963a298085c35e5c28c849826bf063a462ddeeb"
PROFILE = Path(__file__).with_name("suite.json")

sys.path.insert(0, str(WINDOWS))
from create_payload import create  # noqa: E402


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def check_latest(lock):
    connection = http.client.HTTPSConnection(
        "api.github.com", timeout=20, context=ssl.create_default_context()
    )
    try:
        connection.request("GET", f"/repos/{REPO}/releases/latest",
                           headers={"User-Agent": "AI-Suite-Release-Check"})
        with connection.getresponse() as response:
            require(response.status == 200, "Unexpected release response")
            limit = 2 * 1024 * 1024
            raw = response.read(limit + 1)
            require(len(raw) <= limit, "Release metadata too large")
            latest = json.loads(raw)
    finally:
        connection.close()
    asset = next(a for a in latest["assets"] if a["name"] == "SharedSetup-win-x64.zip")
    pinned = json.loads(lock.read_text("utf-8"))
    same = (
        latest["tag_name"] == pinned["setupVersion"]
        and asset["digest"] == "sha256:" + pinned["releaseDigest"].lower()
    )
    print("Pinned release current" if same else "SharedSetup changed. Review and rebuild.")
    return 0 if same else 2


def run(engine, arguments, runner, drive_root, drive_letter):
    def endpoint(path):
        if not runner:
            return str(path)
        relative = path.resolve().relative_to(drive_root)
        return drive_letter + ":\\" + str(relative).replace("/", "\\")
    command = [str(engine), *[endpoint(x) if isinstance(x, Path) else x for x in arguments]]
    env = dict(os.environ)
    if runner:
        env.pop("TMPDIR", None)
    subprocess.run([*runner, *command], check=True, timeout=300, env=env)


def build(args):
    require(__debug__, "Build checks require standard Python without -O")
    require(os.name == "nt" or args.runner, "Windows x64 or a Wine runner is required")
    require(digest(args.engine_zip) == RELEASE, "SharedSetup release SHA-256 mismatch")
    require(digest(args.baseline) == args.baseline_sha256.lower(), "Baseline SHA-256 mismatch")
    profile = json.loads(PROFILE.read_text("utf-8"))
    module = ast.parse((ROOT / "app/suite_updates.py").read_text("utf-8"))
    version, = [ast.literal_eval(stmt.value) for stmt in module.body
                if isinstance(stmt, ast.Assign) and any(isinstance(t, ast.Name)
                and t.id == "VERSION" for t in stmt.targets)]
    require(version == profile["Version"], "Suite profile version mismatch")
    destination = args.destination.resolve()
    require(not destination.exists(), "Use a new output directory")
    destination.parent.mkdir(parents=True, exist_ok=True)
    drive_root = args.wine_drive_root.resolve() if args.wine_drive_root else None
    require(not args.runner or drive_root, "Set --wine-drive-root to the isolated prefix drive_c")
    with tempfile.TemporaryDirectory(dir=drive_root or destination.parent) as tmp:
        work = Path(tmp)
        engine = work / "SharedSetup.exe"
        with zipfile.ZipFile(args.engine_zip) as bundle:
            engine.write_bytes(bundle.read(engine.name))
        require(digest(engine) == ENGINE, "SharedSetup executable SHA-256 mismatch")

        output = work / "output"
        subprocess.run([sys.executable, "-B", str(ROOT / "app/scripts/build_desktop.py"),
                        str(output), "--platform", "both"], check=True)
        desktop = output / "AI-Suite-Windows-x64.zip"
        with zipfile.ZipFile(desktop) as archive:
            requirements = work / "requirements.lock"
            requirements.write_bytes(archive.read("AI-Suite/requirements.lock"))
        wheels = work / "wheels"
        subprocess.run(["uv", "pip", "install", "--python-platform", "x86_64-pc-windows-msvc",
                        "--python-version", "3.14.11", "--only-binary", ":all:", "--require-hashes",
                        "--target", str(wheels), "--link-mode", "copy", "-r", str(requirements)],
                       check=True, env={**os.environ, "UV_PYTHON_DOWNLOADS": "never"})
        packed = work / "payload.zip"
        create(desktop, wheels, args.embedded, packed, shared=True)
        import shutil
        shutil.rmtree(wheels)
        payload = work / "payload"
        with zipfile.ZipFile(packed) as archive:
            names = archive.namelist()
            require(all(n in names for n in profile["Licenses"]), "Missing license")
            require({n for n in names if n.casefold().endswith(".exe")
                     and not n.startswith(".suite-runtime-31411/")} == {"AI-Suite.exe", "AI-Suite-CLI.exe"},
                    "Unexpected executable in application payload")
            require(not any(n.casefold().startswith(".venv/") for n in names), "Legacy venv collision")
            archive.extractall(payload)
        installer = output / f"AI-Suite-v{version}-SharedSetup-{TAG}-win-x64.exe"
        local_profile = work / "suite.json"
        local_profile.write_bytes(PROFILE.read_bytes())
        baseline = work / "suite-inventory.json"
        baseline.write_bytes(args.baseline.read_bytes())
        run(engine, ["--pack", local_profile, payload, installer, baseline, args.baseline_sha256],
            args.runner, drive_root, args.wine_drive_letter)
        lock = installer.with_suffix(".exe.lock.json")
        record = json.loads(lock.read_text("utf-8"))
        for key, value in {"setupVersion": TAG, "setupDigest": ENGINE,
                           "installerDigest": digest(installer), "profileDigest": digest(PROFILE)}.items():
            got = record[key] if key == "setupVersion" else record[key].lower()
            require(got == value, f"SharedSetup output mismatch: {key}")
        inventory = work / "inventory.json"
        run(installer, ["--info", inventory], args.runner, drive_root, args.wine_drive_letter)
        with zipfile.ZipFile(desktop) as archive:
            source = archive.read("AI-Suite/distribution.json")
        manifest = output / "source-manifest.json"
        manifest.write_bytes(source)
        record.update(releaseDigest=RELEASE, repository=REPO, appId=profile["Id"],
                      appVersion=version, appSourceDigest=digest(manifest),
                      appPackageDigest=digest(desktop), baselineDigest=digest(baseline), appSourceDigestKind="distribution.json")
        lock.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
        (output / "suite.json").write_bytes(PROFILE.read_bytes())
        baseline.rename(output / "suite-inventory.json")
        packed.rename(output / "AI-Suite-Windows-x64-runtime.zip")
        if output.stat().st_dev == destination.parent.stat().st_dev:
            output.rename(destination)
        else:
            import shutil
            with tempfile.TemporaryDirectory(dir=destination.parent) as publish:
                staged = Path(publish) / "output"
                shutil.copytree(output, staged)
                staged.rename(destination)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    latest = commands.add_parser("check")
    latest.add_argument("lock", type=Path)
    package = commands.add_parser("build")
    for name in ("engine_zip", "embedded", "destination"):
        package.add_argument(name, type=Path)
    package.add_argument("--runner", action="append", default=[],
                         help="Wine CLI prefix argument, repeat for each argument")
    package.add_argument("--baseline", type=Path, required=True)
    package.add_argument("--baseline-sha256", required=True)
    package.add_argument("--wine-drive-root", type=Path)
    package.add_argument("--wine-drive-letter", choices=list("ABCDEFGHIJKLMNOPQRSTUVWXYZ"), default="C")
    args = parser.parse_args()
    if args.command == "check":
        return check_latest(args.lock)
    build(args)
    return 0


if __name__ == "__main__":
    sys.exit(main())
