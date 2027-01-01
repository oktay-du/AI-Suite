"""Memory-limited OMP windows for concurrently executing small CUDA models."""

import contextlib
import json
import math
import os
import secrets
import threading
import time
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field

import psutil
import suite_modes as mo
import suite_profiles as profiles

# Incremental peak usage in MiB, measured with the production 8k profiles.
# The uncalibrated entries retain their conservative total-device estimates.
MEASURED = {
    "qwen3-embedding": 2127,
    "qwen3-reranker": 1643,
    "qwen3-asr": 3520,
    "botpsy-0.8b": 1230,
    "qwen35-0.8b-vision-heretic": 1133,
    "lfm25-1.2b-heretic": 923,
    "granite-1b": 1115,
    "qwen35-2b-abl": 1445,
    "qwen35-4b-abl": 3202,
    "qwen35-2b-vision-heretic": 2057,
}
MEASURED_RAM = {
    "qwen3-embedding": 1384,
    "qwen3-reranker": 1093,
    "qwen35-0.8b-vision-heretic": 1250,
    "lfm25-1.2b-heretic": 1197,
    "granite-1b": 1502,
    "qwen35-2b-abl": 1832,
    "qwen35-2b-vision-heretic": 1978,
}
GPU_RESERVE = 1000
RAM_RESERVE = 6144
DESKTOP_ALLOWANCE = 350
WAIT_LIMIT = 270
_condition = threading.Condition()
_queue = []
_worker = None
_pool = ThreadPoolExecutor(max_workers=len(MEASURED), thread_name_prefix="suite-helper")
MAX_WINDOW = 16


def aged():
    with _condition:
        return any(time.monotonic() - req.arrived >= 30 for req in _queue)


def demand_for_main():
    for path in mo.resources.JOB.parent.glob("resource-primary-wait-*.json"):
        try:
            row = json.loads(path.read_text("utf8"))
            if (
                row.get("model") == mo.MAIN
                and psutil.Process(row["pid"]).create_time() == row["born"]
            ):
                return True
        except (ValueError, OSError, KeyError, TypeError, AttributeError, psutil.Error):
            continue
    return False


@contextlib.contextmanager
def primary_demand(model=None):
    folder = mo.resources.JOB.parent
    folder.mkdir(exist_ok=True)
    path = folder / ("resource-primary-wait-" + secrets.token_hex(8) + ".json")
    with path.open("x", encoding="utf8") as out:
        json.dump(
            {
                "model": model,
                "pid": mo.psutil.Process().pid,
                "born": mo.psutil.Process().create_time(),
            },
            out,
        )
    try:
        yield
    finally:
        path.unlink(missing_ok=True)


def primary_waiting():
    for path in mo.resources.JOB.parent.glob("resource-primary-wait-*.json"):
        try:
            row = json.loads(path.read_text("utf8"))
            if psutil.Process(row["pid"]).create_time() == row["born"]:
                return True
        except (OSError, ValueError, psutil.Error, KeyError):
            continue
    return False


@dataclass(eq=False)
class Request:
    body: dict
    send: object
    source: str
    model: str
    defer_restore: bool
    priority: int
    arrived: float = field(default_factory=time.monotonic)
    done: threading.Event = field(default_factory=threading.Event)
    result: object = None
    error: BaseException | None = None
    alive: Callable[[], bool] | None = None


def eligible(name, force_lu=False, force_device=None):
    return (
        not force_lu
        and force_device != "intel"
        and mo.current() == "omp"
        and mo.dynamic_enabled()
        and name in MEASURED
        and (name != mo.PIN or force_device == "cuda")
        and router_slots() > 1
    )


def pending():
    with _condition:
        return len(_queue)


def queue_snapshot():
    now = time.monotonic()
    with _condition:
        rows = [
            dict(
                model=req.model,
                source=req.source,
                priority=req.priority,
                effective_priority=req.priority + int((now - req.arrived) / 5),
                waiting_s=round(now - req.arrived, 2),
            )
            for req in _queue
        ]
    return sorted(rows, key=lambda row: (-row["effective_priority"], -row["waiting_s"]))


