import json
import time
import urllib.request

from suite_transport import local_open

BASE = "http://127.0.0.1:8080"
MODELS = [
    "lfm3-hindsight",
    "minicpm-2b",
    "vision-2b",
    "lfm25-vl-heretic",
    "lfm3-abl-q4",
    "minicpm-1b-abl",
    "qwen35-2b-abl",
]
CASES = [
    (
        "The demo user runs a local model with two GPUs.",
        ["Qwen4", "MSI", "RTX 4060", "32", "64"],
    ),
    (
        "The stack runs on port 8080. The memory service uses 8888.",
        ["8080", "8888", "Vision", "MOSS"],
    ),
    (
        "Decision: enable browser controls for the local test.",
        ["Subagent", "Browser", "sequential", "Index"],
    ),
]
SCHEMA = {
    "type": "object",
    "properties": {
        "facts": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {"what": {"type": "string"}},
                "required": ["what"],
                "additionalProperties": False,
            },
        }
    },
    "required": ["facts"],
    "additionalProperties": False,
}


def post(path, body, timeout=300):
    req = urllib.request.Request(
        BASE + path,
        data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json"},
    )
    with local_open(req, timeout=timeout) as r:
        return json.load(r)


for m in MODELS:
    try:
        post("/models/load", {"model": m}, 120)
    except Exception as e:
        print(m, "LOAD FAIL", e)
        continue
    for i, (text, keys) in enumerate(CASES):
        t0 = time.time()
        try:
            r = post(
                "/v1/chat/completions",
                {
                    "model": m,
                    "messages": [
                        {
                            "role": "system",
                            "content": "Extract durable facts. Respond with one JSON object matching the schema.",
                        },
                        {"role": "user", "content": text},
                    ],
                    "temperature": 0.1,
                    "max_tokens": 512,
                    "response_format": {
                        "type": "json_schema",
                        "json_schema": {
                            "name": "facts",
                            "strict": True,
                            "schema": SCHEMA,
                        },
                    },
                },
            )
            dt = time.time() - t0
            content = r["choices"][0]["message"].get("content") or ""
            try:
                facts = [f["what"] for f in json.loads(content)["facts"]]
                valid = True
            except Exception:
                facts = []
                valid = False
            hit = sum(1 for k in keys if any(k.lower() in f.lower() for f in facts))
            print(
                f"{m} case{i + 1}: {dt:.1f}s valid={valid} facts={len(facts)} keys={hit}/{len(keys)}"
            )
            for f in facts:
                print("   -", f)
        except Exception as e:
            print(m, f"case{i + 1} FAIL", e)
    try:
        post("/models/unload", {"model": m}, 60)
    except Exception:
        pass
print("Done")
