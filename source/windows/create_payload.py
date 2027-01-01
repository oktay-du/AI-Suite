"""Collect a trusted desktop archive and the hash-locked Windows wheels for one release."""

import json
import sys
import zipfile
from pathlib import Path

from update import av_update as av


def create(desktop, deps, embedded, out, *, shared=False):
    records = {}

    def add(z, name, raw):
        if shared and name.startswith(".venv/"):
            name = ".suite-runtime-31411/" + name[6:]
        av.relative(name)
        assert name.casefold() not in records, name
        records[name.casefold()] = av.sha(raw)
        info = zipfile.ZipInfo(name, (2026, 1, 1, 0, 0, 0))
        info.compress_type = zipfile.ZIP_DEFLATED
        z.writestr(info, raw, compresslevel=5)

    with zipfile.ZipFile(desktop) as src, zipfile.ZipFile(out, "w") as z:
        manifest = json.loads(src.read("AI-Suite/distribution.json"))
        assert manifest["platform"] == "windows"
        extras = {
            "qwen4-stack/suite_v3.py",
            "Start-AI-Suite.ps1",
            "Stop-AI-Suite.ps1",
            "qwen4-stack/Qwen4Stack.ps1",
            "qwen4-stack/suite-settings.example.json",
            "qwen4-stack/suite-cases.json",
            "SECURITY.md",
            "requirements.lock",
            "prepare_cpu.py",
            # Legacy launchers belong only to a fresh installation.
            "qwen4-stack/classify-loras.py",
            "qwen4-stack/daily-report.py",
        }
        files = set(av.PAYLOAD) | extras
        if shared:
            files.discard("scripts/runtime_select.py")
            files.add("scripts/role_guard.py")
        files.update(
            k
            for k in manifest["sha256"]
            if k.startswith(("model-router/", "config/", "models/"))
        )
        for name in sorted(files):
            data = src.read("AI-Suite/" + name)
            assert av.sha(data) == manifest["sha256"][name]
            if name == "Start-AI-Suite.ps1":
                data = data.replace(
                    b"(Get-Command python.exe -CommandType Application -ErrorAction Stop).Source",
                    b"Join-Path $root '.venv/Scripts/python.exe'",
                )
            add(z, name, data)
        add(
            z, av.SETTINGS, src.read("AI-Suite/qwen4-stack/suite-settings.example.json")
        )
        assert (
            av.sha(embedded.read_bytes())
            == "52b9775fe08eb7344068fb2ea161482cd78fdccbbe921603271cd60aaaec5964"
        )
        with zipfile.ZipFile(embedded) as runtime:
            for name in runtime.namelist():
                if name == "python314._pth":
                    continue
                add(z, ".venv/Scripts/" + name, runtime.read(name))
            add(
                z,
                ".venv/Scripts/python314._pth",
                b"python314.zip\r\n.\r\n..\\Lib\\site-packages\r\n..\\..\r\n..\\..\\qwen4-stack\r\nimport site\r\n",
            )
        for f in sorted(deps.rglob("*")):
            if not f.is_file():
                continue
            rel = f.relative_to(deps)
            # Test-only tools and host-generated POSIX console wrappers are never shipped.
            if (
                rel.parts[0] in (".lock", "bin", "playwright", "greenlet", "pyee")
                or rel.parts[0].startswith(("playwright-", "greenlet-", "pyee-"))
                or "__pycache__" in rel.parts
            ):
                continue
            assert f.resolve() == f
            add(z, ".venv/Lib/site-packages/" + rel.as_posix(), f.read_bytes())
        if shared:
            prefix = ".suite-runtime-31411/Lib/site-packages/"
            hashes = {
                name[len(prefix) :]: records[name.casefold()]
                for name in z.namelist()
                if name.startswith(prefix)
            }
            raw = json.dumps(hashes, sort_keys=True, separators=(",", ":")).encode()
            name = "scripts/runtime_select.py"
            selector = src.read("AI-Suite/" + name)
            assert av.sha(selector) == manifest["sha256"][name]
            assert selector.count(b"@UI_SHA256@") == 1
            add(z, "scripts/ui-lock.json", raw)
            add(z, name, selector.replace(b"@UI_SHA256@", av.sha(raw).encode()))
        for dep in ["numpy", "gradio", "psutil", "pil", "pandas", "cryptography"]:
            prefix = ".suite-runtime-31411" if shared else ".venv"
            assert prefix + "/lib/site-packages/" + dep + "/__init__.py" in records
    print(len(records), out.stat().st_size, av.sha(out.read_bytes()))


if __name__ == "__main__":
    create(*(Path(i).absolute() for i in sys.argv[1:]))
