"""Read-only preflight. Run ONLY via a separately trusted Python executable.

Inventory schema for a test consumer: {"interpreters":[{"executable": "..."}]}.
An inventory never authorizes code execution or supplies the package policy.
"""

import argparse
import importlib.metadata
import importlib.util
import json
import os
import re
import sys
from pathlib import Path


def canonical(name):
    return re.sub(r"[-_.]+", "-", name).lower()


def identity(path):
    if not path.is_absolute() or ".." in path.parts:
        raise ValueError("INVALID_PATH")
    # Do not resolve the venv symlink to its base interpreter.
    return os.path.normcase(os.path.abspath(path))


def verify(catalog, policy):
    if (
        not catalog.is_file()
        or catalog.is_symlink()
        or catalog.stat().st_size > 1048576
    ):
        raise ValueError("NO_CATALOG")
    data = json.loads(catalog.read_text(encoding="utf-8-sig"))
    rows = data["interpreters"]
    matches = [
        r
        for r in rows
        if identity(Path(r["executable"])) == identity(Path(sys.executable))
    ]
    if len(matches) != 1 or sys.prefix == sys.base_prefix:
        raise ValueError("NO_UNIQUE_ENV")
    required = {}
    for line in policy.read_text(encoding="utf8").splitlines():
        match = re.fullmatch(r"([A-Za-z0-9._-]+)==([A-Za-z0-9.!+_-]+)", line)
        if not match or canonical(match[1]) in required:
            raise ValueError("INVALID_POLICY")
        required[canonical(match[1])] = match[2]
    if not {"psutil", "cryptography", "numpy", "pillow", "gradio"} <= required.keys():
        raise ValueError("NOT_SUITE_POLICY")
    root = Path(sys.prefix).resolve()
    installed = {}
    for dist in importlib.metadata.distributions():
        key = canonical(dist.metadata["Name"])
        if key in installed or not Path(
            str(dist.locate_file(""))
        ).resolve().is_relative_to(root):
            raise ValueError("AMBIGUOUS_OR_EXTERNAL")
        installed[key] = dist.version
    if required != installed:
        raise ValueError("PACKAGE_MISMATCH")
    # Package imports can write to site-packages, even with -B (Gradio hash seed).
    # Resolve top-level origins without running foreign package initializers.
    for name in ["psutil", "cryptography", "numpy", "PIL", "gradio"]:
        spec = importlib.util.find_spec(name)
        if (
            not spec
            or not spec.origin
            or not Path(spec.origin).resolve().is_relative_to(root)
        ):
            raise ValueError("EXTERNAL_MODULE")
    if not sys._is_gil_enabled():
        raise ValueError("GIL_REQUIRED")
    return len(installed)


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from runtime_check import check

    check()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("policy", type=Path)
    parser.add_argument("--inventory", type=Path)
    args = parser.parse_args()
    try:
        catalog = (
            args.inventory
            or Path(os.environ["LOCALAPPDATA"])
            / "App-Verbund"
            / "SharedSetup"
            / "inventory.json"
        )
        print("Verified distributions", verify(catalog, args.policy))
    except (ValueError, OSError, TypeError, KeyError, ImportError) as exc:
        raise SystemExit("Shared environment rejected: " + type(exc).__name__) from None
