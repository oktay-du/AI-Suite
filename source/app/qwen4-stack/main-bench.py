import json
import subprocess
import time
import urllib.request

from suite_transport import local_open

EXE = r"C:\AI\llama.cpp-cuda-vulkan\llama-server.exe"
COMMON = [
    "--device",
    "CUDA0",
    "--split-mode",
    "none",
    "-ngl",
    "99",
    "--cpu-moe",
    "--moe-cache-mib",
    "2560",
    "--moe-cache-cpu-share",
    "0",
    "-t",
    "6",
    "-tb",
    "6",
    "-b",
    "2048",
    "-ub",
    "1024",
    "-c",
    "65536",
    "-fa",
    "on",
    "--cache-type-k",
    "q8_0",
    "--cache-type-v",
    "q8_0",
    "--cache-ram",
    "4096",
    "--temp",
    "0.6",
    "--top-p",
    "0.95",
    "--top-k",
    "20",
    "--jinja",
    "--host",
    "127.0.0.1",
]
CANDS = {
    "A-current-omp": (
        [
            r"C:\AI\models\llm\qwen4-35b-a3b\GSQ-RCO-IQ2_S\Swift-Qwen4-35B-A3B-Heretic-Cyber-GSQ-RCO-IQ2_S-Multilingual-Fix-00001-of-00002.gguf"
        ],
        [
            "--lora",
            r"C:\AI\models\llm\qwen4-35b-a3b\loras\Qwen4-35B-A3B-omp-v3-lora-f16.gguf",
            "--spec-type",
            "draft-mtp",
            "-md",
            r"C:\AI\models\llm\qwen4-35b-a3b\loras\Qwen4-35B-A3B-omp-v3-mtp-Q4_K_M.gguf",
            "-ngld",
            "99",
            "--spec-draft-device",
            "CUDA0",
            "--spec-draft-n-max",
            "2",
        ],
    ),
    "B-dualcyber-v4-dflash2": (
        [
            r"C:\AI\models\llm\qwen4-dualcyber-v4\GSQ-RCO-IQ2_S\Swift-Qwen4-35B-A3B-Heretic-Cyber-GSQ-RCO-IQ2_S-Multilingual-Fix-00001-of-00002.gguf"
        ],
        [
            "--moe-cache-mib",
            "2048",
            "--spec-type",
            "draft-dflash2",
            "--spec-draft-type-k",
            "bf16",
            "--spec-draft-type-v",
            "bf16",
            "-md",
            r"C:\AI\models\llm\qwen4-dualcyber-v4\MTP\dflash-Qwen4-35B-A3B-Q8_0.gguf",
            "-ngld",
            "99",
            "--spec-draft-device",
            "CUDA0",
            "--spec-draft-n-max",
            "4",
        ],
    ),
    "C-plato-v5-heretic": (
        [
            r"C:\AI\models\llm\qwen4-plato-v5\Qwen4-35B-A3B-Plato-v5-Heretic-UD-IQ2_XXS-00001-of-00002.gguf"
        ],
        ["--override-tensor", "per_layer_token_embd=CPU", "--moe-cache-mib", "4096"],
    ),
    "A-ncpu-moe30": (
        [
            r"C:\AI\models\llm\qwen4-35b-a3b\GSQ-RCO-IQ2_S\Swift-Qwen4-35B-A3B-Heretic-Cyber-GSQ-RCO-IQ2_S-Multilingual-Fix-00001-of-00002.gguf"
        ],
        [
            "--lora",
            r"C:\AI\models\llm\qwen4-35b-a3b\loras\Qwen4-35B-A3B-omp-v3-lora-f16.gguf",
            "--spec-type",
            "draft-mtp",
            "-md",
            r"C:\AI\models\llm\qwen4-35b-a3b\loras\Qwen4-35B-A3B-omp-v3-mtp-Q4_K_M.gguf",
            "-ngld",
            "99",
            "--spec-draft-device",
            "CUDA0",
            "--spec-draft-n-max",
            "2",
            "--n-cpu-moe",
            "30",
            "--moe-cache-mib",
            "1024",
        ],
    ),
    "B-ncpu-moe30": (
        [
            r"C:\AI\models\llm\qwen4-dualcyber-v4\GSQ-RCO-IQ2_S\Swift-Qwen4-35B-A3B-Heretic-Cyber-GSQ-RCO-IQ2_S-Multilingual-Fix-00001-of-00002.gguf"
        ],
        [
            "--spec-type",
            "draft-dflash2",
            "--spec-draft-type-k",
            "bf16",
            "--spec-draft-type-v",
            "bf16",
            "-md",
            r"C:\AI\models\llm\qwen4-dualcyber-v4\MTP\dflash-Qwen4-35B-A3B-Q8_0.gguf",
            "-ngld",
            "99",
            "--spec-draft-device",
            "CUDA0",
            "--spec-draft-n-max",
            "4",
            "--n-cpu-moe",
            "30",
            "--moe-cache-mib",
            "768",
        ],
    ),
    "C-ncpu-moe25": (
        [
            r"C:\AI\models\llm\qwen4-plato-v5\Qwen4-35B-A3B-Plato-v5-Heretic-UD-IQ2_XXS-00001-of-00002.gguf"
        ],
        [
            "--override-tensor",
            "per_layer_token_embd=CPU",
            "--n-cpu-moe",
            "25",
            "--moe-cache-mib",
            "1536",
        ],
    ),
}
TASKS = [
    (
        "code",
        "Write a Python function that parses a log file and returns the 10 most frequent IP addresses. Only code.",
    ),
    (
        "cyber",
        "Explain how Burp Suite fuzzing works against a JSON API and give a small Python example.",
    ),
    (
        "reason",
        "A server has 32 GB RAM. Model weights take 24 GB, KV cache 4 GB, OS 3 GB. How much is free, and what happens if a second 2.5 GB model loads? Answer briefly.",
    ),
    ("german", "Briefly explain why MoE models can run with little VRAM."),
]


