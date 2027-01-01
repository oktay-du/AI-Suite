"""Create private x64 desktop candidates from the reviewed source list."""

import argparse
import hashlib
import json
import os
import subprocess
import tarfile
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def build(output, platform):
    windows = platform == "windows"
    label = "AI-Suite-" + ("Windows" if windows else "Linux") + "-x64"
    output.mkdir(parents=True, exist_ok=True)
    if output.is_relative_to(ROOT):
        raise ValueError("Use a build directory outside the source tree")
    env = dict(
        os.environ,
        GOOS=platform,
        GOARCH="amd64",
        CGO_ENABLED="0",
        GOPROXY="off",
        GOTOOLCHAIN="local",
        GOTELEMETRY="off",
    )
    with tempfile.TemporaryDirectory(dir=output) as temp:
        base = Path(temp)

        def compile_go(source, name, flags=""):
            subprocess.run(
                [
                    os.environ.get("SUITE_GO", "go"),
                    "build",
                    "-trimpath",
                    "-ldflags=-s -w -buildid= " + flags,
                    "-o",
                    str(base / name),
                    source,
                ],
                cwd=ROOT,
                check=True,
                env=env,
            )
            return base / name

        sources = {}
        for name in (ROOT / "scripts/source-files.txt").read_text("utf8").splitlines():
            item = ROOT / name
            if (
                not item.is_file()
                or item.resolve() != item
                or not item.is_relative_to(ROOT)
            ):
                raise ValueError("Unexpected source path")
            sources[name] = item
        launch = "AI-Suite-CLI.exe" if windows else "AI-Suite"
        sources[launch] = compile_go("scripts/launcher.go", launch)
        if windows:
            sources["AI-Suite.exe"] = compile_go(
                "update/desktop_windows.go", "AI-Suite.exe", "-H windowsgui"
            )
        record = {
            "platform": platform,
            "sha256": {
                k: hashlib.sha256(p.read_bytes()).hexdigest()
                for k, p in sources.items()
            },
        }
        index = base / "distribution.json"
        index.write_text(
            json.dumps(record, sort_keys=True, indent=2) + "\n", encoding="utf8"
        )
        sources[index.name] = index
        archive = output / (label + (".zip" if windows else ".tar.gz"))
        result = base / archive.name
        if windows:
            with zipfile.ZipFile(
                result, "w", compression=zipfile.ZIP_DEFLATED
            ) as bundle:
                for name, path in sources.items():
                    bundle.write(path, "AI-Suite/" + name)
        else:
            with tarfile.open(result, "w:gz") as bundle:
                for name, path in sources.items():
                    info = bundle.gettarinfo(str(path), "AI-Suite/" + name)
                    info.uid = info.gid = 0
                    info.uname = info.gname = ""
                    info.mode = 0o755 if name in (launch, "Setup-Linux.sh") else 0o644
                    with path.open("rb") as stream:
                        bundle.addfile(info, stream)
        result.replace(archive)
        print(archive.name)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    parser.add_argument(
        "--platform", choices=["windows", "linux", "both"], default="windows"
    )
    args = parser.parse_args()
    for target in ["windows", "linux"] if args.platform == "both" else [args.platform]:
        build(args.output.resolve(), target)
