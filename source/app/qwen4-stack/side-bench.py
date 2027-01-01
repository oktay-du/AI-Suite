import base64
import json
import sys
import time
import urllib.error
import urllib.request

from suite_transport import local_open

BASE = "http://127.0.0.1:8080"


def post(path, body, timeout=600):
    req = urllib.request.Request(
        BASE + path,
        data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json"},
    )
    t = time.time()
    try:
        with local_open(req, timeout=timeout) as r:
            return json.load(r), time.time() - t
    except urllib.error.HTTPError as e:
        raise RuntimeError(
            f"HTTP {e.code}: {e.read().decode(errors='replace')[:400]}"
        ) from e


def unload(model):
    for path, body in [
        ("/models/unload", {"model": model}),
        ("/v1/models/unload", {"model": model}),
    ]:
        try:
            post(path, body, timeout=30)
            print(f"  unloaded {model}")
            return
        except Exception:
            pass
    print(f"  unload failed {model}")


def chat(model, msgs, max_tokens=800):
    d, sec = post(
        "/v1/chat/completions",
        {
            "model": model,
            "messages": msgs,
            "max_tokens": max_tokens,
            "temperature": 0.1,
        },
    )
    m = d["choices"][0]["message"]
    txt = (m.get("content") or "").strip() or (
        "[reasoning] " + (m.get("reasoning_content") or "")[-400:]
    )
    return sec, txt[:700], d.get("timings", {}).get("predicted_per_second")


img_path = sys.argv[1] if len(sys.argv) > 1 else r"C:\AI\qwen4-stack\vision-test.png"
b64 = base64.b64encode(open(img_path, "rb").read()).decode()
img = {"type": "image_url", "image_url": {"url": "data:image/png;base64," + b64}}
VISION = ["vision-4b", "vision-qwen3vl-4b", "vision-gemma4-e4b", "lfm25-vl-heretic"]
only = sys.argv[2:] or VISION
for model in only:
    for label, prompt in [
        ("describe", "Briefly describe the image and transcribe any visible text."),
        (
            "ground",
            "Where is the center of the green button? Answer only with coordinates x,y in 0-1000.",
        ),
    ]:
        try:
            sec, txt, tps = chat(
                model,
                [{"role": "user", "content": [img, {"type": "text", "text": prompt}]}],
            )
            print(f"{model} {label} {sec:.1f}s tok_s={tps}\n  {txt}\n", flush=True)
        except Exception as e:
            print(f"{model} {label} ERROR {e}\n", flush=True)
    unload(model)
print("DONE")