def router_slots():
    # Read only the production router, even during an isolated test server run.
    for process in psutil.process_iter(["name", "cmdline"]):
        try:
            args = process.info["cmdline"] or []
            if (
                (process.info["name"] or "").lower()
                in ("llama-server.exe", "llama-server")
                and "--models-preset" in args
                and "--port" in args
                and args[args.index("--port") + 1] == "8080"
            ):
                if "--models-max" in args:
                    return max(0, int(args[args.index("--models-max") + 1]))
        except (psutil.Error, ValueError, IndexError):
            continue
    return 1  # Unknown capacity never permits concurrent loading.


def total_vram():
    raw = mo.subprocess.check_output(
        ["nvidia-smi", "--query-gpu=memory.total", "--format=csv,noheader,nounits"],
        text=True,
        timeout=5,
        creationflags=0x08000000 if os.name == "nt" else 0,
    )
    return mo.single_gpu_mib(raw)


def gpu_cost(name):
    return MEASURED[name] + (100 if name in MEASURED_RAM else 300)


def ram_cost(name):
    return MEASURED_RAM.get(name, 4000) + 256


def free_ram():
    return round(psutil.virtual_memory().available / 1024**2)


def choose_group(requests, budget, slots, ram_budget=None):
    if ram_budget is None:
        ram_budget = free_ram() - RAM_RESERVE
    if (
        type(slots) is not int
        or slots < 1
        or any(
            type(n) not in (int, float) or not math.isfinite(n) or n <= 0
            for n in (budget, ram_budget)
        )
    ):
        return []
    now = time.monotonic()
    ordered = sorted(
        requests,
        key=lambda r: (
            0 if now - r.arrived >= 30 else 1,
            0 if now - r.arrived >= 30 else -r.priority,
            r.arrived,
        ),
    )
    chosen = []
    names = set()
    used = 0
    ram_used = 0
    for req in ordered:
        if req.alive and not req.alive():
            continue
        if req.model in names or req.model not in MEASURED:
            continue
        cost = gpu_cost(req.model)
        ram = ram_cost(req.model)
        if used + cost > budget or ram_used + ram > ram_budget or len(chosen) >= slots:
            continue
        chosen.append(req)
        names.add(req.model)
        used += cost
        ram_used += ram
    return chosen


def notify(req, result=None, error=None):
    req.result = result
    req.error = error
    req.done.set()


def ensure_worker_locked():
    global _worker
    if _worker is None or not _worker.is_alive():
        _worker = threading.Thread(
            target=run_queue, daemon=True, name="CUDA small-model queue"
        )
        _worker.start()


def submit(body, send, source, defer_restore=False, priority=None, alive=None):
    global _worker
    name = mo.choose(body)
    req = Request(
        dict(body, model=name),
        send,
        source,
        name,
        defer_restore,
        int(priority if priority is not None else (40 if source == "Archive" else 80)),
    )
    req.alive = alive
    with _condition:
        if len(_queue) >= 256:
            raise mo.Busy("Helper queue full")
        _queue.append(req)
        ensure_worker_locked()
        _condition.notify_all()
    while not req.done.wait(0.25):
        # A waiting request may take the backup route during a heavy NVIDIA
        # inference. Claim the queue entry before starting the Intel request.
        use_intel = False
        with _condition:
            if req in _queue and alive and not alive():
                _queue.remove(req)
                raise mo.Busy("Cancelled before admission")
            if req in _queue and time.monotonic() - req.arrived > WAIT_LIMIT:
                _queue.remove(req)
                raise mo.Busy("CUDA queue wait budget exceeded")
            if req in _queue and mo.resources.active().get("allow_intel"):
                _queue.remove(req)
                use_intel = True
        if use_intel:
            try:
                result = mo.try_intel(req.body, req.send, req.source, False)
            except BaseException as exc:
                notify(req, error=exc)
                break
            if result is mo._NO_FALLBACK:
                with _condition:
                    _queue.append(req)
                    ensure_worker_locked()
                    _condition.notify_all()
            else:
                notify(req, result=result)
    if req.error:
        raise req.error
    return req.result


