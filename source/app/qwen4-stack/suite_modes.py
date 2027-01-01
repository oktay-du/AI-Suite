"""Two policies for one persistent localhost router. Never stop a server or active client."""

import contextlib
import json
import math
import os

from suite_guard import runtime_settings
from suite_transport import local_open

if os.name == "nt":
    import msvcrt
else:
    import fcntl
if os.name == "nt":
    # Match the WebUI workaround for this interpreter's OpenSSL console hook.
    os.environ.pop("SSLKEYLOGFILE", None)
import socket
import subprocess
import sys
import threading
import time
from pathlib import Path
from urllib.request import Request

import psutil
import suite_profiles as profiles
import suite_resources as resources

HOME = Path(__file__).resolve().parent
STATE = HOME / "suite-runtime-mode.json"
LOCK = HOME / "suite-runtime-mode.lock"
INTEL_LOCK = HOME / "suite-intel-lane.lock"
SETTINGS = HOME / "suite-settings.json"
MAIN = "qwen4-35b-a3b-iq2s"
PIN = profiles.PIN
GIB = 1024**3
MUTEX = threading.Lock()
INTEL_MUTEX = threading.Lock()
_RESTORE_MUTEX = threading.Lock()
_RESTORE_PENDING = False


class Busy(InterruptedError):
    pass


def fetch(port, path, body=None, timeout=5):
    req = Request(
        f"http://127.0.0.1:{int(port)}{path}",
        data=None if body is None else json.dumps(body).encode(),
        headers={"Content-Type": "application/json", "Connection": "close"},
    )
    with local_open(req, timeout=timeout) as response:
        data = response.read()
    return json.loads(data) if data else {}


def online(port):
    with socket.socket() as s:
        s.settimeout(0.45)
        return s.connect_ex(("127.0.0.1", port)) == 0


def read(path, default):
    try:
        return json.loads(path.read_text("utf-8-sig"))
    except FileNotFoundError:
        return default


def automatic():
    return runtime_settings(read(SETTINGS, {})).get("mode_switch_policy") == "automatic"


def current():
    return read(STATE, {}).get("mode", "lu")


def save(mode, source, notice=""):
    raw = {
        "notice": notice,
        "mode": mode,
        "source": source,
        "changed": time.strftime("%Y-%m-%d %H:%M:%S"),
    }
    tmp = STATE.with_suffix(".tmp")
    tmp.write_text(json.dumps(raw, ensure_ascii=False), "utf8")
    tmp.replace(STATE)


def _file_lock(handle, *, release=False):
    handle.seek(0)
    if os.name == "nt":
        mode = msvcrt.LK_UNLCK if release else msvcrt.LK_NBLCK
        msvcrt.locking(handle.fileno(), mode, 1)
    else:
        mode = fcntl.LOCK_UN if release else fcntl.LOCK_EX | fcntl.LOCK_NB
        fcntl.flock(handle.fileno(), mode)


@contextlib.contextmanager
def serial(timeout=90):
    # Both the desktop launchers and the UI participate. A closed handle releases the lock on crash.
    end = time.monotonic() + timeout
    if not MUTEX.acquire(timeout=timeout):
        raise Busy("Previous Suite job still running. No model changed.")
    try:
        with LOCK.open("a+b") as f:
            while True:
                try:
                    _file_lock(f)
                    break
                except OSError:
                    if time.monotonic() >= end:
                        raise Busy("Another Suite task is active") from None
                    time.sleep(0.25)
            try:
                with resources.admission(time.monotonic() - (end - timeout)):
                    yield
            finally:
                _file_lock(f, release=True)
    finally:
        MUTEX.release()


@contextlib.contextmanager
def intel_lane(timeout=0):
    deadline = time.monotonic() + timeout
    if not INTEL_MUTEX.acquire(timeout=timeout):
        raise Busy("Intel lane occupied")
    try:
        with INTEL_LOCK.open("a+b") as handle:
            while True:
                try:
                    _file_lock(handle)
                    break
                except OSError:
                    if time.monotonic() >= deadline:
                        raise Busy("Intel lane occupied") from None
                    time.sleep(0.15)
            try:
                yield
            finally:
                _file_lock(handle, release=True)
    finally:
        INTEL_MUTEX.release()


