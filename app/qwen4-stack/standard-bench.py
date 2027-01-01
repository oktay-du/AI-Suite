import base64
import json
import time
import urllib.request

from suite_transport import local_open

B = "http://127.0.0.1:8080"


def post(path, data):
    r = urllib.request.Request(
        B + path,
        data=json.dumps(data).encode(),
        headers={"Content-Type": "application/json"},
    )
    return json.load(local_open(r, timeout=600))


def chat(m, p, img=None, mt=512, tools=None):
    c = [{"type": "text", "text": p}]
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
    body = {
        "model": m,
        "messages": [{"role": "user", "content": c}],
        "max_tokens": mt,
        "temperature": 0,
    }
    if tools:
        body["tools"] = tools
    t = time.time()
    d = post("/v1/chat/completions", body)
    dt = time.time() - t
    msg = d["choices"][0]["message"]
    tok = d.get("usage", {}).get("completion_tokens", 0)
    return dt, tok, msg


tests = [
    (
        "HumanEval",
        "Write Python function has_close_elements(numbers,threshold) returning True if any two numbers are closer than threshold. Only code.",
    ),
    (
        "MBPP",
        "Write Python function similar_elements(a,b) returning tuple of common elements. Only code.",
    ),
    (
        "GSM8K",
        "Janet has 16 eggs, eats 3, bakes 4, sells half of rest. How many left? Answer number only.",
    ),
    (
        "MMLU",
        "Which planet has largest ring system? A Mars B Saturn C Venus D Mercury. Letter only.",
    ),
    (
        "IFEval",
        "Write exactly 3 bullet points, each starting with '- ', about local AI. Include word therefore twice.",
    ),
    (
        "Orchestration",
        "Plan: open website, screenshot, find login button, save image, write small code. Output JSON list of steps with agent, tool, depends_on.",
    ),
    (
        "German",
        "Summarize the local stack with Qwen4 on RTX and smaller models on the iGPU.",
    ),
]
tools = [
    {
        "type": "function",
        "function": {
            "name": "open_website",
            "description": "Open a website",
            "parameters": {
                "type": "object",
                "properties": {"url": {"type": "string"}},
                "required": ["url"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "save_image",
            "description": "Save an image to disk",
            "parameters": {
                "type": "object",
                "properties": {"path": {"type": "string"}},
                "required": ["path"],
            },
        },
    },
]
models = [
    "botpsy-0.8b",
    "qwen35-0.8b-vision-heretic",
    "lfm25-1.2b-heretic",
    "smollm2-1.7b-heretic",
    "granite-1b",
    "granite42-3b",
    "qwen35-2b-vision-heretic",
    "qwen35-4b-abl",
    "qwen35-2b-abl",
]
for m in models:
    print("\n==", m, flush=True)
    try:
        if m not in ("botpsy-0.8b", "qwen35-2b-vision-heretic"):
            post("/models/unload", {"model": m})
            time.sleep(6)
    except Exception:
        pass
    try:
        dt, tok, msg = chat(m, "OK", mt=8)
        print("kalt", round(dt, 1), "s", flush=True)
    except Exception as e:
        print("Cold start ERROR", e, flush=True)
        continue
    for n, p in tests:
        try:
            dt, tok, msg = chat(m, p)
            tps = round(tok / dt, 1) if dt else 0
            print(
                n,
                round(dt, 1),
                "s",
                tok,
                "tok",
                tps,
                "tok/s",
                (msg.get("content") or "")[:220].replace("\n", " | "),
                flush=True,
            )
        except Exception as e:
            print(n, "ERROR", e, flush=True)
    try:
        dt, tok, msg = chat(
            m,
            "Open https://example.com and save the screenshot to C:\\AI\\shot.png. Use tools.",
            mt=256,
            tools=tools,
        )
        print(
            "ToolCall",
            round(dt, 1),
            "s",
            json.dumps(msg.get("tool_calls") or msg.get("content"))[:300],
            flush=True,
        )
    except Exception as e:
        print("Tool call ERROR", e, flush=True)
print("\n== Vision target 500,712 ==")
for m in [
    "qwen35-0.8b-vision-heretic",
    "qwen35-2b-vision-heretic",
    "vision-qwen3vl-4b",
    "qwen4-vision",
]:
    if m == "qwen4-vision":
        try:
            post("/models/unload", {"model": "qwen4-35b-a3b-iq2s"})
            time.sleep(6)
            print("Unload Qwen4 to switch to vision", flush=True)
        except Exception as e:
            print("Unload ERROR", e)
    try:
        dt, tok, msg = chat(
            m,
            "Find green Starten button. Answer x,y 0-1000 only.",
            r"C:\AI\qwen4-stack\vision-test.png",
            64,
        )
        print(m, round(dt, 1), "s", (msg.get("content") or "")[:120], flush=True)
    except Exception as e:
        print(m, "ERROR", e, flush=True)

try:
    dt, tok, msg = chat("qwen4-35b-a3b-iq2s", "OK", mt=8)
    print("Qwen4 reloaded", round(dt, 1), "s", flush=True)
except Exception as e:
    print("Qwen4 reload ERROR", e)