def sufficient(value, minimum):
    return type(value) in (int, float) and math.isfinite(value) and value >= minimum


def load_member(name):
    if name not in MEASURED or name not in profiles.STANDARD:
        raise mo.Busy("Not a measured production helper")
    mo.guard()
    items = mo.registry()
    row = items[name]
    rtx = mo.resources.devices(refresh=True)["rtx"]
    if mo.device(row) != rtx:
        raise mo.Busy("Unexpected RTX member device")
    for key in ("--mmproj-device", "--spec-draft-device", "--device-draft"):
        if mo.arg(row, key) and mo.arg(row, key) != rtx:
            raise mo.Busy("Unexpected secondary device")
    if not sufficient(mo.free_cuda(), (gpu_cost(name) + GPU_RESERVE) / 1024):
        raise mo.Busy("Insufficient VRAM for the next concurrent member")
    if not sufficient(free_ram(), ram_cost(name) + RAM_RESERVE):
        raise mo.Busy("RAM reserve too low for concurrent load")
    # A lost reply does not prove the router rejected the request.
    try:
        mo.fetch(8080, "/models/load", {"model": name}, timeout=90)
    except OSError as error:
        if mo.state(mo.registry()[name]) != "loaded":
            raise RuntimeError(
                "Load outcome unknown, reconcile router state"
            ) from error
    deadline = time.monotonic() + 70
    while mo.state(mo.registry()[name]) != "loaded":
        if time.monotonic() > deadline:
            raise mo.Busy("Concurrent member load timed out")
        time.sleep(0.2)
    if not sufficient(mo.free_cuda(), GPU_RESERVE / 1024):
        raise mo.Busy("RTX reserve too small after load")
    if not sufficient(free_ram(), RAM_RESERVE):
        raise mo.Busy("RAM reserve too small after load")
    return int(mo.arg(mo.registry()[name], "--port"))


def execute_member(req, names, port, gate, results):
    lane = "batch-" + secrets.token_hex(8)
    with mo.resources.admission(time.monotonic() - req.arrived, lane=lane):
        mo.resources.publish(
            source=req.source,
            phase="batch ready",
            mode="omp",
            model=req.model,
            device=mo.resources.devices()["rtx"],
            batch_models=names,
            worker_port=port,
        )
        gate.wait()
        mo.resources.publish(phase="batch inference")
        try:
            if req.alive and not req.alive():
                raise mo.Busy("Cancelled before dispatch")
            answer = req.send(req.body)
            if req.alive and not req.alive():
                raise mo.Busy("Cancelled during dispatch")
            results[req] = (answer, None)
        except BaseException as exc:
            mo.resources.publish(error_detail=type(exc).__name__)
            results[req] = (None, exc)