@contextlib.contextmanager
def permit_intel(name, enabled=True):
    # The primary transaction may offer the other device only while inference
    # is in progress. Close admissions and join an admitted Intel request before
    # primary cleanup or any profile mutation begins.
    allowed = (
        enabled
        and current() == "omp"
        and device(registry()[name]) == resources.devices()["rtx"]
    )
    if not allowed:
        yield
        return
    resources.publish(allow_intel=True)
    try:
        yield
    finally:
        resources.publish(allow_intel=False)
        with intel_lane(timeout=660):
            pass


def registry():
    return {m["id"]: m for m in fetch(8080, "/models")["data"]}


def state(m):
    return m["status"]["value"]


def arg(m, k):
    a = m["status"]["args"]
    return a[a.index(k) + 1] if k in a else ""


def device(m):
    return arg(m, "--device")


def residents(items):
    return [name for name, m in items.items() if state(m) != "unloaded"]


def free_cuda():
    value = subprocess.check_output(
        ["nvidia-smi", "--query-gpu=memory.free", "--format=csv,noheader,nounits"],
        text=True,
        timeout=5,
        creationflags=0x08000000 if os.name == "nt" else 0,
    )
    return single_gpu_mib(value) / 1024


def single_gpu_mib(raw):
    lines = raw.splitlines()
    if len(lines) != 1 or not lines[0].strip().isdecimal():
        raise Busy("Unknown or ambiguous NVIDIA memory reading")
    return int(lines[0])


def inference_port(packet, job=None):
    # Direct child transport is limited to already admitted batch members.
    # The persistent router still owns their loading and removal.
    job = job or resources.local_job()
    if not job.get("lane", "").startswith("batch-"):
        return 8080
    name = packet.get("model")
    primary = resources.active()
    if job.get("model") != name or name not in primary.get("batch_models", []):
        raise Busy("CUDA member lost its reservation")
    port = int(job.get("worker_port", 0))
    if job.get("device") != resources.devices()["rtx"] or not 1 <= port <= 65535:
        raise Busy("CUDA member is not ready")
    return port


def inference_fetch(path, packet, timeout=60):
    return fetch(inference_port(packet), path, packet, timeout)


def guard():
    foreign = resources.foreign_bench()
    if foreign:
        raise Busy(f"NVIDIA benchmark active (PID {foreign})")
    lock = read(HOME / "gpu-lock.json", {})
    if lock.get("owner") == "llama-runtime-updater":
        try:
            running = psutil.Process(lock["pid"]).create_time() == lock["born"]
        except (psutil.NoSuchProcess, KeyError):
            running = False
        if not running:
            recovered = lock.get("previous", {"active": False, "locked": False})
            if read(HOME / "gpu-lock.json", {}) == lock:
                recovery = HOME / "gpu-lock-recovery.tmp"
                recovery.write_text(json.dumps(recovered), "utf8")
                os.replace(recovery, HOME / "gpu-lock.json")
                lock = recovered
    if lock.get("active") or lock.get("locked") or lock.get("error"):
        raise Busy("GPU lock active")
    if online(8188):
        q = fetch(8188, "/api/queue")
        if q.get("queue_running") or q.get("queue_pending"):
            raise Busy("ComfyUI still has a running or waiting job")


def safe_to_release(items, names, allow_other_clients=False):
    if not names:
        return
    for name in names:
        m = items[name]
        if state(m) not in ("loaded", "sleeping", "unloaded"):
            raise Busy(name + " is changing state. No interruption.")
    # Check customer connections on public ports. Worker keep-alives from the router are normal.
    # 8091 requests are themselves coordinated. A waiting client there is
    # not an active inference. Direct 8080 users still block release.
    if not allow_other_clients and any(
        c.status == "ESTABLISHED" and c.laddr.port == 8080
        for c in psutil.net_connections(kind="tcp4")
    ):
        raise Busy("Router has an active client. No interruption.")
    for name in names:
        m = items[name]
        if state(m) == "loaded":
            try:
                slots = fetch(int(arg(m, "--port")), "/slots", timeout=3)
            except Exception as exc:
                raise Busy(
                    "Cannot verify idle slots for " + name + ". Wait until sleeping."
                ) from exc
            if (
                not isinstance(slots, list)
                or not slots
                or any(s.get("is_processing", True) for s in slots)
            ):
                raise Busy(name + " has an active request")


