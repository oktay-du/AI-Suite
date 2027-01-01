"""Offline model selection and operator approval for executable local weights."""

import hashlib
import json
import os
import re
import stat
from pathlib import Path


def _check(path):
    info = path.lstat()
    if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & 0x400:
        raise PermissionError("Linked model path")
    return info


def local_dir(path):
    path = Path(path)
    if not path.is_absolute() or path.drive.startswith("\\\\") or ".." in path.parts:
        raise PermissionError("Local absolute model directory required")
    for item in (*reversed(path.parents), path):
        if not stat.S_ISDIR(_check(item).st_mode):
            raise PermissionError("Invalid model directory")
    return path


def model_digest(folder):
    """Hash sorted relative names and content digests without importing model code."""
    folder = local_dir(folder)
    records = []
    pending = [folder]
    while pending:
        for path in pending.pop().iterdir():
            info = _check(path)
            if stat.S_ISDIR(info.st_mode):
                pending.append(path)
                continue
            if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
                raise PermissionError("Invalid model file")
            with path.open("rb") as stream:
                if not os.path.samestat(info, os.fstat(stream.fileno())):
                    raise PermissionError("Model changed during check")
                digest = hashlib.file_digest(stream, "sha256").hexdigest()
            records.append((path.relative_to(folder).as_posix(), digest))
    manifest = json.dumps(sorted(records), separators=(",", ":")).encode()
    return hashlib.sha256(manifest).hexdigest()


def approved_hhem(folder):
    pin = os.getenv("SUITE_HHEM_SHA256", "")
    if os.getenv("SUITE_TRUST_LOCAL_HHEM") != "1" or not re.fullmatch(
        "[0-9a-f]{64}", pin
    ):
        raise PermissionError("HHEM approval and a trusted SHA-256 are required")
    if model_digest(folder) != pin:
        raise PermissionError("HHEM package changed")
    config = json.loads((folder / "config.json").read_bytes())
    if "--" in json.dumps(config.get("auto_map", {})):
        raise PermissionError("External model code reference")
    return str(folder)


def vision_options(source):
    if isinstance(source, Path) or os.path.isabs(source):
        return {
            "pretrained_model_name_or_path": str(local_dir(Path(source).absolute()))
        }
    revision = os.getenv("SUITE_VISION_REVISION", "")
    if not re.fullmatch("[0-9a-f]{40}", revision):
        raise PermissionError("Choose a trusted cached vision commit")
    if (
        not re.fullmatch(r"[a-zA-Z0-9_-]+(?:/[a-zA-Z0-9_.-]+)?", source)
        or ".." in source
    ):
        raise PermissionError("Invalid cached model ID")
    return {"pretrained_model_name_or_path": source, "revision": revision}
