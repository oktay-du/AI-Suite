"""Private Wine fixture. Only the registry read and GPU metadata are simulated."""

import hashlib
import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


WRAPPER = r"""
import sys, runpy, json, winreg
from pathlib import Path
from unittest.mock import patch
from contextlib import nullcontext
root=Path(__file__).parent
doc=json.loads((root/"fixture.json").read_text())
role,mode=sys.argv[1:]
if mode=="changed":
    doc["training"]["cfg_sha256"]="0"*64
if mode=="invalid":
    doc["extra"]=True
def key(h,k,res,mask):
    assert h==winreg.HKEY_LOCAL_MACHINE and k==r"SOFTWARE\App-Verbund\SharedSetup\v3"
    assert mask==winreg.KEY_QUERY_VALUE|winreg.KEY_WOW64_64KEY
    return nullcontext("synthetic")
def query(handle,value):
    assert handle=="synthetic" and value=="PythonApproval"
    return json.dumps(doc),winreg.REG_SZ
with patch.object(winreg,"OpenKey",key),patch.object(winreg,"QueryValueEx",query):
    guard=runpy.run_path(str(root/"scripts/role_guard.py"))
    if mode in ("parent","invalid"):
        try:
            print(guard["authorize"](role)[1])
        except PermissionError:
            raise SystemExit("ROLE_DENIED")
    else:
        binding=(root/(role+".binding")).read_text()
        args=["--runtime-check"] if mode!="profile" else [str(root/"suite.py"),"--compute-profile",role]
        runpy.run_path(str(root/"scripts/runtime_select.py"))["role_process"](role,binding,args)
"""


def main():
    e = os.environ
    drive = Path(e["WINEPREFIX"]) / "drive_c"
    base = drive / "Fixture152/base"

    def w(p):
        return "C:\\" + str(p.relative_to(drive)).replace("/", "\\")

    env = {k: v for k, v in e.items() if not k.startswith(("SUITE_", "PYTHON"))}
    env.update(PYTHON_JIT="1", WINEPATH=w(base))
    with tempfile.TemporaryDirectory(dir=drive, prefix="Suite Ä v3 ") as directory:
        root = Path(directory)
        src = Path(__file__).resolve().parents[1] / "app"
        for folder in ("scripts", "qwen4-stack"):
            shutil.copytree(src / folder, root / folder)
        shutil.copy(src / "suite.py", root)
        (root / "probe.py").write_text(WRAPPER)
        doc = dict(
            schema=3,
            python="3.14.11",
            gil=True,
            jit=True,
            base=dict(
                exe=w(base / "python.exe"),
                sha256=sha(base / "python.exe"),
                dll_sha256=sha(base / "python314.dll"),
            ),
        )
        for role, pins in (
            ("ai", dict(torch="2.17.0.dev20261228+cu135", cuda="13.5")),
            (
                "training",
                dict(
                    torch="2.14.1+cu132",
                    cuda="13.2",
                    unsloth="2026.12.17",
                    unsloth_zoo="2026.12.14",
                ),
            ),
        ):
            folder = root / role
            shutil.copytree(drive / "Fixture152/main", folder)
            for dll in (folder / "Scripts").glob("python*.dll"):
                dll.rename(folder / dll.name)
            site = folder / "Lib/site-packages"
            (site / "sitecustomize.py").write_text("raise SystemExit(90)")
            for name, ver in pins.items():
                if name == "cuda":
                    continue
                (site / name).mkdir()
                (site / name / "__init__.py").write_text(
                    "raise RuntimeError('No GPU imports')"
                )
                info = site / (name + "-" + ver + ".dist-info")
                info.mkdir()
                (info / "METADATA").write_text(f"Name: {name}\nVersion: {ver}\n")
            exe = folder / "Scripts/python.exe"
            doc[role] = dict(
                exe=w(exe),
                sha256=sha(exe),
                cfg_sha256=sha(folder / "pyvenv.cfg"),
                **pins,
            )
        (root / "fixture.json").write_text(json.dumps(doc))

        def run(role, mode, actual, deny=False):
            r = subprocess.run(
                [
                    e["loader"],
                    doc[actual]["exe"],
                    "-sP",
                    "-S",
                    "-B",
                    "-X",
                    "utf8",
                    w(root / "probe.py"),
                    role,
                    mode,
                ],
                capture_output=True,
                env=env,
                timeout=60,
            )
            print(role, mode, actual, r.returncode, flush=True)
            if deny:
                assert r.returncode and b"ROLE_DENIED" in r.stderr, r.stderr[-500:]
            else:
                assert not r.returncode, r.stderr[-600:]
                return r.stdout.decode().strip()

        for role, other in (("ai", "training"), ("training", "ai")):
            binding = run(role, "parent", "base")
            assert binding.startswith("v3-") and len(binding) == 67
            (root / (role + ".binding")).write_text(binding)
            data = json.loads(run(role, "child", role))
            assert data["sharedSetupV3"]["verified"] and data["gil"] and data["jit"]
            profile = json.loads(run(role, "profile", role))
            assert (
                profile["matches"]
                and not profile["deviceTested"]
                and profile["sharedSetupV3"]["verified"]
            )
            run(role, "swap", other, True)
            run(role, "changed", role, True)
            run(role, "invalid", "base", True)
        print("PASS 12 Wine role cases")


if __name__ == "__main__":
    main()