def unload(names=None, owned=False):
    items = registry()
    pending = [n for n in residents(items) if names is None or n in names]
    if not pending:
        return
    if not owned:
        safe_to_release(items, pending)
    for name in pending:
        if not owned:
            safe_to_release(registry(), [name])
        if not fetch(8080, "/models/unload", {"model": name}, timeout=15).get(
            "success"
        ):
            raise Busy("Release rejected for " + name)
        end = time.monotonic() + 18
        while state(registry()[name]) != "unloaded":
            if time.monotonic() > end:
                raise Busy("Release pending for " + name)
            time.sleep(0.25)
    if names is None and residents(registry()):
        raise Busy("Another router request has started")


def comfy_free():
    if not online(8188):
        return
    guard()
    fetch(8188, "/free", {"unload_models": True, "free_memory": True})
    deadline = time.monotonic() + 20
    low = 0
    while time.monotonic() < deadline:
        time.sleep(0.35)
        guard()
        devs = fetch(8188, "/system_stats")["devices"]
        pools = [v["torch_vram_total"] for v in devs if v.get("type") == "cuda"]
        low = low + 1 if max(pools, default=0) < 512 * 1024**2 else 0
        if low >= 2:
            return
    raise Busy("ComfyUI has not released the CUDA pool. No next stage started.")


def preflight_model(name, items):
    import suite_prompt_router as router

    if name not in items:
        raise Busy("Not registered: " + name)
    row = items[name]
    hw = resources.devices(refresh=True)
    if device(row) not in (hw["rtx"], hw["intel"]):
        raise Busy("Unexpected device for " + name + ": " + device(row))
    for key in ("--mmproj-device", "--spec-draft-device", "--device-draft"):
        if arg(row, key) and arg(row, key) != device(row):
            raise Busy("Unexpected secondary device for " + name)
    if name not in profiles.STANDARD:
        raise Busy("Benchmark-only model")
    resources.publish(model=name, device=device(row), phase="inference", mode=current())
    for n in residents(items):
        if (
            n != name
            and n != PIN
            and (current() == "lu" or device(items[n]) == device(row))
        ):
            raise Busy("Device still occupied by " + n)
    if state(row) == "loaded":
        return
    size = router.size(row)
    ram = psutil.virtual_memory().available / GIB
    cuda = device(row).startswith("CUDA")
    vram = free_cuda() if cuda else 0
    if not all(math.isfinite(value) and value >= 0 for value in (ram, vram, size)):
        raise Busy("Incomplete resource readings")
    # Include split GGUF weights, projector, draft and adapter. Keep room for KV cache and Windows.
    # Qwen4 uses partial CUDA offload and lazy CPU MoE. Use the measured
    # resident footprint plus headroom, not the entire mapped GGUF size.
    large = name in (MAIN, "qwen4-vision")
    required = 18.5 if large else size + 5
    minimum = 7.50 if name == MAIN else 7.45 if name == "qwen4-vision" else 0
    if minimum and vram < minimum:
        raise Busy(
            f"Qwen4 deferred: {vram:.2f} GiB NVIDIA free, {minimum} GiB required."
        )
    if ram < required:
        raise Busy(
            f"{name} cold load deferred: {ram:.1f} GiB RAM free, {required:.1f} GiB including reserve."
        )
    if cuda and vram < max(5.5, min(7.0, size + 0.7)):
        raise Busy(f"{vram:.1f} GiB NVIDIA memory free. Waiting for exclusive GPU use.")


def policy(target, source, manual=False, task_profile=None, keep_pin=False):
    resources.publish(source=source, mode=target, phase="switch", profile=task_profile)
    if target not in ("omp", "lu"):
        raise ValueError("Expected omp or lu")
    if not manual and target != current() and not automatic():
        raise Busy(
            "Automatic switching is off. Select " + target.upper() + " on Start."
        )
    guard()
    if not online(8091):
        raise Busy("Orchestrator 8091 is offline")
    if target == "lu":
        unload([n for n in residents(registry()) if not keep_pin or n != PIN])
        comfy_free()
        if any(n != PIN or not keep_pin for n in residents(registry())):
            raise Busy("Another router model became active")
    elif current() != "omp":
        unload()
        comfy_free()
    if task_profile:
        profiles.ensure(target, sys.modules[__name__], task_profile)
    else:
        profiles.ensure(target, sys.modules[__name__])
    if target != current() or manual or source != "Jarvis":
        save(target, source)
    resources.publish(phase="reserved")


