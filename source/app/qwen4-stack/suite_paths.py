"""Separate mutable app profiles from existing, read-only model libraries."""

import os
from pathlib import Path
import re
import stat
import sys

APP = Path(__file__).absolute().parents[1]
LEGACY = Path(r"C:\AI") if os.name == "nt" else None
BACKEND = Path("llama.cpp-cuda-vulkan") / (
    "llama-server.exe" if os.name == "nt" else "llama-server"
)
MODEL_KEY = re.compile(
    r"(?im)^([ \t]*(?:model|mmproj|lora|spec-draft-model|model-draft)[ \t]*=[ \t]*)([^\r\n]+)"
)


def plain(path):
    """Refuse symlinks, NTFS junctions, aliases and other reparse points."""
    if not path.is_absolute() or ".." in path.parts:
        raise ValueError("Expected a direct absolute path.")
    for entry in (*reversed(path.parents), path):
        try:
            info = entry.lstat()
        except FileNotFoundError:
            break
        if (
            stat.S_ISLNK(info.st_mode)
            or getattr(info, "st_file_attributes", 0)
            & stat.FILE_ATTRIBUTE_REPARSE_POINT
        ):
            raise ValueError("Links and redirected paths are not supported.")
    return path


def llama_server():
    """Use the app's own tool first. Never auto-run an executable in an old tree."""
    return tool(BACKEND, "SUITE_LLAMA_SERVER")


def tool(relative, variable):
    local = plain(APP / relative)
    if LEGACY is None:
        return plain(Path(os.getenv(variable) or local))
    if local.is_file():
        return local
    approved = os.getenv(variable)
    previous = LEGACY / relative
    if approved and Path(approved) == previous and plain(previous).is_file():
        return previous
    raise FileNotFoundError(
        f"Install {relative} beside AI Suite or explicitly approve the existing "
        f"trusted tool with {variable}={previous}"
    )


def model_path(value):
    """Select local data first, then the legacy library. Never import its settings."""
    if LEGACY is None or not isinstance(value, str):
        return value
    path = Path(value)
    legacy = LEGACY / "models"
    local = APP / "models"
    if path.is_relative_to(legacy):
        relative = path.relative_to(legacy)
    elif path.is_relative_to(local):
        relative = path.relative_to(local)
    else:
        return value
    if ".." in relative.parts or any(":" in part for part in relative.parts):
        raise ValueError("Invalid model path.")
    preferred = plain(local / relative)
    if preferred.is_file():
        return str(preferred)
    fallback = plain(legacy / relative)
    return str(fallback) if fallback.is_file() else value


def render_models(text):
    return MODEL_KEY.sub(lambda match: match[1] + model_path(match[2].strip()), text)


def legacy_image(folder, name):
    if LEGACY is None or LEGACY == APP:
        return None
    root = LEGACY / "models" / "comfyui"
    file = root / folder / name
    if not file.is_relative_to(root) or ".." in file.parts:
        return None
    return file if plain(file).is_file() else None


if __name__ == "__main__":
    # PowerShell only needs a choice. No user path crosses a console encoding boundary.
    if sys.argv[1:] != ["--backend"]:
        raise SystemExit("Expected --backend")
    try:
        print("local" if llama_server() == APP / BACKEND else "approved")
    except (ValueError, OSError) as exc:
        raise SystemExit(str(exc)) from exc
