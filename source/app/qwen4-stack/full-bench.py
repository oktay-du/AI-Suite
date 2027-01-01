import base64
import concurrent.futures
import json
import time
import urllib.request

from suite_transport import local_open

B = "http://127.0.0.1:8080"


def post(p, d, t=600):
    r = urllib.request.Request(
        B + p, data=json.dumps(d).encode(), headers={"Content-Type": "application/json"}
    )
    return json.load(local_open(r, timeout=t))


def chat(m, prompt, img=None, mt=256):
    c = [{"type": "text", "text": prompt}]
    if img:
        c.append(
            {
                "type": "image_url",
                "image_url": {
                    "url": "data:image/png;base64,"
                    + base64.b64encode(open(img, "rb").read()).decode()
                },
            }
        )
    t = time.time()
    r = post(
        "/v1/chat/completions",
        {
            "model": m,
            "messages": [{"role": "user", "content": c}],
            "max_tokens": mt,
            "temperature": 0.1,
        },
    )
    dt = time.time() - t
    u = r.get("usage", {})
    return (
        dt,
        u.get("completion_tokens", 0),
        r["choices"][0]["message"]["content"][:200],
    )


def unload(m):
    try:
        post("/models/unload", {"model": m}, 30)
    except Exception:
        pass


models = [
    "qwen35-2b-abl",
    "qwen35-4b-abl",
    "vision-qwen3vl-4b",
    "qwen3-asr",
    "qwen4-35b-a3b-iq2s",
]
print("== Cold and warm load time and quality ==")
for m in models:
    unload(m)
    time.sleep(1)
    try:
        dt, tok, out = chat(m, "Reply with only OK", mt=16)
        print(m, "kalt", round(dt, 1), "s", out[:40])
        dt, tok, out = chat(
            m, "Write a Python function add(a,b) with a docstring.", mt=200
        )
        print(
            m,
            "warm code",
            round(dt, 1),
            "s",
            tok,
            "tok",
            round(tok / dt, 1) if dt else 0,
            "tok/s",
        )
    except Exception as e:
        print(m, "ERROR", e)
print("== Vision ==")
for m in ["vision-qwen3vl-4b"]:
    try:
        dt, tok, out = chat(
            m,
            "Locate the green Start button. Return x,y in 0-1000.",
            r"C:\AI\qwen4-stack\vision-test.png",
            128,
        )
        print(m, round(dt, 1), "s", out)
    except Exception as e:
        print(m, e)
print("== Long context Qwen4 ==")
try:
    dt, tok, out = chat(
        "qwen4-35b-a3b-iq2s",
        "Summarize: " + ("The stack runs locally. " * 2000),
        mt=128,
    )
    print("32k-ish", round(dt, 1), "s", tok, "tok")
except Exception as e:
    print(e)
print("== Parallel Qwen4 + 4B ==")
with concurrent.futures.ThreadPoolExecutor(2) as ex:
    f = [
        ex.submit(
            chat,
            "qwen4-35b-a3b-iq2s",
            "Explain recursion in five sentences.",
            None,
            256,
        ),
        ex.submit(
            chat, "qwen35-4b-abl", "Explain recursion in five sentences.", None, 256
        ),
    ]
    for x in f:
        print(round(x.result()[0], 1), "s", x.result()[1], "tok")
