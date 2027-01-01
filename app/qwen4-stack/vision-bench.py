import base64
import json
import subprocess
import time
import urllib.request

from suite_transport import local_open

EXE = r"C:\AI\llama.cpp-cuda-vulkan\llama-server.exe"
MODEL = r"C:\AI\models\llm\qwen4-35b-a3b\GSQ-RCO-IQ2_S\Swift-Qwen4-35B-A3B-Heretic-Cyber-GSQ-RCO-IQ2_S-Multilingual-Fix-00001-of-00002.gguf"
MMPROJ = r"C:\AI\models\llm\qwen4-35b-a3b\mmproj-BF16.gguf"
LORA = r"C:\AI\models\llm\qwen4-35b-a3b\loras\Qwen4-35B-A3B-omp-v3-lora-f16.gguf"
MTP = r"C:\AI\models\llm\qwen4-35b-a3b\loras\Qwen4-35B-A3B-omp-v3-mtp-Q4_K_M.gguf"
IMG = base64.b64encode(open(r"C:\AI\qwen4-stack\vision-test.png", "rb").read()).decode()


def base(ctx="49000", cache="512", mmdev="CUDA0", lora=True, mtp=True, cpumoe=True):
    a = [
        EXE,
        "--host",
        "127.0.0.1",
        "--port",
        "8081",
        "--model",
        MODEL,
        "--mmproj",
        MMPROJ,
        "--mmproj-offload",
        "--mmproj-device",
        mmdev,
        "--device",
        "CUDA0",
        "--split-mode",
        "none",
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
        "--batch-size",
        "2048",
        "--ubatch-size",
        "512",
        "--ctx-size",
        ctx,
        "--flash-attn",
        "on",
        "--cache-type-k",
        "q8_0",
        "--cache-type-v",
        "q8_0",
        "--temp",
        "0.6",
        "--top-p",
        "0.95",
        "--top-k",
        "20",
        "--jinja",
    ]
    if cpumoe:
        a += ["--cpu-moe", "--moe-cache-mib", cache]
    else:
        a += ["--n-cpu-moe", "30"]
    if lora:
        a += ["--lora", LORA]
    if mtp:
        a += [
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
        ]
    return a


VARIANTS = [
    ("A current ctx49000 cache512 lora+mtp", base()),
    ("B without LoRA/MTP", base(lora=False, mtp=False)),
    ("C mmproj iGPU", base(mmdev="Vulkan1")),
    ("D ctx32768", base(ctx="32768")),
    ("E cache0", base(cache="0")),
    ("F n-cpu-moe30", base(cpumoe=False)),
]


def vram():
    try:
        return subprocess.check_output(
            [
                "nvidia-smi",
                "--query-gpu=memory.used,memory.free",
                "--format=csv,noheader,nounits",
            ],
            text=True,
        ).strip()
    except Exception as e:
        return str(e)


for name, args in VARIANTS:
    print("\n==", name, flush=True)
    p = subprocess.Popen(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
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
            "load", round(time.time() - t0, 1), "s VRAM used/free:", vram(), flush=True
        )
        body = json.dumps(
            {
                "messages": [
                    {
                        "role": "user",
                        "content": [
                            {
                                "type": "text",
                                "text": "Find green Starten button. Answer x,y 0-1000 only.",
                            },
                            {
                                "type": "image_url",
                                "image_url": {"url": "data:image/png;base64," + IMG},
                            },
                        ],
                    }
                ],
                "max_tokens": 64,
                "temperature": 0,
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
        print(
            "vision",
            round(time.time() - t, 1),
            "s",
            d["choices"][0]["message"]["content"][:120],
            "VRAM:",
            vram(),
            flush=True,
        )
    except Exception as e:
        print("ERROR", e, flush=True)
    finally:
        p.terminate()
        try:
            p.wait(timeout=15)
        except Exception:
            p.kill()
        time.sleep(3)
print("\nFertig.")
