"""Integration probe. Run under the isolated main venv with -sP -B -S.
Pass an extracted Linux application and a trusted Linux UI site-packages.
The Linux fixture mirrors the Windows package layout with native wheels.
"""

import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch


def check():
    assert sys.flags.no_site and sys._jit.is_enabled()
    source, packages = (Path(value).resolve() for value in sys.argv[1:])
    with tempfile.TemporaryDirectory() as work:
        base = Path(work).resolve()
        os.environ.update(
            HOME=str(base),
            GRADIO_ANALYTICS_ENABLED="False",
            HF_HUB_OFFLINE="1",
            SUITE_PYTHON=sys.executable,
        )
        root = base / "test"
        shutil.copytree(source, root)
        layer = root / ".suite-runtime-31411/Lib/site-packages"
        shutil.copytree(
            packages,
            layer,
            ignore=shutil.ignore_patterns(
                "__pycache__", "playwright*", "greenlet*", "pyee*", "hash_seed.txt"
            ),
        )
        hashes = {
            p.relative_to(layer).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in layer.rglob("*")
            if p.is_file()
        }
        manifest = json.dumps(hashes).encode()
        (root / "scripts/ui-lock.json").write_bytes(manifest)
        selector = root / "scripts/runtime_select.py"
        selector.write_bytes(
            selector.read_bytes().replace(
                b"@UI_SHA256@", hashlib.sha256(manifest).hexdigest().encode()
            )
        )
        sys.path.insert(0, str(root / "scripts"))
        import runtime_select as runtime

        assert runtime.UI_SITE == layer
        probe = (
            "import importlib.util,os,sys,tomlkit;"
            "assert not importlib.util.find_spec('gradio');"
            "assert 'PYTHONPATH' not in os.environ;"
            "assert tomlkit.__version__=='0.15.3';print(sys.executable)"
        )

        def child():
            result = subprocess.check_output(
                [sys.executable, "-sP", "-B", "-c", probe], text=True
            )
            assert result.strip() == sys.executable

        child()
        runtime.desktop(["--ui-check"])
        import gradio

        class Built(Exception):
            pass

        def launch(demo, **options):
            assert options["server_name"] == "127.0.0.1" and not options["share"]
            assert len(demo.blocks) > 10
            print("Matrix UI components", len(demo.blocks))
            raise Built

        try:
            with patch.object(gradio.Blocks, "launch", launch):
                runtime.desktop(["--desktop"])
        except Built:
            pass
        else:
            raise AssertionError("Desktop did not reach launch")
        child()
        print("PASS identical Python, isolated helper before and after UI")


if __name__ == "__main__":
    check()
