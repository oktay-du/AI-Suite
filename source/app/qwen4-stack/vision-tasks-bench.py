import base64
import json
import subprocess
import time
import urllib.request

from suite_transport import local_open

IMG = base64.b64encode(open(r"C:\AI\qwen4-stack\vision-test.png", "rb").read()).decode()
TASKS = [
    ("Grounding", "Find green Starten button. Answer x,y 0-1000 only."),
    ("OCR", "Transcribe all text in image exactly."),
    ("Describe", "Describe image in one German sentence."),
    ("Fields", "Extract invoice number, amount, date as JSON only."),
    ("UI-List", "List all UI elements with approximate x,y."),
    ("Color", "What color is the Starten button? One word."),
]


def chat(m, prompt):
    body = json.dumps(
        {
            "model": m,
            "messages": [
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": prompt},
                        {
                            "type": "image_url",
                            "image_url": {"url": "data:image/png;base64," + IMG},
                        },
                    ],
                }
            ],
            "max_tokens": 512,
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
    return (
        time.time() - t,
        d.get("usage", {}).get("completion_tokens", 0),
        d["choices"][0]["message"]["content"],
    )


def unload(m):
    try:
        req = urllib.request.Request(
            "http://127.0.0.1:8080/models/unload",
            data=json.dumps({"model": m}).encode(),
            headers={"Content-Type": "application/json"},
        )
        local_open(req, timeout=30)
        time.sleep(4)
    except Exception:
        pass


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
for m in [
    "qwen4-vision",
    "ornith-9b",
    "ui-tars-7b",
    "qwen35-0.8b-vision-heretic",
    "qwen35-2b-vision-heretic",
]:
    print("\n==", m, flush=True)
    for name, prompt in TASKS:
        try:
            dt, tok, out = chat(m, prompt)
            print(
                name,
                round(dt, 1),
                "s",
                tok,
                "tok",
                round(tok / dt, 1) if dt else 0,
                "tok/s VRAM",
                vram(),
                out[:220].replace("\n", " | "),
                flush=True,
            )
        except Exception as e:
            print(name, "ERROR", e, flush=True)
    unload(m)
print("\nQwen4 restored")
body = json.dumps(
    {
        "model": "qwen4-35b-a3b-iq2s",
        "messages": [{"role": "user", "content": "Say OK"}],
        "max_tokens": 512,
    }
).encode()
print(
    json.load(
        local_open(
            urllib.request.Request(
                "http://127.0.0.1:8080/v1/chat/completions",
                data=body,
                headers={"Content-Type": "application/json"},
            )
        )
    )["choices"][0]["message"]["content"][:80]
)
