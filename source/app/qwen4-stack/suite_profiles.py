"""Validated production profiles. Only the runtime copy is changed during a switch."""

import configparser
import os
import tempfile
from pathlib import Path

import suite_resources as resources
import suite_paths

BASE = Path(__file__).resolve().parents[1] / "models/llm/qwen4-35b-a3b"
LIVE = BASE / "models.ini"
TEMPLATES = {"omp": BASE / "models-omp.ini", "lu": BASE / "models-lu.ini"}
PIN = "botpsy-0.8b"
MAIN = "qwen4-35b-a3b-iq2s"
STANDARD = frozenset(
    """
qwen4-35b-a3b-iq2s qwen4-vision ornith-9b ui-tars-7b botpsy-0.8b qwen35-2b-vision-heretic
qwen35-0.8b-vision-heretic lfm25-1.2b-heretic granite-1b qwen35-2b-abl qwen35-4b-abl
qwen3-embedding qwen3-reranker qwen3-asr
""".split()
)
ALIASES = {
    "spec-draft-model": "model-draft",
    "spec-draft-device": "device-draft",
    "spec-draft-type-k": "cache-type-k-draft",
    "spec-draft-type-v": "cache-type-v-draft",
    "embedding": "embeddings",
    "rerank": "reranking",
    "temp": "temperature",
}


def parse(text):
    cfg = configparser.ConfigParser(interpolation=None, delimiters=("=",))
    cfg.read_string("[header]\n" + text.lstrip("\ufeff"))
    return {name: dict(cfg[name]) for name in cfg.sections() if name != "header"}


def canonical(data):
    return {ALIASES.get(k, k): v for k, v in data.items() if k != "log-colors"}


def template(mode):
    source = suite_paths.plain(TEMPLATES[mode]).read_text("utf-8-sig")
    text = resources.resolve(suite_paths.render_models(source))
    rows = parse(text)
    if set(rows) != STANDARD:
        raise ValueError("Expected the 14 production profiles in " + mode)
    warm = {PIN, MAIN} if mode == "omp" else {PIN}
    for name, row in rows.items():
        if (
            row.get("sleep-idle-seconds") != "30"
            or row.get("load-on-startup") != "false"
        ):
            raise ValueError("Unsafe startup or idle policy for " + name)
    # Keep disk templates usable by the earlier launcher. Only the manager
    # disables sleep for its designated helpers in the rendered runtime copy.
    lines = []
    name = ""
    for line in text.splitlines(keepends=True):
        if line.startswith("["):
            name = line.strip()[1:-1]
        if name in warm and line.split("=", 1)[0].strip() == "sleep-idle-seconds":
            line = "sleep-idle-seconds = -1\n"
        lines.append(line)
    return "".join(lines)


def differences(items, text):
    expected = parse(text)
    changed = set(items) ^ set(expected)
    for name in set(items) & set(expected):
        live = parse(items[name]["status"]["preset"]).get(name, {})
        if canonical(live) != canonical(expected[name]):
            changed.add(name)
    return sorted(changed)


def write_live(text):
    suite_paths.plain(BASE)
    suite_paths.plain(LIVE)
    with tempfile.NamedTemporaryFile(
        mode="w", dir=BASE, encoding="utf-8", newline="\n", delete=False
    ) as out:
        out.write(text)
    os.replace(out.name, LIVE)


def render_device(text, name, target):
    rows = parse(text)
    if name not in STANDARD:
        raise ValueError("Unknown model")
    fields = {"device", "mmproj-device", "spec-draft-device", "device-draft"}
    inside = False
    lines = []
    for line in text.splitlines(keepends=True):
        if line.startswith("["):
            inside = line.strip() == "[" + name + "]"
        if inside and "=" in line and line.split("=", 1)[0].strip() in fields:
            key = line.split("=", 1)[0].strip()
            line = key + " = " + target + "\n"
        lines.append(line)
    result = "".join(lines)
    for field in fields & rows[name].keys():
        rows[name][field] = target
    if parse(result) != rows:
        raise ValueError("Device override changed unexpected fields")
    return result


def ensure(
    mode, controller, task_profile=None, device_override=None, device_overrides=None
):
    # Caller holds the cross-process Suite lock. Never reload over a busy worker.
    text = template(mode)
    if task_profile:
        from suite_qwen_tasks import render

        text = render(text, task_profile)
    if device_override:
        text = render_device(text, *device_override)
    for name, target in (device_overrides or {}).items():
        text = render_device(text, name, target)
    previous = LIVE.read_text("utf-8-sig")
    items = controller.registry()
    if previous == text and not differences(items, text):
        return
    if controller.residents(items):
        controller.unload()
    controller.guard()
    if controller.residents(controller.registry()):
        raise controller.Busy("A client loaded a model during mode change")

    def reload(src):
        write_live(src)
        controller.fetch(8080, "/models?reload=1", timeout=20)
        changed = differences(controller.registry(), src)
        if changed:
            raise controller.Busy("Router profile mismatch: " + ", ".join(changed))

    try:
        reload(text)
    except Exception:
        # Never restore benchmark profiles or an unsafe startup configuration.
        fallback = "omp" if mode == "lu" else "lu"
        if not controller.residents(controller.registry()):
            reload(template(fallback))
        raise
