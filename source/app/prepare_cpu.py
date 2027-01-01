"""Install verified CPU assets beside the source checkout. No admin rights or global installs."""

import argparse
import hashlib
import ntpath
import os
import platform
import shutil
import sys
import tarfile
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "qwen4-stack"))
from suite_cpu import MODELS
from suite_transport import public_open

BINARY = {
    "Linux": (
        "ubuntu-x64.tar.gz",
        "225f8bc8050b5a897390e2d686dff5c61603c1f830351d2c2563855ad09f9dd5",
    ),
    "Windows": (
        "win-cpu-x64.zip",
        "00c6c040dd4937e81dd1a0c9960a2e7c26d6b72eb80c0c69d4c42e1f679c21fc",
    ),
}
SOURCES = {
    "granite-1b": (
        "ibm-granite/granite-4.0-h-1b-GGUF",
        "da3d737121a96f3c9a316685212376257a7f167b74380855666dd488d6af3bcb",
    ),
    "qwen2.5-0.5b": (
        "Qwen/Qwen2.5-0.5B-Instruct-GGUF",
        "74a4da8c9fdbcd15bd1f6d01d621410d31c6fc00986f5eb687824e7b93d7a9db",
    ),
    "qwen3-embedding": (
        "Qwen/Qwen3-Embedding-0.6B-GGUF",
        "06507c7b42688469c4e7298b0a1e16deff06caf291cf0a5b278c308249c3e439",
    ),
    "qwen3-reranker": (
        "ggml-org/Qwen3-Reranker-0.6B-Q8_0-GGUF",
        "22c9979ce4fbcdc5acdc310c6641c32797eff1aa980b8f7a2db8a8ea23429a48",
    ),
}


def verify(path, digest):
    with path.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != digest:
            raise ValueError(f"SHA-256 mismatch for {path.name}. No file replaced.")


def obtain(url, destination, digest):
    if destination.exists():
        verify(destination, digest)
        return
    with tempfile.TemporaryDirectory(dir=destination.parent) as directory:
        item = Path(directory) / destination.name
        with public_open(url, timeout=180) as response, item.open("xb") as output:
            shutil.copyfileobj(response, output)
        verify(item, digest)
        # Never overwrite a file created by another process during download.
        if os.name == "nt":
            item.rename(destination)
        else:
            os.link(item, destination)


def extract(archive, root, system):
    with tempfile.TemporaryDirectory(dir=root) as folder:
        staged = Path(folder) / "llama-b13735"
        if system == "Windows":
            with zipfile.ZipFile(archive) as download:
                for item in download.infolist():
                    if (
                        item.orig_filename != item.filename
                        or any(ntpath.isreserved(part) for part in item.filename.split("/") if part)
                        or not (staged / item.filename)
                        .resolve()
                        .is_relative_to(staged.resolve())
                        or ":" in item.filename
                        or "\\" in item.filename
                        or ".." in Path(item.filename).parts
                    ):
                        raise ValueError("Invalid archive member")
                    download.extract(item, staged)
        else:
            with tarfile.open(archive) as download:
                for item in download:
                    if not (
                        item.isfile() or item.isdir() or item.issym() or item.islnk()
                    ):
                        raise ValueError("Unsupported archive member")
                    download.extract(item, folder, filter="data")
        exe = "llama-server.exe" if system == "Windows" else "llama-server"
        if not (staged / exe).is_file():
            raise RuntimeError("Missing llama-server executable")
        staged.rename(root / staged.name)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--runtime", type=Path, default=ROOT.parent / "AI-Suite-runtime"
    )
    root = parser.parse_args().runtime.resolve()
    system = platform.system()
    if system not in BINARY or platform.machine().lower() not in ("x86_64", "amd64"):
        parser.error("Supported targets: Windows x64 and Linux x86-64")
    root.mkdir(parents=True, exist_ok=True)
    if not (root / "llama-b13735").exists():
        suffix, digest = BINARY[system]
        name = "llama-b13735-bin-" + suffix
        with tempfile.TemporaryDirectory(dir=root) as folder:
            archive = Path(folder) / name
            obtain(
                "https://github.com/ggml-org/llama.cpp/releases/download/b13735/"
                + name,
                archive,
                digest,
            )
            extract(archive, root, system)
    else:
        print("Existing llama-b13735 directory preserved. No binary update.")
    for model, (repo, digest) in SOURCES.items():
        filename = MODELS[model][0]
        print(filename, flush=True)
        obtain(
            f"https://huggingface.co/{repo}/resolve/main/{filename}",
            root / filename,
            digest,
        )


if __name__ == "__main__":
    main()
