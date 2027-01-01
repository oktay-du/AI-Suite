import base64
import json
import pathlib
import sys
import urllib.request

from suite_transport import local_open


# Usage: asr.py audio.wav [lang]  -> transcript via qwen3-asr router model
def main():
    path = pathlib.Path(sys.argv[1])
    lang = sys.argv[2] if len(sys.argv) > 2 else "auto"
    b64 = base64.b64encode(path.read_bytes()).decode()
    body = {
        "model": "qwen3-asr",
        "messages": [
            {
                "role": "user",
                "content": [
                    {
                        "type": "text",
                        "text": f"Transcribe this audio exactly. Language: {lang}.",
                    },
                    {
                        "type": "input_audio",
                        "input_audio": {"data": b64, "format": path.suffix.lstrip(".")},
                    },
                ],
            }
        ],
        "temperature": 0.1,
        "max_tokens": 2048,
    }
    req = urllib.request.Request(
        "http://127.0.0.1:8091/v1/chat/completions",
        data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json"},
    )
    with local_open(req, timeout=600) as r:
        print(json.load(r)["choices"][0]["message"]["content"])


if __name__ == "__main__":
    main()