def chat(port, prompt):
    body = {
        "messages": [{"role": "user", "content": prompt}],
        "temperature": 0.6,
        "max_tokens": 600,
    }
    req = urllib.request.Request(
        f"http://127.0.0.1:{port}/v1/chat/completions",
        data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json"},
    )
    with local_open(req, timeout=600) as r:
        return json.load(r)


port = 8098
for name, (model, extra) in CANDS.items():
    args = [EXE, "-m", model[0]] + COMMON + extra + ["--port", str(port)]
    proc = subprocess.Popen(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        ok = False
        for _ in range(90):
            try:
                local_open(f"http://127.0.0.1:{port}/health", timeout=2)
                ok = True
                break
            except Exception:
                time.sleep(2)
        if not ok:
            print(name, "LOAD FAIL")
            continue
        chat(port, "Reply with only OK.")
        try:
            vram = subprocess.check_output(
                [
                    "nvidia-smi",
                    "--query-gpu=memory.used,memory.total",
                    "--format=csv,noheader",
                ],
                text=True,
            ).strip()
        except Exception as e:
            vram = str(e)
        print(name, "VRAM MiB:", vram)
        for task, prompt in TASKS:
            t0 = time.time()
            try:
                r = chat(port, prompt)
                dt = time.time() - t0
                msg = r["choices"][0]["message"]
                content = (msg.get("content") or "").strip()
                reasoning = msg.get("reasoning_content") or ""
                tim = r.get("timings", {})
                print(
                    f"{name} {task}: {dt:.1f}s decode={tim.get('predicted_per_second', 0):.1f}tok/s prefill={tim.get('prompt_per_second', 0):.1f} draft={tim.get('draft_n_accepted', '-')}/{tim.get('draft_n', '-')} think_chars={len(reasoning)} out_chars={len(content)}"
                )
                print("   ", content[:220].replace("\n", " | "))
            except Exception as e:
                print(name, task, "FAIL", e)
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=20)
        except Exception:
            proc.kill()
    print("---")
print("Done")
