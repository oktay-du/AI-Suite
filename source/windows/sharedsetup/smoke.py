"""Exercise the unmodified SharedSetup engine with an isolated Wine test ID."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import uuid

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("loader", type=Path)
parser.add_argument("drive_root", type=Path)
parser.add_argument("payload", type=Path)
parser.add_argument("engine", type=Path)
parser.add_argument("profile", type=Path)
args = parser.parse_args()
drive = args.drive_root.resolve()
identity = "suite-qa-" + uuid.uuid4().hex[:12]
land = drive / identity
land.mkdir()
report = land / "result.txt"


def windows(path):
    return "S:\\" + str(Path(path).resolve().relative_to(drive)).replace("/", "\\")


def call(exe, *values, error=None):
    report.unlink(missing_ok=True)
    env = {**os.environ, "SHAREDSETUP_REPORT": windows(report), "HF_HUB_OFFLINE": "1",
           "GRADIO_ANALYTICS_ENABLED": "False", "PYTHONDONTWRITEBYTECODE": "1"}
    argv = [str(args.loader), str(exe), *(windows(v) if isinstance(v, Path) else v for v in values)]
    job = subprocess.run(argv, env=env, timeout=180, capture_output=True, text=True)
    if error is None:
        assert job.returncode == 0, (values[0:2], job.returncode, report.read_text() if report.exists() else job.stderr[:500])
    else:
        assert job.returncode != 0 and error in report.read_text(), (values[0:2], error)
    return job.stdout


def pack(version, label):
    p = land / f"profile-{label}.json"
    p.write_text(json.dumps({**profile, "Version": version}), encoding="utf-8")
    exe = land / f"{label}.exe"
    call(args.engine, "--pack", p, args.payload, exe)
    return exe


profile = json.loads(args.profile.read_text("utf-8"))
profile.update(Id=identity, Name="AI Suite QA", Folder=identity)
flags = ("--confirm", "--accept", "--no-links", "--no-path")
base = pack(profile["Version"], "base")
info = land / "inventory.json"
call(base, "--info", info)
inventory = json.loads(info.read_text("utf-8"))["Files"]
assert inventory["LICENSE"].lower() == hashlib.sha256((args.payload / "LICENSE").read_bytes()).hexdigest()
destination = land / "app"
call(base, "--plan", "install", destination, "--no-links", "--no-path")
assert not destination.exists()
call(base, "--apply", "install", destination, *flags)
assert (destination / "AI-Suite.exe").is_file()
print("PASS inventory, license and clean install", flush=True)

cli = destination / "AI-Suite-CLI.exe"
call(cli, "--check")
assert "report" in call(cli, "--contract")
print("PASS Windows launcher check and CLI contract", flush=True)

settings = destination / "qwen4-stack/suite-settings.json"
settings.write_text('{"schema":0,"qwen4":{"idle_seconds":72},"example":"synthetic"}\n', encoding="utf-8")
before = settings.read_bytes()
readme = args.payload / "NOTICE.md"
original = readme.read_bytes()
try:
    readme.write_bytes(original + b"\nPrivate QA fixture.\n")
    next_version = pack("1.5.1", "fixture-update")
finally:
    readme.write_bytes(original)
call(base, "--apply", "update", destination, *flags, error="Version")
call(next_version, "--apply", "update", destination, *flags)
assert settings.read_bytes() == before and (destination / "NOTICE.md").read_bytes() != original
call(next_version, "--apply", "rollback", destination, "--confirm", "--no-links", "--no-path")
assert settings.read_bytes() == before and (destination / "NOTICE.md").read_bytes() == original
print("PASS update, version gate, protected legacy settings and rollback", flush=True)

call(base, "--apply", "uninstall", destination, "--confirm", "--remove-program", "--no-links", "--no-path")
assert settings.read_bytes() == before and not cli.exists()
print("PASS uninstall preserves configuration", flush=True)