def prepare(name, solo=False):
    """Keep the other physical device warm in OMP if memory permits."""
    items = registry()
    if name not in items or name not in profiles.STANDARD:
        raise Busy("Unknown production profile")
    conflicts = [
        n
        for n in residents(items)
        if n != name
        and (
            solo
            or (
                n != PIN
                and (current() == "lu" or device(items[n]) == device(items[name]))
            )
        )
    ]
    if conflicts:
        unload(conflicts)
    items = registry()
    if (
        name in (MAIN, "qwen4-vision")
        and state(items[name]) != "loaded"
        and psutil.virtual_memory().available / GIB < 19
    ):
        helpers = [
            n
            for n in residents(items)
            if n != PIN and device(items[n]) == resources.devices()["intel"]
        ]
        if helpers:
            unload(helpers)
            items = registry()
        if (
            state(items[PIN]) != "unloaded"
            and psutil.virtual_memory().available / GIB < 18.5
        ):
            unload([PIN])
            items = registry()
    preflight_model(name, items)
    return items


def keep_bot():
    """Pin only the small Intel router. It may yield to memory pressure."""
    items = registry()
    if device(items[PIN]) != resources.devices()["intel"]:
        raise Busy("BotPsy must be assigned to Intel UHD")
    if state(items[PIN]) == "loaded":
        return True
    # Do not risk a second cold load if RAM is tight. No automatic retries.
    if psutil.virtual_memory().available / GIB < 8:
        return False
    if state(items[PIN]) not in ("unloaded", "sleeping"):
        raise Busy("BotPsy is changing state")
    if len(residents(items)) >= 4:
        return False
    resources.publish(phase="Intel warmup", model=PIN, device=device(items[PIN]))
    fetch(8080, "/models/load", {"model": PIN}, timeout=60)
    deadline = time.monotonic() + 55
    while state(registry()[PIN]) != "loaded":
        if time.monotonic() > deadline:
            raise Busy("BotPsy warmup unconfirmed")
        time.sleep(0.25)
    return True


def release_all():
    with serial():
        guard()
        unload()
        comfy_free()
        save(current(), "Release", "Models released until next request")
        return status()


def switch(target, source="Start", manual=True, warm=True):
    with serial():
        policy(target, source, manual, keep_pin=manual and warm)
        if warm and (manual or target == "omp"):
            keep_bot()
        if target == "omp" and warm:
            items = registry()
            try:
                items = prepare(MAIN)
                if state(items[MAIN]) != "loaded":
                    fetch(8080, "/models/load", {"model": MAIN}, timeout=120)
                    deadline = time.monotonic() + 120
                    while state(registry()[MAIN]) != "loaded":
                        if time.monotonic() > deadline:
                            raise Busy("Qwen4 warmup unconfirmed")
                        time.sleep(0.5)
            except Busy as exc:
                save("omp", source, str(exc))
                return status()
        return status()


def status():
    try:
        items = registry()
        active = [n + " (" + state(items[n]) + ")" for n in residents(items)]
        mode = current()
        delta = profiles.differences(items, profiles.template(mode))
        info = "{} · Router 8080 online · Jarvis 8091 {} · {}".format(
            mode.upper(),
            "online" if online(8091) else "offline",
            ", ".join(active) or "All router models unloaded",
        )
        hw = resources.devices()
        info += f" · Intel UHD {hw['intel']} · RTX {hw['rtx']}"
        job = resources.active()
        if job:
            info += (
                " · "
                + job["source"]
                + " / "
                + job["phase"]
                + " "
                + job.get("model", "")
            )
        secondary = resources.active("intel")
        if secondary:
            info += " · Intel parallel: " + secondary.get("model", "")
        if delta:
            if job.get("source") == "CUDA batch":
                return info + " · CUDA batch: " + ", ".join(job.get("batch_models", []))
            if (
                job.get("dynamic_device")
                and job.get("requested_model") in delta
                and len(delta) == 1
            ):
                return info + " · Dynamic device " + job["dynamic_device"]
            from suite_qwen_tasks import identify

            active_profile = identify(profiles.template(mode), items)
            if active_profile:
                return info + " · " + active_profile
            return info + " · Profile mismatch: " + ", ".join(delta)
        qwen_warm = mode == "omp" and any(
            state(items[n]) == "loaded" for n in idle_models(items)
        )
        info += " · 14 profiles · BotPsy Intel · " + (
            "RTX warm" if qwen_warm else "RTX on demand"
        )
        if mode == "omp" and MAIN in items and state(items[MAIN]) != "loaded":
            info += " · " + (read(STATE, {}).get("notice") or "Qwen4 is not resident")
        return info
    except Exception as exc:
        return current().upper() + " · Cannot read router state: " + str(exc)[:120]


