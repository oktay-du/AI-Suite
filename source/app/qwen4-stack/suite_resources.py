"""Local hardware identity and admission bookkeeping for the Suite.

The shared byte lock in suite_modes owns all profile mutations. The status
file is informational only. A dispatch ticket delegates one approved request
to the loopback orchestrator without trying to acquire the same lock twice.
"""

import contextlib
import hashlib
import json
import os
import re
import secrets
import subprocess
import threading
import time
from pathlib import Path

import psutil

import suite_paths

HOME = Path(__file__).resolve().parent
EXE = (
    HOME.parent
    / "llama.cpp-cuda-vulkan"
    / ("llama-server.exe" if os.name == "nt" else "llama-server")
)
JOB = HOME / "suite-data" / "resource-job.json"
HISTORY = JOB.with_name("resource-history.jsonl")
INTEL_JOB = JOB.with_name("resource-intel-job.json")
INTEL_HISTORY = JOB.with_name("resource-intel-history.jsonl")
BATCH_HISTORY = JOB.with_name("resource-batch-history.jsonl")
_local = threading.local()
_mutex = threading.Lock()
_cached = None
_expires = 0


def identify(raw, pinned=None):
    rows = re.findall(r"^\s*((?:CUDA|Vulkan)\d+):\s*(.*?)\s*\(\d+ MiB", raw, re.M)
    if len(dict(rows)) != len(rows):
        raise RuntimeError("Duplicate backend identity")

    def pick(backend, pattern, role):
        hits = [
            d
            for d, name in rows
            if d.startswith(backend) and re.search(pattern, name, re.I)
        ]
        if pinned is not None:
            if not isinstance(pinned, dict) or not isinstance(pinned.get(role), str):
                raise RuntimeError("Missing local device assignment")
            hits = [d for d in hits if dict(rows)[d].strip() == pinned[role]]
        if len(hits) != 1:
            raise RuntimeError(
                "No unique "
                + backend
                + " device for "
                + pattern
                + ". Inspect --list-devices."
            )
        return hits[0]

    return dict(
        intel=pick("Vulkan", r"\bIntel\b", "intel"),
        rtx=pick("CUDA", r"\bNVIDIA\b", "rtx"),
        names=dict(rows),
    )


def devices(refresh=False):
    global _cached, _expires
    with _mutex:
        if refresh or _cached is None or time.monotonic() >= _expires:
            # Failed rediscovery must not leave a previously valid device available.
            _cached = None
            _expires = 0
            exe = suite_paths.llama_server()
            if not exe.is_absolute():
                raise ValueError("An absolute backend path is required")
            raw = subprocess.check_output(
                [str(exe), "--list-devices"],
                cwd=exe.parent if exe.is_relative_to(suite_paths.APP) else suite_paths.APP,
                creationflags=0x08000000 if os.name == "nt" else 0,
                stderr=subprocess.STDOUT,
                timeout=12,
            )
            path = HOME / "suite-devices.local.json"
            pins = json.loads(path.read_text("utf-8-sig")) if path.exists() else None
            _cached = identify(raw.decode("utf8", "replace"), pins)
            _expires = time.monotonic() + 120
        return _cached


def resolve(text):
    hw = devices()

    def replace(m):
        lane = "intel" if m[2] == "Vulkan" else "rtx"
        return m[1] + hw[lane]

    return re.sub(
        r"(?m)^([ \t]*(?:device|mmproj-device|spec-draft-device|device-draft)[ \t]*=[ \t]*)(Vulkan|CUDA)\d+(?=[ \t\r]*$)",
        replace,
        text,
    )


def memory():
    return dict(
        available_mib=round(psutil.virtual_memory().available / 2**20),
        swap_mib=round(psutil.swap_memory().used / 2**20),
    )


def publish(**updates):
    job = getattr(_local, "job", None)
    if job is None:
        return
    job.update(updates)
    path = getattr(_local, "path", JOB)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(job, ensure_ascii=False), "utf8")
    os.replace(tmp, path)


def lane_path(lane):
    if lane == "primary":
        return JOB
    if lane == "intel":
        return INTEL_JOB
    if re.fullmatch(r"batch-[a-f0-9]{16}", lane):
        return JOB.with_name("resource-" + lane + ".json")
    raise ValueError("Unknown resource lane")