def run_window(group, prior_restore=False):
    results = {}
    running = {}
    release_wait = {}
    retry = []
    primary = mo.registry()
    had_main = mo.MAIN in primary and mo.state(primary[mo.MAIN]) == "loaded"
    restore = prior_restore or had_main
    has_direct = any(not req.defer_restore for req in group)
    configured = False
    admitted = list(group)
    all_names = set(MEASURED) - {mo.PIN}
    if any(r.model == mo.PIN for r in group):
        all_names.add(mo.PIN)
    slots = router_slots() - int(mo.PIN not in all_names)
    if slots < 1:
        for req in admitted:
            notify(req, error=mo.Busy("Router capacity reserved"))
        return [], False, False
    window_vram = 0
    window_ram = 0

    def finish(req, value=None, error=None):
        if restore and req.defer_restore and isinstance(value, dict):
            value["_suite_restore_pending"] = True
        notify(req, value, error)

    def release_member(req):
        mo.safe_to_release(mo.registry(), [req.model], allow_other_clients=True)
        mo.unload([req.model], owned=True)

    def available_budget():
        # Reserve each admitted worker's peak until it completes, even before
        # its inference has allocated all temporary buffers.
        vram = min(
            round(mo.free_cuda() * 1024),
            window_vram - sum(gpu_cost(r.model) for r in running),
        )
        ram = min(free_ram(), window_ram - sum(ram_cost(r.model) for r in running))
        return vram - GPU_RESERVE, ram - RAM_RESERVE

    def start_members(members):
        nonlocal has_direct
        vram, ram = available_budget()
        selected = choose_group(members, vram, slots - len(running), ram)
        for req in members:
            if req not in selected:
                if req.alive and not req.alive():
                    finish(req, error=mo.Busy("Cancelled before loading"))
                    continue
                if not selected and not running:
                    finish(req, error=mo.Busy("No safe current memory allocation"))
                else:
                    retry.append(req)
        members = selected
        ready = []
        mo.resources.publish(
            batch_models=[r.model for r in running] + [r.model for r in members]
        )
        for req in members:
            if req.alive and not req.alive():
                finish(req, error=mo.Busy("Cancelled before loading"))
                continue
            has_direct |= not req.defer_restore
            try:
                port = load_member(req.model)
                ready.append((req, port))
            except mo.Busy as exc:
                if mo.state(mo.registry()[req.model]) != "unloaded":
                    release_member(req)
                if running or ready:
                    retry.append(req)
                else:
                    finish(req, error=exc)
            except Exception as exc:
                print(
                    "CUDA allocation",
                    req.model,
                    type(exc).__name__,
                    str(exc)[:250],
                    flush=True,
                )
                finish(req, error=exc)
                if mo.state(mo.registry()[req.model]) != "unloaded":
                    release_member(req)
        if not ready:
            return
        # Complete fallible checks before creating threads waiting for the gate.
        mo.resources.publish(
            phase="parallel small-model inference",
            batch_models=[r.model for r in running] + [r.model for r, _ in ready],
            vram_free_mib=round(mo.free_cuda() * 1024),
        )
        gate = threading.Event()
        try:
            for req, port in ready:
                running[req] = _pool.submit(
                    execute_member, req, sorted(all_names), port, gate, results
                )
        finally:
            gate.set()

    try:
        mo.policy("omp", "CUDA small-model window")
        mo.unload()
        configured = True
        overrides = {name: mo.resources.devices()["rtx"] for name in all_names}
        profiles.ensure("omp", mo, device_overrides=overrides)
        if mo.PIN not in all_names:
            mo.keep_bot()
        window_vram = round(mo.free_cuda() * 1024)
        window_ram = free_ram()
        mo.resources.publish(
            source="CUDA batch",
            phase="loading small models",
            batch_models=[],
            model="batch",
            device=mo.resources.devices()["rtx"],
            allow_intel=False,
        )
        start_members(group)
        while running:
            for req, thread in list(running.items()):
                if not thread.done():
                    continue
                if thread.exception() is not None:
                    results[req] = (None, thread.exception())
                try:
                    release_member(req)
                except (mo.Busy, OSError, ValueError, KeyError):
                    now = time.monotonic()
                    if now - release_wait.setdefault(req, now) >= 30:
                        restore = False
                        configured = (
                            False  # keep the uncertain worker and profile untouched
                        )
                        raise mo.Busy(
                            "Unverified release. Recheck worker before reusing capacity."
                        ) from None
                    time.sleep(0.2)
                    continue
                if not req.done.is_set():
                    value, error = results.get(
                        req, (None, mo.Busy("Batch member did not finish"))
                    )
                    finish(req, value, error)
                release_wait.pop(req, None)
                del running[req]
            if (
                len(admitted) < MAX_WINDOW
                and not release_wait
                and not primary_waiting()
                and mo.current() == "omp"
            ):
                with _condition:
                    active_names = {r.model for r in running}
                    candidates = [
                        r
                        for r in _queue
                        if r.model in all_names and r.model not in active_names
                    ]
                    vram, ram = available_budget()
                    next_group = choose_group(
                        candidates,
                        vram,
                        min(slots - len(running), MAX_WINDOW - len(admitted)),
                        ram,
                    )
                    for req in next_group:
                        _queue.remove(req)
                if next_group:
                    admitted.extend(next_group)
                    start_members(next_group)
            if running:
                time.sleep(0.12)
    except Exception as exc:
        for req in admitted:
            if not req.done.is_set() and req not in retry:
                if isinstance(exc, mo.Busy) and not configured and not release_wait:
                    retry.append(req)
                else:
                    finish(req, error=exc)
    finally:
        for thread in running.values():
            thread.exception()
        try:
            if configured:
                mo.unload()
                profiles.ensure("omp", mo)
                mo.keep_bot()
        except Exception as exc:
            for req in admitted:
                if not req.done.is_set() and req not in retry:
                    finish(req, error=exc)
        for req in admitted:
            if not req.done.is_set() and req not in retry:
                finish(req, error=mo.Busy("CUDA window ended"))
    return retry, restore, has_direct


