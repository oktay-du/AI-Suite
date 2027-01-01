import base64
import json
import subprocess
import time
import urllib.request

from suite_transport import local_open

IMG = base64.b64encode(open(r"C:\AI\qwen4-stack\vision-test.png", "rb").read()).decode()


def chat(model, content, mt=512):
    body = json.dumps(
        {
            "model": model,
            "messages": [{"role": "user", "content": content}],
            "max_tokens": mt,
            "temperature": 0,
        }
    ).encode()
    req = urllib.request.Request(
        "http://127.0.0.1:8080/v1/chat/completions",
        data=body,
        headers={"Content-Type": "application/json"},
    )
    t = time.time()
    with local_open(req, timeout=300) as r:
        d = json.load(r)
    dt = time.time() - t
    tok = d.get("usage", {}).get("completion_tokens", 0)
    return dt, tok, d["choices"][0]["message"]["content"]


def unload(m):
    try:
        req = urllib.request.Request(
            "http://127.0.0.1:8080/models/unload",
            data=json.dumps({"model": m}).encode(),
            headers={"Content-Type": "application/json"},
        )
        local_open(req, timeout=30)
        time.sleep(4)
    except Exception as e:
        print("unload", m, e)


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
    except Exception:
        return "?"


unload("qwen4-35b-a3b-iq2s")
unload("qwen4-vision")
for m in ["ornith-9b", "ui-tars-7b", "vision-qwen3vl-8b", "vision-qwen3vl-4b"]:
    print("\n==", m, flush=True)
    try:
        dt, tok, out = chat(m, "Write Python binary search with tests.", 256)
        print(
            "code kalt",
            round(dt, 1),
            "s",
            tok,
            "tok",
            round(tok / dt, 1),
            "tok/s VRAM",
            vram(),
            out[:160].replace("\n", " | "),
            flush=True,
        )
        dt, tok, out = chat(
            m,
            [
                {
                    "type": "text",
                    "text": "Find green Starten button. Answer x,y 0-1000 only.",
                },
                {
                    "type": "image_url",
                    "image_url": {"url": "data:image/png;base64," + IMG},
                },
            ],
            512,
        )
        print(
            "vision",
            round(dt, 1),
            "s VRAM",
            vram(),
            out[:160].replace("\n", " | "),
            flush=True,
        )
    except Exception as e:
        print("ERROR", e, flush=True)
    unload(m)
print("\nQwen4 restored:")
dt, tok, out = chat("qwen4-35b-a3b-iq2s", "Say OK", 512)
print(round(dt, 1), "s", out[:80], "VRAM", vram())
