import json
import subprocess
import time
import urllib.request

from suite_transport import local_open

EXE = r"C:\AI\llama.cpp-cuda-vulkan\llama-server.exe"
MODEL = r"C:\AI\models\llm\qwen4-35b-a3b\GSQ-RCO-IQ2_S\Swift-Qwen4-35B-A3B-Heretic-Cyber-GSQ-RCO-IQ2_S-Multilingual-Fix-00001-of-00002.gguf"
LORA = r"C:\AI\models\llm\qwen4-35b-a3b\loras\Qwen4-35B-A3B-omp-v3-lora-f16.gguf"
MTP = r"C:\AI\models\llm\qwen4-35b-a3b\loras\Qwen4-35B-A3B-omp-v3-mtp-Q4_K_M.gguf"
BASE = [
    EXE,
    "--host",
    "127.0.0.1",
    "--port",
    "8081",
    "--model",
    MODEL,
    "--device",
    "CUDA0",
    "--split-mode",
    "none",
    "--lora",
    LORA,
    "--spec-type",
    "draft-mtp",
    "--spec-draft-model",
    MTP,
    "--n-gpu-layers-draft",
    "99",
    "--spec-draft-device",
    "CUDA0",
    "--spec-draft-n-max",
    "2",
    "--spec-draft-type-k",
    "q8_0",
    "--spec-draft-type-v",
    "q8_0",
    "--override-tensor",
    "per_layer_token_embd=CPU",
    "--load-mode",
    "none",
    "--lazy-mode",
    "on",
    "--fit",
    "off",
    "--n-gpu-layers",
    "99",
    "--parallel",
    "1",
    "--threads",
    "6",
    "--threads-batch",
    "6",
    "--ctx-size",
    "65536",
    "--flash-attn",
    "on",
    "--cache-type-k",
    "q8_0",
    "--cache-type-v",
    "q8_0",
    "--cache-ram",
    "2048",
    "--temp",
    "0.6",
    "--top-p",
    "0.95",
    "--top-k",
    "20",
    "--jinja",
    "--reasoning-format",
    "deepseek",
    "--reasoning-budget",
    "2048",
]
VARIANTS = [
    (
        "A cpu-moe cache2560 b2048 ub1024",
        [
            "--cpu-moe",
            "--moe-cache-mib",
            "2560",
            "--batch-size",
            "2048",
            "--ubatch-size",
            "1024",
        ],
    ),
    (
        "B cpu-moe cache1792",
        [
            "--cpu-moe",
            "--moe-cache-mib",
            "1792",
            "--batch-size",
            "2048",
            "--ubatch-size",
            "1024",
        ],
    ),
    (
        "C cpu-moe cache1024",
        [
            "--cpu-moe",
            "--moe-cache-mib",
            "1024",
            "--batch-size",
            "2048",
            "--ubatch-size",
            "1024",
        ],
    ),
    (
        "D cpu-moe cache512",
        [
            "--cpu-moe",
            "--moe-cache-mib",
            "512",
            "--batch-size",
            "2048",
            "--ubatch-size",
            "1024",
        ],
    ),
    (
        "E n-cpu-moe30",
        ["--n-cpu-moe", "30", "--batch-size", "2048", "--ubatch-size", "1024"],
    ),
    (
        "F n-cpu-moe20",
        ["--n-cpu-moe", "20", "--batch-size", "2048", "--ubatch-size", "1024"],
    ),
    (
        "G cpu-moe cache2048 b4096 ub2048",
        [
            "--cpu-moe",
            "--moe-cache-mib",
            "2048",
            "--batch-size",
            "4096",
            "--ubatch-size",
            "2048",
        ],
    ),
    (
        "H cpu-moe cache1536 b4096 ub4096",
        [
            "--cpu-moe",
            "--moe-cache-mib",
            "1536",
            "--batch-size",
            "4096",
            "--ubatch-size",
            "4096",
        ],
    ),
]
PROMPT = "Write a Python quicksort with tests, explain briefly in German. " * 20


def vram():
    try:
        out = subprocess.check_output(
            [
                "nvidia-smi",
                "--query-gpu=memory.used,memory.free",
                "--format=csv,noheader,nounits",
            ],
            text=True,
        )
        return out.strip()
    except Exception as e:
        return str(e)


def ram(pid):
    try:
        out = subprocess.check_output(
            [
                "powershell",
                "-NoProfile",
                "-Command",
                f"(Get-Process -Id {pid}).WorkingSet64/1GB",
            ],
            text=True,
        )
        return round(float(out.strip().replace(",", ".")), 2)
    except Exception:
        return -1


for name, extra in VARIANTS:
    print("\n==", name, flush=True)
    p = subprocess.Popen(
        BASE + extra, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
    )
    try:
        t0 = time.time()
        ok = False
        while time.time() - t0 < 120:
            if p.poll() is not None:
                break
            try:
                local_open("http://127.0.0.1:8081/health", timeout=2)
                ok = True
                break
            except Exception:
                time.sleep(2)
        if not ok:
            print("LOAD FAIL exit", p.poll(), flush=True)
            continue
        print(
            "load",
            round(time.time() - t0, 1),
            "s VRAM used/free MiB:",
            vram(),
            "RAM GB:",
            ram(p.pid),
            flush=True,
        )
        for label, prompt, mt in [
            ("warm", "OK", 8),
            ("code-longprompt", PROMPT, 256),
            ("code2", "Write binary search in Python with tests.", 256),
        ]:
            body = json.dumps(
                {
                    "messages": [{"role": "user", "content": prompt}],
                    "max_tokens": mt,
                    "temperature": 0.6,
                }
            ).encode()
            req = urllib.request.Request(
                "http://127.0.0.1:8081/v1/chat/completions",
                data=body,
                headers={"Content-Type": "application/json"},
            )
            t = time.time()
            with local_open(req, timeout=300) as r:
                d = json.load(r)
            dt = time.time() - t
            tok = d.get("usage", {}).get("completion_tokens", 0)
            tim = d.get("timings", {})
            print(
                label,
                round(dt, 1),
                "s",
                tok,
                "tok",
                round(tok / dt, 1) if dt else 0,
                "tok/s timings:",
                {
                    k: round(v, 1) if isinstance(v, (int, float)) else v
                    for k, v in tim.items()
                    if k
                    in (
                        "prompt_per_second",
                        "predicted_per_second",
                        "draft_n",
                        "draft_n_accepted",
                    )
                },
                flush=True,
            )
        print("VRAM used/free MiB:", vram(), "RAM GB:", ram(p.pid), flush=True)
    except Exception as e:
        print("ERROR", e, flush=True)
    finally:
        p.terminate()
        try:
            p.wait(timeout=15)
        except Exception:
            p.kill()
        time.sleep(3)
print("\nDone. Restart the router in OMP mode.")