@contextlib.contextmanager
def exclusive(source):
    with serial():
        policy("lu", source)
        yield


def resource_status():
    import suite_batch

    hw = resources.devices()
    items = registry()
    return dict(
        mode=current(),
        devices=hw,
        job=resources.active(),
        intel_job=resources.active("intel"),
        restore_pending=restore_pending(),
        batch_jobs=resources.batch_jobs(),
        queued_small_jobs=suite_batch.pending(),
        small_queue=suite_batch.queue_snapshot(),
        memory=resources.memory(),
        qwen4_idle_timeout_s=qwen4_idle_seconds(),
        nvidia_free_mib=round(free_cuda() * 1024),
        residents={
            n: dict(
                device=device(items[n]),
                state=state(items[n]),
                context=arg(items[n], "--ctx-size"),
                cache_mib=arg(items[n], "--moe-cache-mib"),
                draft=arg(items[n], "--spec-type"),
                idle_s=arg(items[n], "--sleep-idle-seconds"),
            )
            for n in residents(items)
        },
        router_profiles=len(items),
    )


def choose(body, force_lu=False):
    name = body.get("model", "auto")
    if name not in ("auto", "orchestrator", None):
        return name
    text = " ".join(str(m.get("content", "")) for m in body.get("messages", []))
    heavy = len(text) > 500 or any(
        k in text.lower()
        for k in (
            "code",
            "python",
            "bug",
            "security",
            "exploit",
            "analyse",
            "debug",
            "architektur",
            "plan",
            "refactor",
            "vertrag",
            "rechnung pruefen",
        )
    )
    return (
        MAIN
        if heavy and not force_lu and current() == "omp"
        else "qwen35-2b-vision-heretic"
    )


def dynamic_enabled():
    return (
        runtime_settings(read(SETTINGS, {})).get("dynamic_devices", True) is not False
    )


def warm_main():
    items = prepare(MAIN)
    if state(items[MAIN]) != "loaded":
        fetch(8080, "/models/load", {"model": MAIN}, timeout=120)
        deadline = time.monotonic() + 120
        while state(registry()[MAIN]) != "loaded":
            if time.monotonic() > deadline:
                raise Busy("Qwen4 warmup unconfirmed")
            time.sleep(0.5)


def main_requested():
    from suite_batch import demand_for_main

    return demand_for_main()


def schedule_omp_restore():
    if not main_requested():
        return

    global _RESTORE_PENDING
    with _RESTORE_MUTEX:
        if _RESTORE_PENDING:
            return
        _RESTORE_PENDING = True

    def restore():
        global _RESTORE_PENDING
        try:
            time.sleep(1.5)
            deadline = time.monotonic() + 120
            while time.monotonic() < deadline:
                from suite_batch import demand_for_main, pending

                if not demand_for_main():
                    return

                if pending():
                    time.sleep(0.4)
                    continue
                try:
                    with serial(timeout=0):
                        if (
                            not demand_for_main()
                            or current() != "omp"
                            or read(STATE, {}).get("source") == "Release"
                        ):
                            return
                        guard()
                        if state(registry()[MAIN]) == "loaded":
                            return
                        resources.publish(source="OMP restore", phase="resident warmup")
                        keep_bot()
                        warm_main()
                        return
                except Busy:
                    time.sleep(0.75)
        except (OSError, ValueError, RuntimeError, KeyError):
            # The next managed request may load Qwen4. Do not overwrite
            # a later manual mode change or release notice.
            pass
        finally:
            with _RESTORE_MUTEX:
                _RESTORE_PENDING = False

    threading.Thread(target=restore, daemon=True, name="OMP idle restore").start()


