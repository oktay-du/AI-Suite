import json
import subprocess
import time
import urllib.request

from suite_transport import local_open

EXE = r"C:\AI\llama.cpp-cuda-vulkan\llama-server.exe"
MODELS = {
    "qwen35-2b-abl": r"C:\AI\models\llm\memory-candidates\Huihui-Qwen3.5-2B-abliterated.i1-Q4_K_M.gguf",
    "qwen35-4b-abl": r"C:\AI\models\llm\memory-candidates\Huihui-Qwen3.5-4B-abliterated.Q4_K_M.gguf",
    "vision-4b-text": r"C:\AI\models\vision\DeepSeek-V4-Pro-Qwen3.5-4B-UNCENSORED-heretic.Q4_K_M.gguf",
    "qwen3vl-4b-text": r"C:\AI\models\vision\Qwen3-VL-4B-Instract-heretic-imatrix-Q4_K_M.gguf",
    "gemma4-e4b-text": r"C:\AI\models\vision\gemma-4-E4B-it-ultra-uncensored-heretic-Q4_K_M.gguf",
    "lfm25-vl-text": r"C:\AI\models\vision\LFM2.5-VL-3B-heretic-Q4_K_M.gguf",
}
TASKS = [
    (
        "judge",
        "Classify as bug, feature, question or other. The router stopped responding.",
    ),
    (
        "advisor",
        "Find the bug, one sentence:\n\ndef avg(xs):\n    return sum(xs)/len(xs)+1",
    ),
    ("plan", "List max 4 short steps to migrate a memory backend without data loss."),
    ("task-code", "Write a Python function dedupe(xs) keeping order. Only code."),
    (
        "slow-reason",
        "A train travels 60 km in 45 minutes, then 40 km in 30 minutes. Average speed in km/h? Only the number.",
    ),
    (
        "commit",
        "One-line git commit message, imperative, max 60 chars, only the message:\n\ndiff: router models-max lowered to 3, vision models load sequentially",
    ),
    (
        "tiny-title",
        "Return a title of at most six words. Browser controls were enabled.",
    ),
    ("summary", "Summarize in one German sentence. The memory backend was replaced."),
]


def chat(port, prompt):
    body = {
        "messages": [{"role": "user", "content": prompt}],
        "temperature": 0.1,
        "max_tokens": 300,
        "chat_template_kwargs": {"enable_thinking": False},
    }
    req = urllib.request.Request(
        f"http://127.0.0.1:{port}/v1/chat/completions",
        data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json"},
    )
    with local_open(req, timeout=180) as r:
        return json.load(r)


port = 8099
for name, path in MODELS.items():
    proc = subprocess.Popen(
        [
            EXE,
            "-m",
            path,
            "--device",
            "Vulkan1",
            "-c",
            "8192",
            "--jinja",
            "--host",
            "127.0.0.1",
            "--port",
            str(port),
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        ok = False
        for _ in range(60):
            try:
                local_open(f"http://127.0.0.1:{port}/health", timeout=2)
                ok = True
                break
            except Exception:
                time.sleep(2)
        if not ok:
            print(name, "LOAD FAIL")
            continue
        for task, prompt in TASKS:
            t0 = time.time()
            try:
                r = chat(port, prompt)
                dt = time.time() - t0
                out = (
                    (r["choices"][0]["message"].get("content") or "")
                    .strip()
                    .replace("\n", " | ")
                )
                print(f"{name} {task}: {dt:.1f}s :: {out[:200]}")
            except Exception as e:
                print(name, task, "FAIL", e)
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=15)
        except Exception:
            proc.kill()
    print("---")
print("Done")
