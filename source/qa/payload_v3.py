"""Rebuild only a disposable Suite payload from hash-pinned test dependencies."""

import hashlib
import json
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "windows"))
from create_payload import create


def check(desktop, fixture, embedded):
    with fixture.open("rb") as stream:
        if (
            hashlib.file_digest(stream, "sha256").hexdigest()
            != "d9bfc43e4e15fede92bde2340bf48924ac52c9230f8cf6538603bd129d09e449"
        ):
            raise ValueError("Untrusted runtime fixture")
    prefix = ".suite-runtime-31411/Lib/site-packages/"
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp)
        with zipfile.ZipFile(fixture) as z:
            hashes = json.loads(z.read("scripts/ui-lock.json"))
            for name, digest in hashes.items():
                target = base / prefix / name
                if target.resolve() != target or not target.is_relative_to(
                    base / prefix
                ):
                    raise ValueError("Unexpected dependency path")
                data = z.read(prefix + name)
                if hashlib.sha256(data).hexdigest() != digest:
                    raise ValueError("Dependency integrity check failed")
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(data)
        out = base / "temporary.zip"
        create(desktop, base / prefix, embedded, out, shared=True)
        with zipfile.ZipFile(out) as z:
            assert z.testzip() is None
            assert not any(n.startswith(".venv/") for n in z.namelist())
            assert not any(
                n.endswith(("runtime-approval.json", "runtime-approval.sha256"))
                for n in z.namelist()
            )
            lock = z.read("scripts/ui-lock.json")
            assert json.loads(lock) == hashes
            assert hashlib.sha256(lock).hexdigest().encode() in z.read(
                "scripts/runtime_select.py"
            )
            for name in (
                "scripts/role_guard.py",
                "qwen4-stack/suite_v3.py",
                "suite.py",
                "Start-AI-Suite.py",
                "qwen4-stack/Qwen4Stack.ps1",
                "qwen4-stack/suite_training.py",
                "suite_matrix.py",
            ):
                assert z.read(name) == (ROOT / "app" / name).read_bytes()
            print("PASS disposable Windows payload", len(hashes), "locked files")


if __name__ == "__main__":
    check(*map(Path, sys.argv[1:]))