def restore_pending():
    with _RESTORE_MUTEX:
        return _RESTORE_PENDING


def qwen4_idle_seconds():
    value = runtime_settings(read(SETTINGS, {})).get("qwen4_idle_seconds", 60)
    if isinstance(value, int) and not isinstance(value, bool) and value > 0:
        return value
    return 60


def start_omp_idle_watch():
    """Release idle Qwen4 workers; the next managed request loads them normally."""
    threading.Thread(
        target=watch_omp_idle, daemon=True, name="Qwen4 idle release"
    ).start()


def idle_models(items):
    # An unavailable variant may be absent from the registry. Never assume
    # missing status is idle for a worker previously observed in this cycle.
    return [
        n
        for n in (MAIN, "qwen4-vision")
        if n in items and state(items[n]) in ("loaded", "sleeping")
    ]


def watch_omp_idle(gateway_pid=None):
    # A standalone monitor may bridge the current gateway until its next
    # regular restart. The new gateway then owns the monitor itself.
    from suite_batch import pending, primary_waiting

    gateway = psutil.Process(gateway_pid) if gateway_pid else None

    def work_waiting():
        if (
            pending()
            or primary_waiting()
            or resources.active("intel")
            or resources.batch_jobs()
            or restore_pending()
        ):
            return True
        if gateway:
            status = fetch(8091, "/resources", timeout=5)
            return bool(
                status["queued_small_jobs"]
                or status["restore_pending"]
                or status["intel_job"]
                or status["batch_jobs"]
            )
        return False

    def loop():
        idle_since = None
        previous_workers = ()
        while gateway is None or gateway.is_running():
            try:
                if current() != "omp" or resources.active() or work_waiting():
                    idle_since = None
                    continue
                items = registry()
                names = idle_models(items)
                if not names:
                    idle_since = None
                    previous_workers = ()
                    continue
                workers = tuple((n, arg(items[n], "--port")) for n in names)
                # Poll worker activity independently of short read-only status
                # connections from the dashboard. The final unload still
                # requires a client-free router.
                safe_to_release(items, names, allow_other_clients=True)
                now = time.monotonic()
                if idle_since is None or workers != previous_workers:
                    idle_since = now
                    previous_workers = workers
                if now - idle_since < qwen4_idle_seconds():
                    continue
                with serial(timeout=0):
                    # Check again under the shared device lock before removing weights.
                    if current() != "omp" or work_waiting():
                        idle_since = None
                        continue
                    guard()
                    items = registry()
                    if (
                        tuple((n, arg(items[n], "--port")) for n in idle_models(items))
                        != workers
                    ):
                        idle_since = None
                        continue
                    resources.publish(
                        source="OMP idle timeout",
                        phase="releasing Qwen4",
                        mode="omp",
                        idle_seconds=round(now - idle_since, 1),
                        models=names,
                    )
                    try:
                        unload(names)
                    except Busy:
                        # A status poll can briefly prevent the release. Retry
                        # on the next verified idle tick rather than starting
                        # another full waiting period.
                        continue
                    idle_since = None
                    previous_workers = ()
            except (OSError, ValueError, RuntimeError, KeyError, psutil.Error):
                idle_since = None
            finally:
                time.sleep(3)

    loop()


def route_device(name, items, force_device=None):
    hw = resources.devices()
    existing = device(items[name])
    if force_device == "intel":
        if existing != hw["intel"]:
            raise Busy("Intel placement not configured for this model")
        return existing, "Explicit Intel test"
    if existing == hw["rtx"]:
        return existing, "CUDA profile"
    if existing != hw["intel"] or not dynamic_enabled():
        return existing, "Configured profile"
    if name == PIN and force_device != "cuda":
        return existing, "BotPsy remains available for immediate routing"
    return hw["rtx"], "NVIDIA available for an idle scheduling window"


