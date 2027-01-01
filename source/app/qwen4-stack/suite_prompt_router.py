"""Peak memory guard for local Image Studio prompt requests. Never starts a router."""

import re
import subprocess
from pathlib import Path

import psutil
import suite_modes as modes

ROOT = "http://127.0.0.1:8080"
GIB = 1024**3


class Busy(RuntimeError):
    pass


def registry(ui):
    return {
        item["id"]: item for item in ui._http_json(ROOT + "/models", timeout=4)["data"]
    }


def option(row, name):
    args = row["status"]["args"]
    return args[args.index(name) + 1] if name in args else ""


def gpu(row):
    return option(row, "--device")


def size(row):
    files = set()
    for key in ("--model", "--mmproj", "--spec-draft-model", "--model-draft", "--lora"):
        value = option(row, key)
        if not value:
            continue
        file = Path(value)
        files.add(file)
        if key == "--model" and re.search(r"-00001-of-\d{5}\.gguf$", file.name):
            files.update(
                file.parent.glob(file.name.replace("-00001-of-", "-?????-of-"))
            )
    if not files:
        raise Busy("No local weights listed")
    return sum(f.stat().st_size for f in files) / GIB


def free_cuda():
    out = subprocess.check_output(
        ["nvidia-smi", "--query-gpu=memory.free", "--format=csv,noheader,nounits"],
        timeout=4,
        creationflags=0x08000000,
        text=True,
    )
    return int(out.splitlines()[0]) / 1024


def check(items, name, available):
    if name not in items:
        raise Busy("Model no longer listed. Refresh models")
    other = [
        k
        for k, v in items.items()
        if k != name and v["status"]["value"] not in ("unloaded", "sleeping")
    ]
    if other:
        raise Busy("A model is still active: " + ", ".join(other))
    row = items[name]
    if row["status"]["value"] not in ("unloaded", "sleeping"):
        raise Busy("Selected model is already active")
    hw = modes.resources.devices()
    if gpu(row) not in (hw["rtx"], hw["intel"]):
        raise Busy("Unrecognized device for this profile")
    modes.preflight_model(name, items)
    return gpu(row)


def request(ui, url, payload, timeout):
    name = payload["model"]
    try:
        with modes.exclusive("Image Studio prompt"):
            device = check(registry(ui), name, psutil.virtual_memory().available / GIB)
            try:
                result = ui._http_json(url, payload, timeout=timeout)
                result["_device"] = device
            finally:
                modes.unload([name])
            return result
    except modes.Busy as exc:
        raise Busy(str(exc)) from exc
