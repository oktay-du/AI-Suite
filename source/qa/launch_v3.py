"""Offline Windows or Linux launcher smoke test using an existing 1.5.5 archive."""

import hashlib
import json
import os
import shutil
import subprocess
import sys
import tarfile
import tempfile
import zipfile
from pathlib import Path


def check(archive):
    windows = archive.name.endswith(".zip")
    trusted = (
        "d9bfc43e4e15fede92bde2340bf48924ac52c9230f8cf6538603bd129d09e449"
        if windows
        else "36eb8737461d5f7f605cda63787cac4d1f71fdd7457cfa27a6639460c36c3e27"
    )
    with archive.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != trusted:
            raise ValueError("Unexpected 1.5.5 fixture digest")
    drive = Path(os.environ["WINEPREFIX"]) / "drive_c" if windows else None
    with tempfile.TemporaryDirectory(dir=drive, prefix="Suite Ä V3 ") as temp:
        dest = Path(temp)
        app = Path(__file__).resolve().parents[1] / "app"
        env = {
            k: v
            for k, v in os.environ.items()
            if not k.startswith(("SUITE_", "PYTHON"))
        }
        if windows:
            with zipfile.ZipFile(archive) as source:
                for member in source.infolist():
                    path = Path(member.filename)
                    if (
                        path.is_absolute()
                        or ".." in path.parts
                        or chr(92) in member.filename
                        or ":" in member.filename
                    ):
                        raise ValueError("Unexpected ZIP member")
                    if member.is_dir():
                        continue
                    target = dest / path
                    target.parent.mkdir(parents=True, exist_ok=True)
                    with source.open(member) as stream, target.open("xb") as output:
                        shutil.copyfileobj(stream, output)
            command = [env["loader"], "C:\\" + dest.name + "\\AI-Suite-CLI.exe"]
        else:
            with tarfile.open(archive) as source:
                for member in source:
                    path = Path(member.name)
                    if (
                        not (member.isfile() or member.isdir())
                        or path.is_absolute()
                        or ".." in path.parts
                        or path.parts[:1] != ("AI-Suite",)
                    ):
                        raise ValueError("Unexpected archive member")
                    if member.isdir():
                        continue
                    target = dest / path
                    target.parent.mkdir(parents=True, exist_ok=True)
                    with (
                        source.extractfile(member) as stream,
                        target.open("xb") as output,
                    ):
                        shutil.copyfileobj(stream, output)
                    if path.as_posix() == "AI-Suite/AI-Suite":
                        target.chmod(0o700)
            dest = dest / "AI-Suite"
            env.update(SUITE_PYTHON=sys.executable, HOME=temp)
            command = [str(dest / "AI-Suite")]
        for item in app.rglob("*.py"):
            output = dest / item.relative_to(app)
            if output.exists() or item.name == "suite_v3.py":
                shutil.copyfile(item, output)
        if windows:
            selector = dest / "scripts/runtime_select.py"
            digest = hashlib.sha256(
                (dest / "scripts/ui-lock.json").read_bytes()
            ).hexdigest()
            selector.write_bytes(
                selector.read_bytes().replace(b"@UI_SHA256@", digest.encode())
            )

        def run(*args, stdin="", deny=False, override=None):
            custom = env.copy()
            if override:
                custom["SUITE_PYTHON"] = override
            p = subprocess.run(
                [*command, *args],
                input=stdin.encode(),
                capture_output=True,
                env=custom,
                timeout=140,
                cwd=dest,
            )
            print(args, p.returncode, flush=True)
            if deny:
                assert p.returncode and b"ROLE_DENIED" in p.stderr, p.stderr[-500:]
            else:
                assert not p.returncode, p.stderr[-500:]
                return p.stdout

        expected = "missing" if windows else "unsupported"
        status = json.loads(run("--system"))
        assert status["sharedSetupV3"] == dict(
            schema=3,
            appId="suite",
            roles=["ai", "training"],
            approval=expected,
            verified=False,
        )
        assert temp not in json.dumps(status)
        assert b"1.5.5" in run("--version")
        assert b"No services started" in run("--check")
        runtime = json.loads(run("--runtime-check"))
        assert runtime["sharedSetupV3"] == status["sharedSetupV3"]
        assert runtime["python"] == "3.14.11" and runtime["gil"] and runtime["jit"]
        contract = json.loads(run("--contract"))
        assert (
            len(contract["actions"]) == 103
            and contract["sharedSetupV3"] == status["sharedSetupV3"]
        )
        cli = json.loads(run("capabilities.read"))["data"]
        rpc = json.dumps(
            dict(
                id=1,
                jsonrpc="2.0",
                method="tools/call",
                params=dict(name="capabilities.read", arguments={}),
            )
        )
        message = json.loads(run("--mcp", stdin=rpc + "\n"))
        mcp = json.loads(message["result"]["content"][0]["text"])["data"]
        for key in status:
            assert cli[key] == mcp[key] == status[key]
        if windows:
            run("--runtime-check", "ai", deny=True)
            run("--runtime-check", "training", deny=True)
            run("--check", override=r"C:\Invalid\python.exe", deny=True)
            assert (
                json.loads(run("--system", override=r"C:\Invalid\python.exe")) == status
            )
        ui = json.loads(run("--ui-check"))
        assert ui["sharedSetupV3"] == status["sharedSetupV3"]
        assert ui["jit"] and ui["gradio"] == "6.34.0"
        print("PASS", "Windows Wine" if windows else "Linux native")


if __name__ == "__main__":
    check(Path(sys.argv[1]).absolute())