def active(lane="primary"):
    path = lane_path(lane)
    try:
        job = json.loads(path.read_text("utf8"))
        if psutil.Process(job["pid"]).create_time() == job["born"]:
            return job
    except (ValueError, KeyError, OSError, psutil.Error):
        pass
    return {}


def batch_jobs():
    return [
        job
        for path in JOB.parent.glob("resource-batch-*.json")
        if re.fullmatch(r"resource-batch-[a-f0-9]{16}\.json", path.name)
        and (job := active(path.stem.removeprefix("resource-")))
    ]


def local_job():
    return dict(getattr(_local, "job", None) or {})


@contextlib.contextmanager
def admission(waited, lane="primary"):
    JOB.parent.mkdir(exist_ok=True)
    path = lane_path(lane)
    history = (
        INTEL_HISTORY
        if lane == "intel"
        else HISTORY
        if lane == "primary"
        else BATCH_HISTORY
    )
    start = time.monotonic()
    _local.path = path
    _local.job = dict(
        pid=os.getpid(),
        born=psutil.Process().create_time(),
        id=secrets.token_hex(8),
        start=time.time(),
        wait_s=round(waited, 3),
        source="Suite",
        phase="checking",
        lane=lane,
        **memory(),
    )
    try:
        publish()
        yield
    except BaseException as exc:
        _local.job["error"] = type(exc).__name__
        raise
    finally:
        record = _local.job
        _local.job = None
        _local.path = None
        record.update(
            duration_s=round(time.monotonic() - start, 3), end_memory=memory()
        )
        try:
            path.unlink(missing_ok=True)
            if history.exists() and history.stat().st_size > 1024 * 1024:
                os.replace(history, history.with_suffix(".prev"))
            with history.open("a", encoding="utf8") as f:
                f.write(json.dumps(record) + "\n")
        except OSError:
            pass


def digest(packet):
    return hashlib.sha256(
        json.dumps(packet, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


@contextlib.contextmanager
def delegate(packet):
    job = getattr(_local, "job", None)
    if not job or job.get("model") != packet.get("model"):
        raise RuntimeError("Unapproved Suite delegation")
    nonce = secrets.token_hex(24)
    body = dict(packet, _suite_dispatch=nonce)
    path = JOB.with_name("dispatch-" + job["id"])
    with path.open("x") as out:
        out.write(digest(body))
    try:
        yield body
    finally:
        path.unlink(missing_ok=True)


def consume(packet):
    for job in [active(), active("intel"), *batch_jobs()]:
        if not job or job.get("model") != packet.get("model"):
            continue
        path = JOB.with_name("dispatch-" + job["id"])
        try:
            if not secrets.compare_digest(path.read_text(), digest(packet)):
                continue
            path.unlink()
        except OSError:
            continue
        packet.pop("_suite_dispatch")
        return job
    return None


def foreign_bench():
    for proc in psutil.process_iter(["pid", "name", "cmdline"]):
        if proc.pid == os.getpid() or (proc.info["name"] or "").lower() not in (
            "python.exe",
            "pythonw.exe",
        ):
            continue
        for arg in proc.info["cmdline"] or []:
            if Path(arg).name.lower() in {
                "kurz_queue.py",
                "series.py",
                "ref_run.py",
                "balance.py",
                "special_ref.py",
                "paired.py",
                "finish_bench.py",
                "profile_bench.py",
            }:
                try:
                    if "gpu-comparison" in (arg + " " + proc.cwd()).lower():
                        return proc.pid
                except psutil.Error:
                    continue
    return None


def context_key(model, revision, packet, device, boundary):
    # The owning runtime supplies both its profile and private session identity.
    return digest(
        [
            model,
            revision,
            device,
            boundary,
            {
                k: packet.get(k)
                for k in (
                    "adapter",
                    "adapters",
                    "lora",
                    "chat_template",
                    "chat_template_kwargs",
                    "mmproj",
                    "vision",
                    "ctx_size",
                    "n_ctx",
                    "user",
                    "profile",
                    "session_id",
                    "cache_type_k",
                    "cache_type_v",
                )
            },
        ]
    )


def revision(path):
    info = path.stat()
    return (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns)
