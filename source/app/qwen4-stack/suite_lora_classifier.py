"""Read only bounded safetensors headers. Never load weights or pickle files."""

import json
import os
from pathlib import Path

FAMILIES = {
    "sdxl": ("sdxl", "stable-diffusion-xl", "sd_xl", "lora_te2_"),
    "flux": ("flux", "double_blocks", "single_blocks"),
    "wan": ("wan2", "wan_", "wan-"),
    "sd1": ("sd_v1", "sd-v1", "stable-diffusion-v1"),
    "sd2": ("sd_v2", "sd-v2", "stable-diffusion-v2"),
    "krea": ("krea",),
    "moss": ("moss",),
}


def family(file):
    with file.open("rb") as stream:
        size = int.from_bytes(stream.read(8), "little")
        if not 2 <= size <= 4 * 1024 * 1024 or file.stat().st_size <= 8 + size:
            raise ValueError("Invalid header length")
        header = json.loads(stream.read(size).decode("utf8"))
    if not isinstance(header, dict) or not isinstance(
        meta := header.get("__metadata__", {}), dict
    ):
        raise ValueError("Invalid header")
    end = file.stat().st_size - size - 8
    for key, tensor in header.items():
        if key == "__metadata__":
            continue
        offsets = tensor.get("data_offsets") if isinstance(tensor, dict) else None
        if (
            not isinstance(offsets, list)
            or len(offsets) != 2
            or any(type(n) is not int for n in offsets)
            or not 0 <= offsets[0] <= offsets[1] <= end
        ):
            raise ValueError("Invalid tensor offsets")
    keys = [key.lower() for key in header if key != "__metadata__"]
    if not any("lora" in k or "lokr" in k or "hada_" in k for k in keys):
        return "not_lora"
    info = " ".join(
        str(meta.get(k, ""))
        for k in ("ss_base_model_version", "ss_sd_model_name", "modelspec.architecture")
    ).lower()
    for text in (info, " ".join(keys)):
        for name, markers in FAMILIES.items():
            if any(m in text for m in markers):
                return name
    return "unknown"


def classify():
    root = Path(
        os.environ.get("SUITE_LORA_DIR")
        or Path(__file__).resolve().parents[1] / "models/comfyui/loras"
    )
    if not root.is_absolute() or root.is_symlink() or not root.is_dir():
        raise PermissionError("Configure an absolute local SUITE_LORA_DIR")
    result = {"files": [], "skipped": 0}
    for file in sorted(root.iterdir()):
        if file.suffix.lower() != ".safetensors":
            continue
        try:
            if file.is_symlink() or not file.is_file():
                raise ValueError
            result["files"].append({"file": file.name, "family": family(file)})
        except (ValueError, OSError, RecursionError):
            result["skipped"] += 1
    return result


if __name__ == "__main__":
    print(json.dumps(classify()))
