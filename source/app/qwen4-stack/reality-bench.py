import json
import threading
import time
import urllib.request

from suite_transport import local_open

B = "http://127.0.0.1:8080"


def get(p):
    return json.load(local_open(B + p, timeout=30))


def chat(m, p, mt=256):
    r = urllib.request.Request(
        B + "/v1/chat/completions",
        data=json.dumps(
            {
                "model": m,
                "messages": [{"role": "user", "content": p}],
                "max_tokens": mt,
                "temperature": 0,
            }
        ).encode(),
        headers={"Content-Type": "application/json"},
    )
    t = time.time()
    d = json.load(local_open(r, timeout=600))
    dt = time.time() - t
    tok = d.get("usage", {}).get("completion_tokens", 0)
    return (
        round(dt, 1),
        tok,
        round(tok / dt, 1) if dt else 0,
        (d["choices"][0]["message"].get("content") or "")[:160].replace("\n", " | "),
    )


print("== Status ==")
for m in get("/models")["data"]:
    print(m["id"], m.get("status", {}).get("value"))


def par(jobs):
    res = {}

    def run(m, p):
        try:
            res[m] = chat(m, p)
        except Exception as e:
            res[m] = ("ERROR", str(e))

    ts = [threading.Thread(target=run, args=j) for j in jobs]
    t = time.time()
    [x.start() for x in ts]
    [x.join() for x in ts]
    print("parallel total", round(time.time() - t, 1), "s")
    for m in res:
        print(m, res[m])


print("\n== OMP test with Qwen4 CUDA ==")
par(
    [
        ("qwen4-35b-a3b-iq2s", "Write a Python quicksort with tests. Only code."),
        (
            "botpsy-0.8b",
            "Route this task: open website, screenshot, save image. JSON steps only.",
        ),
        (
            "qwen35-2b-vision-heretic",
            "Explain what a router model does in two sentences.",
        ),
    ]
)
print("\n== Lazy specialist on iGPU ==")
par(
    [
        ("qwen4-35b-a3b-iq2s", "Write Python binary search. Only code."),
        (
            "lfm25-1.2b-heretic",
            "Summarize local AI using RTX and iGPU in one sentence.",
        ),
    ]
)
print("\n== LU test with two CUDA models ==")
par(
    [
        ("botpsy-0.8b", "Route: code review plus image check. JSON only."),
        ("qwen35-2b-vision-heretic", "Say hello briefly in German."),
        ("qwen35-4b-abl", "Write Python fibonacci. Only code."),
        ("ornith-9b", "Write Python palindrome check. Only code."),
    ]
)
print("\n== Status after test ==")
for m in get("/models")["data"]:
    print(m["id"], m.get("status", {}).get("value"))