def primary_chat(body, send, source, force_lu, force_device, defer_restore=False):
    is_auto = body.get("model", "auto") in ("auto", "orchestrator", None)
    name = choose(body, force_lu)
    if name not in profiles.STANDARD:
        raise Busy("Unknown production profile")
    mode = "lu" if force_lu else current()
    before_policy = registry()
    was_warm = (
        mode == "omp"
        and MAIN in before_policy
        and state(before_policy[MAIN]) == "loaded"
    )
    policy(mode, source, keep_pin=not force_lu)
    items = registry()
    was_warm = was_warm or (mode == "omp" and state(items[MAIN]) == "loaded")
    original = device(items[name])
    selected, reason = route_device(name, items, force_device)
    moved = selected != original
    dynamic_window = moved
    deferred = False
    resources.publish(
        requested_model=name, dynamic_device=selected, routing_reason=reason
    )
    try:
        if moved:
            try:
                profiles.ensure(
                    mode, sys.modules[__name__], device_override=(name, selected)
                )
                if name != PIN and not force_lu:
                    keep_bot()
                prepare(name)
            except Busy:
                profiles.ensure(mode, sys.modules[__name__])
                moved = False
                resources.publish(
                    dynamic_device=original,
                    routing_reason="CUDA unavailable; configured device fallback",
                )
                if name != PIN and not force_lu:
                    keep_bot()
                prepare(name)
        else:
            if not force_lu and name != PIN:
                keep_bot()
            try:
                prepare(name)
            except Busy as exc:
                if not is_auto or name != MAIN:
                    raise
                save("omp", source, str(exc))
                name = "qwen35-2b-vision-heretic"
                prepare(name)
        with permit_intel(name, enabled=mode == "omp" and not force_lu):
            result = send(dict(body, model=name))
        if defer_restore and dynamic_window and was_warm and isinstance(result, dict):
            deferred = True
            result["_suite_restore_pending"] = True
        return result
    finally:
        if moved:
            unload()
            profiles.ensure(mode, sys.modules[__name__])
            if not force_lu:
                keep_bot()
            if was_warm and not deferred and main_requested():
                try:
                    warm_main()
                except Busy as exc:
                    save("omp", source, "Qwen4 restoration deferred: " + str(exc))
        elif mode == "lu" and (force_lu or name != PIN):
            unload([name])
        elif (
            dynamic_window
            and was_warm
            and not deferred
            and main_requested()
            and state(registry()[MAIN]) != "loaded"
        ):
            try:
                warm_main()
            except Busy as exc:
                save("omp", source, "Qwen4 restoration deferred: " + str(exc))


_NO_FALLBACK = object()


def try_intel(body, send, source, force_lu):
    if force_lu or current() != "omp" or not dynamic_enabled():
        return _NO_FALLBACK
    name = choose(body, force_lu)
    if name not in profiles.STANDARD:
        return _NO_FALLBACK
    if name not in (
        PIN,
        "qwen35-0.8b-vision-heretic",
        "qwen35-2b-vision-heretic",
        "lfm25-1.2b-heretic",
        "granite-1b",
        "qwen35-2b-abl",
        "qwen3-embedding",
        "qwen3-reranker",
    ):
        return _NO_FALLBACK
    # Only a running primary transaction which explicitly opened the Intel
    # window may admit this secondary request.
    if not resources.active().get("allow_intel"):
        return _NO_FALLBACK
    gate = contextlib.ExitStack()
    try:
        gate.enter_context(intel_lane())
    except Busy:
        return _NO_FALLBACK
    with gate:
        primary = resources.active()
        if not primary.get("allow_intel") or current() != "omp":
            return _NO_FALLBACK
        try:
            guard()
            items = registry()
            intel = resources.devices()["intel"]
            active_model = primary.get("model")
            if (
                active_model not in items
                or device(items[active_model]) != resources.devices()["rtx"]
                or state(items[active_model]) != "loaded"
            ):
                return _NO_FALLBACK
            if device(items[name]) != intel:
                return _NO_FALLBACK
            if any(
                n not in (name, PIN) and device(items[n]) == intel
                for n in residents(items)
            ):
                return _NO_FALLBACK
            if state(items[name]) not in ("loaded", "sleeping", "unloaded"):
                return _NO_FALLBACK
        except (Busy, OSError, KeyError):
            return _NO_FALLBACK
        with resources.admission(0, lane="intel"):
            try:
                preflight_model(name, items)
            except Busy:
                return _NO_FALLBACK
            resources.publish(
                source=source,
                dynamic_device=intel,
                routing_reason="NVIDIA is executing an uninterrupted request",
            )
            return send(dict(body, model=name))


