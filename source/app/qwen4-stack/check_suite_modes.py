"""Local mode smoke test with idle-only preconditions. No benchmarks or user images."""

import json
import sys
import time
from pathlib import Path

import psutil
import suite_modes as m
from suite_image_catalog import MUSCALER


def pid(port):
    return next(
        c.pid
        for c in psutil.net_connections(kind="tcp4")
        if c.status == "LISTEN" and c.laddr.port == port
    )


router = pid(8080)
jarvis = pid(8091)
events = []


def workers():
    return [
        p
        for p in psutil.Process(router).children()
        if p.is_running() and p.name().lower() == "llama-server.exe"
    ]


def sample(label):
    assert pid(8080) == router and pid(8091) == jarvis
    current = m.registry()
    active = m.residents(current)
    proc = workers()
    info = dict(
        label=label,
        mode=m.current(),
        router=router,
        jarvis=jarvis,
        profiles={k: m.state(current[k]) for k in active},
        children=[p.pid for p in proc],
        rss_mib=round(sum(p.memory_info().rss for p in proc) / 2**20),
        ram_free_mib=round(psutil.virtual_memory().available / 2**20),
        gpu_free_mib=round(m.free_cuda() * 1024),
        comfy_pool_mib=round(
            m.fetch(8188, "/system_stats")["devices"][0]["torch_vram_total"] / 2**20
        ),
    )
    print(json.dumps(info), flush=True)
    events.append(info)
    assert m.current() != "lu" or len(active) <= 1
    return info


def empty(label):
    end = time.monotonic() + 10
    while workers() and time.monotonic() < end:
        time.sleep(0.2)
    row = sample(label)
    assert not row["children"] and not row["profiles"]
    return row


def load(n):
    m.guard()
    m.prepare(n)
    m.fetch(8080, "/models/load", {"model": n}, timeout=90)
    end = time.monotonic() + 90
    while m.state(m.registry()[n]) != "loaded":
        if time.monotonic() > end:
            raise RuntimeError("load timeout")
        time.sleep(0.25)
    row = sample("loaded " + n)
    assert row["children"] and n in row["profiles"]


def run():
    m.guard()
    assert not m.residents(m.registry())
    before = empty("before")
    try:
        m.switch("omp", "Offline warmup check", warm=False)
        with m.serial():
            load("granite-1b")
            load("qwen35-2b-abl")
            assert list(events[-1]["profiles"]) == ["qwen35-2b-abl"]
            assert (
                m.device(m.registry()["qwen35-2b-abl"])
                == m.resources.devices()["intel"]
            )
        with m.exclusive("Image Studio test"):
            empty("OMP to LU")
            load("ui-tars-7b")
            m.unload()
            after = empty("CUDA released")
            assert after["gpu_free_mib"] >= before["gpu_free_mib"] - 512
            graph = {
                "1": {
                    "class_type": "EmptyImage",
                    "inputs": {
                        "width": 96,
                        "height": 96,
                        "color": 3276800,
                        "batch_size": 1,
                    },
                },
                "2": {
                    "class_type": "UpscaleModelLoader",
                    "inputs": {"model_name": MUSCALER},
                },
                "3": {
                    "class_type": "ImageUpscaleWithModel",
                    "inputs": {"upscale_model": ["2", 0], "image": ["1", 0]},
                },
                "4": {"class_type": "PreviewImage", "inputs": {"images": ["3", 0]}},
            }
            job = m.fetch(
                8188, "/prompt", {"prompt": graph, "client_id": "suite_mode_smoke"}
            )["prompt_id"]
            end = time.monotonic() + 120
            while time.monotonic() < end:
                rec = m.fetch(8188, "/history/" + job).get(job)
                if rec:
                    break
                time.sleep(0.4)
            assert (
                rec
                and rec["status"]["status_str"] == "success"
                and "4" in rec["outputs"]
            )
            empty("ComfyUI MuScaler finished")
            m.comfy_free()
            endrow = empty("after ComfyUI free")
            assert endrow["comfy_pool_mib"] < 512
        result = {"passed": True, "events": events, "comfy_job": job, "warm_35b": False}
        target = (
            Path(sys.argv[1])
            if len(sys.argv) > 1
            else m.HOME / "suite-data" / "last-mode-test.json"
        )
        target.write_text(json.dumps(result, indent=2), "utf8")
    finally:
        with m.serial():
            m.guard()
            m.unload()
            m.save("lu", "After verification")


if __name__ == "__main__":
    run()
