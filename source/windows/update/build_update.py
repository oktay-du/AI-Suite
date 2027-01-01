"""Reproducible source overlay. Produces a private offline candidate, never installs."""

import argparse
import io
import zipfile
from pathlib import Path

from av_update import (
    PAYLOAD,
    PHASES,
    create,
    decode,
    encode,
    filelist,
    read,
    require,
    sha,
    unpack,
)
from updater import TAG

ROOT = Path(__file__).resolve().parent


def archive(files):
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w") as z:
        for name, body in sorted(files.items()):
            info = zipfile.ZipInfo(name, date_time=(2026, 12, 28, 0, 0, 0))
            info.create_system = 3
            info.external_attr = 0o100600 << 16
            z.writestr(info, body, compress_type=zipfile.ZIP_DEFLATED, compresslevel=8)
    return stream.getvalue()


def candidate(report, source_bundle=None):
    source_root = (
        ROOT.parent / "payload" if (ROOT.parent / "payload").is_dir() else ROOT.parent
    )
    files = {
        "payload/" + p: (
            source_bundle.read(p) if source_bundle else read(source_root / p)
        )
        for p in PAYLOAD
    }
    for name in (
        "av_update.py",
        "build_update.py",
        "bases.json",
        "OFFLINE.md",
        "test_update.py",
        "channel.py",
        "updater.py",
        "onefile.py",
        "test_updater.py",
        "UPDATER.md",
    ):
        files["update/" + name] = read(ROOT / name)
    source = sha(filelist(files))
    m = {
        "schema": "AV-UPDATE-1",
        "app_id": "suite",
        "platform": "windows-x64",
        "version": TAG.removeprefix("v"),
        "build": "matrix.4." + source[:12],
        "revision": source,
        "origin": "Private Suite source snapshot, source overlay for an existing installation",
        "config_schema": {"read": ["0", "1"], "write": "1"},
        "no_start": True,
        "entrypoints": {phase: "update/av_update.py" for phase in PHASES},
        "adapter": "trusted-python-offline-v1",
        "settings": [{"id": "main", "format": "json", "merge": "preserve-user-values"}],
        "files_manifest": "files.sha256",
        "accepted_base": decode(files["update/bases.json"]),
        "dependencies": [
            "CPython 3.14.11 x64",
            "psutil 7.2.2",
            "existing Suite and dependencies",
        ],
        "windows_binaries": True,
        "requires_build": False,
        "activation": "withheld",
        "test_report": "test-report.json",
    }
    files["test-report.json"] = encode(report)
    files["app-update.json"] = encode(m)
    files["files.sha256"] = filelist(files)
    data = archive(files)
    require(unpack(data, sha(data), "suite")[0] == m, "SELF_CHECK")
    return data, files, m


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("directory", type=Path)
    p.add_argument("report", type=Path)
    args = p.parse_args()
    data, files, m = candidate(decode(read(args.report.absolute())))
    out = args.directory.absolute()
    out.mkdir(mode=0o700)
    name = "suite-" + m["version"] + "-" + m["build"] + "-windows-x64.zip"
    create(out / name, data)
    create(out / (name + ".sha256"), filelist({name: data}))
    for item in ("app-update.json", "files.sha256", "test-report.json"):
        create(out / item, files[item])
    print(name, sha(data), len(data), m["revision"])