def run_queue():
    global _worker
    need_restore = False
    restore_direct = False
    primary_passed = False
    group = []
    try:
        while True:
            with _condition:
                if not _queue:
                    _worker = None
                    return
                gather_until = min(req.arrived for req in _queue) + 0.7
                while _queue and time.monotonic() < gather_until:
                    _condition.wait(max(0, gather_until - time.monotonic()))
            if primary_waiting() and not (primary_passed and aged()):
                primary_passed = True
                time.sleep(0.25)
                continue
            if mo.current() != "omp":
                with _condition:
                    for req in _queue:
                        notify(req, error=mo.Busy("OMP window ended"))
                    _queue.clear()
                    _worker = None
                return
            try:
                with mo.serial(timeout=0):
                    if primary_waiting() and not (primary_passed and aged()):
                        continue
                    with _condition:
                        group = choose_group(
                            _queue,
                            total_vram() - GPU_RESERVE - DESKTOP_ALLOWANCE,
                            router_slots() - 1,
                        )
                        if not group:
                            req = _queue.pop(0)
                            notify(
                                req,
                                error=mo.Busy(
                                    "No safe RTX allocation for queued model"
                                ),
                            )
                            continue
                        for req in group:
                            _queue.remove(req)
                        _condition.notify_all()
                    primary_passed = False
                    try:
                        retry, need_restore, has_direct = run_window(
                            group, need_restore
                        )
                    except Exception as exc:
                        for member in group:
                            if not member.done.is_set():
                                notify(member, error=exc)
                        raise
                    group = []
                    restore_direct |= has_direct
                    with _condition:
                        for req in retry:
                            _queue.append(req)
                        if need_restore and not _queue and restore_direct:
                            if demand_for_main():
                                mo.schedule_omp_restore()
                            need_restore = False
                            restore_direct = False
                if primary_waiting():
                    time.sleep(0.4)
            except mo.Busy:
                time.sleep(0.3)
    except BaseException as exc:
        with _condition:
            for req in [*group, *_queue]:
                if not req.done.is_set():
                    notify(req, error=exc)
            _queue.clear()
            _worker = None


@contextlib.contextmanager
def primary_turn(model, alive=None):
    """Yield only after the producer has saved a result and confirmed unload."""
    with contextlib.ExitStack() as stack:

        def acquire():
            if alive and not alive():
                raise mo.Busy("Cancelled before resume")
            stack.enter_context(primary_demand(model))
            stack.enter_context(mo.serial())
            if alive and not alive():
                raise mo.Busy("Cancelled before resume")

        def checkpoint():
            if alive and not alive():
                raise mo.Busy("Cancelled at checkpoint")
            if mo.current() != "omp" or not pending():
                return
            stack.close()
            # Give a waiting helper window the turn, then stop further refills.
            with _condition:
                _condition.wait_for(
                    lambda: not _queue or bool(mo.resources.active()), timeout=2
                )
            acquire()
            if mo.current() != "omp":
                raise mo.Busy("Profile changed during handoff")

        acquire()
        yield checkpoint