def chat(
    body,
    send,
    source="Jarvis",
    force_lu=False,
    force_device=None,
    defer_restore=False,
    priority=None,
    alive=None,
):
    import suite_batch

    name = choose(body, force_lu)
    if suite_batch.eligible(name, force_lu, force_device):
        return suite_batch.submit(
            body,
            send,
            source,
            defer_restore,
            priority,
            **({"alive": alive} if alive else {}),
        )
    demand = (
        suite_batch.primary_demand(name)
        if name != PIN or force_lu
        else contextlib.nullcontext()
    )
    with demand:
        if alive and not alive():
            raise Busy("Cancelled before dispatch")
        if alive:
            original = send

            def checked(packet):
                if not alive():
                    raise Busy("Cancelled before inference")
                return original(packet)

            send = checked
        return chat_serial(body, send, source, force_lu, force_device, defer_restore)


def chat_serial(body, send, source, force_lu, force_device, defer_restore):
    deadline = time.monotonic() + 90
    while True:
        gate = contextlib.ExitStack()
        try:
            gate.enter_context(serial(timeout=0))
        except Busy:
            fallback = (
                try_intel(body, send, source, force_lu)
                if force_device != "cuda"
                else _NO_FALLBACK
            )
            if fallback is not _NO_FALLBACK:
                return fallback
            if time.monotonic() >= deadline:
                raise Busy("Both suitable device windows are busy") from None
            time.sleep(0.35)
            continue
        with gate:
            return primary_chat(
                body, send, source, force_lu, force_device, defer_restore
            )


def auto_program(name):
    target = "omp" if name == "OMP Studio" else "lu"
    return switch(target, name, manual=False, warm=target == "omp")


def start_watch():
    # Independently opened applications are detected after launch. Only release idle weights.
    def clients():
        apps = {
            p.info["name"].casefold()
            for p in psutil.process_iter(["name"])
            if p.info["name"]
        }
        return {
            "LU": "locally-uncensored.exe" in apps,
            "ComfyUI": online(8188),
            "Unsloth": online(8888),
            "OMP": bool(apps & {"omp studio.exe", "omp-studio.exe"}),
        }

    def loop():
        old = clients()
        pending = None
        while True:
            time.sleep(5)
            try:
                now = clients()
                for key in ("OMP", "LU", "ComfyUI", "Unsloth"):
                    if now[key] and not old[key]:
                        pending = key
                old = now
                if not automatic():
                    pending = None
                    continue
                if MUTEX.locked():
                    continue
                if pending and now[pending]:
                    target = "omp" if pending == "OMP" else "lu"
                    if target == "lu" or current() != target:
                        switch(target, pending, manual=False, warm=target == "omp")
                    pending = None
                if current() == "lu":
                    items = registry()
                    sleeping = [
                        n for n in residents(items) if state(items[n]) == "sleeping"
                    ]
                    if sleeping:
                        with serial(timeout=0):
                            guard()
                            again = registry()
                            if current() == "lu":
                                unload(
                                    [
                                        n
                                        for n in sleeping
                                        if n in again and state(again[n]) == "sleeping"
                                    ]
                                )
            except (OSError, ValueError, KeyError, psutil.Error):
                continue

    threading.Thread(target=loop, daemon=True, name="AI Suite mode monitor").start()


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument(
        "action",
        choices=[
            "omp",
            "lu",
            "status",
            "release",
            "prepare-omp",
            "prepare-lu",
            "watch-qwen4-idle",
        ],
    )
    parser.add_argument("--gateway-pid", type=int)
    opts = parser.parse_args()
    try:
        if opts.action == "watch-qwen4-idle":
            if not opts.gateway_pid:
                raise ValueError("Expected the current gateway PID")
            watch_omp_idle(opts.gateway_pid)
            sys.exit(0)
        if opts.action.startswith("prepare-"):
            with serial():
                if online(8080):
                    raise Busy("Router already online")
                profiles.write_live(profiles.template(opts.action.split("-")[1]))
                sys.exit(0)
        print(
            status()
            if opts.action == "status"
            else release_all()
            if opts.action == "release"
            else switch(opts.action, "Desktop")
        )
    except Exception as e:
        print("Mode unchanged or pending:", e)
        sys.exit(1)
