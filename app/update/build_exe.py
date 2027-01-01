"""Offline Windows amd64 builder. Never run a downloaded Python or a package hook."""

import argparse
import io
import os
import subprocess
import tempfile
import zipfile
from pathlib import Path

from av_update import create, filelist, read, require, sha
from build_update import archive
from onefile import HERE, build
from windows_menu import VERSION

INPUTS = {
    "cffi-2.1.1-cp314-cp314-win_amd64.whl": "3222ba5d678f80a030e6afbcc33dc1ae5cb45facabb61cee2c7016b8432fde48",
    "cryptography-50.0.0-cp311-abi3-win_amd64.whl": "bd1c592e4d5974f0d08d4888e432157adba757c66da0246918e43677fafa2d30",
    "psutil-7.2.2-cp37-abi3-win_amd64.whl": "eb7e81434c8d223ec4a219b5fc1c47d0417b12be7ea866e24fb5ad6e84b3d988",
    "pycparser-3.12-py3-none-any.whl": "a076f3f489b39b43ed13563a1dafe42447445bec2e294154ec5c57fcdda4c85e",
    "python-3.14.11-embed-amd64.zip": "52b9775fe08eb7344068fb2ea161482cd78fdccbbe921603271cd60aaaec5964",
}


def runtime(folder, go_root):
    files = {"Go-LICENSE.txt": read(go_root / "LICENSE")}
    for name, digest in INPUTS.items():
        data = read(folder / name)
        require(sha(data) == digest, "RUNTIME_HASH")
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            for item in z.infolist():
                if not item.is_dir():
                    require(item.filename not in files, "DUPLICATE")
                    files[item.filename] = z.read(item)
    files["python314._pth"] = b"python314.zip\r\n.\r\nsuite.pyz\r\n"
    return files


def program(package, private=None):
    data = build(package, private=private)
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        files = {name: z.read(name) for name in z.namelist()}
    files["windows_menu.py"] = read(HERE / "windows_menu.py")
    files["__main__.py"] = (
        b"import sys, os\n"
        b"if sys.version_info[:3]!=(3,14,11) or not sys._is_gil_enabled(): raise SystemExit('RUNTIME_MISMATCH')\n"
        b"jit=getattr(sys,'_jit',None)\n"
        b"if os.getenv('SUITE_RUNTIME_TRACE')=='1' or not (jit and jit.is_enabled()): print('setup', bool(jit and jit.is_available()), bool(jit and jit.is_enabled()), sys._is_gil_enabled(), file=sys.stderr)\n"
        b"import windows_menu\nraise SystemExit(windows_menu.main())\n"
    )
    return archive(files)


def compile_exe(files, go_root, destination):
    opts = dict(
        os.environ,
        GOOS="windows",
        GOARCH="amd64",
        CGO_ENABLED="0",
        GOTOOLCHAIN="local",
        GOENV="off",
        GOFLAGS="",
        GOPROXY="off",
        GOWORK="off",
    )
    with tempfile.TemporaryDirectory() as directory:
        folder = Path(directory).resolve()
        create(folder / "runtime.zip", archive(files))
        create(folder / "windows_host.go", read(HERE / "windows_host.go"))
        subprocess.run(
            [
                go_root / "bin" / ("go.exe" if os.name == "nt" else "go"),
                "build",
                "-trimpath",
                "-ldflags=-s -w -buildid=",
                "-o",
                "host.exe",
                "windows_host.go",
            ],
            cwd=folder,
            env=opts,
            check=True,
        )
        result = read(folder / "host.exe")
    create(destination, result)
    create(destination.with_suffix(".exe.sha256"), filelist({destination.name: result}))
    print(destination.name, len(result), sha(result), flush=True)


def main():
    parser = argparse.ArgumentParser()
    for key in ("inputs", "go_root", "package", "destination"):
        parser.add_argument(key, type=Path)
    parser.add_argument("--private", type=Path)
    args = parser.parse_args()
    go_root = args.go_root.absolute()
    files = runtime(args.inputs.absolute(), go_root)
    private = args.private.absolute() if args.private else None
    label = "Privat" if private else "Updater"
    files["suite.pyz"] = program(read(args.package.absolute()), private)
    compile_exe(
        files,
        go_root,
        args.destination.absolute() / f"AI-Suite-{label}-{VERSION}-win-x64.exe",
    )


if __name__ == "__main__":
    main()
