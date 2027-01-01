"""Local-only release entry point. Emit exactly one installer/updater per version."""

import argparse
import hashlib
import io
import json
import zipfile
from pathlib import Path

import av_update as av
from build_update import archive, candidate

HERE = Path(__file__).resolve().parent


def main():
    parser = argparse.ArgumentParser()
    for k in ("inputs", "go", "setup", "destination"):
        parser.add_argument(k, type=Path)
    parser.add_argument("--private", type=Path)
    args = parser.parse_args()
    setup = args.setup.read_bytes()
    digest = hashlib.sha256(setup).hexdigest()
    (HERE / "install_digest.py").write_text(f'DIGEST = "{digest}"\n')
    from build_exe import compile_exe, program, runtime
    from updater import TAG

    with zipfile.ZipFile(io.BytesIO(setup)) as source:
        data, files, meta = candidate(
            {
                "scope": "private combined setup and in-place update",
                "windows_native": False,
                "activation": "withheld",
            },
            source_bundle=source,
        )
    assert TAG == "v" + meta["version"]
    version = TAG.removeprefix("v")
    # Check the packaged source as data. Never import from the payload.
    if (
        f'VERSION = "{version}"'.encode()
        not in files["payload/suite_updates.py"].splitlines()
    ):
        raise ValueError("App and installer versions differ")
    with zipfile.ZipFile(io.BytesIO(setup)) as bundle:
        assert bundle.testzip() is None
        assert all(bundle.read(n) == files["payload/" + n] for n in av.PAYLOAD)
        assert ".venv/Scripts/python.exe" in bundle.namelist()
        assert "qwen4-stack/suite-settings.json" in bundle.namelist()
    files = runtime(args.inputs.absolute(), args.go.absolute())
    with zipfile.ZipFile(
        io.BytesIO(program(data, args.private.absolute() if args.private else None))
    ) as app:
        entries = {name: app.read(name) for name in app.namelist()}
    for name in ("desktop_install.py", "install_digest.py"):
        entries[name] = (HERE / name).read_bytes()
    files["suite.pyz"] = archive(entries)
    files["setup.zip"] = setup
    name = "AI-Suite-" + TAG + "-Setup-Update-win-x64.exe"
    compile_exe(files, args.go.absolute(), args.destination.absolute() / name)
    print(
        json.dumps(
            dict(
                tag=TAG,
                setup_sha256=digest,
                overlay_sha256=av.sha(data),
                managed_files=len(av.PAYLOAD),
            )
        )
    )


if __name__ == "__main__":
    main()
