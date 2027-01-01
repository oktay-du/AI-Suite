#!/usr/bin/python3 -I
"""Use the installed payload. No elevated setup or system service at first launch."""

import os
import sys
from pathlib import Path

sys.dont_write_bytecode = True
os.umask(0o077)
args = sys.argv[1:] or ["commands"]
data = Path(__file__).resolve().parents[1] / "lib" / "ai-suite"

# Keep registry and executable modules package-owned. The suite writes its own
# settings, GPU lock and logs next to those files, so provide a private view.
import runpy
import shutil

home = Path.home() / ".local/share/ai-suite"
for sub in ("qwen4-stack", "models", "config", "model-router", "scripts"):
    for src in (data / sub).rglob("*"):
        if not src.is_file():
            continue
        dest = home / src.relative_to(data)
        dest.parent.mkdir(parents=True, exist_ok=True)
        if dest.is_symlink():
            if dest.readlink() != src:
                raise SystemExit("Unexpected link in " + str(dest))
        elif not dest.exists():
            try:
                if src.suffix == ".ini":
                    with src.open("rb") as f, dest.open("xb") as target:
                        shutil.copyfileobj(f, target)
                else:
                    dest.symlink_to(src)
            except FileExistsError:
                if not dest.is_symlink() or dest.readlink() != src:
                    raise
os.environ["SUITE_STACK_DIR"] = str(home / "qwen4-stack")
if args == ["commands"]:
    args = ["actions.list"]
elif args == ["mcp"]:
    args = ["--mcp"]
entry = data / "suite.py"
sys.argv = [str(entry), *args]
sys.path.insert(0, str(data))
runpy.run_path(str(entry), run_name="__main__")
