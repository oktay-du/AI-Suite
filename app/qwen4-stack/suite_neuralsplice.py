"""Opt-in NeuralSplice HTTP adapter test against the managed local gateway."""

import json
import socket
import subprocess
import tempfile
import time
from pathlib import Path

import suite_modes as mo

ROOT = Path(__file__).resolve().parents[1]
RELEASE = ROOT / "repos/neuralsplice/windows-release"


def smoke():
    door = next(RELEASE.rglob("splice-engine-door.exe"), None)
    if not door:
        return {"ok": False, "error": "NeuralSplice Windows release missing"}
    if not mo.online(8091):
        return {"ok": False, "error": "Local orchestrator unavailable"}
    with socket.socket() as reserve:
        reserve.bind(("127.0.0.1", 0))
        port = reserve.getsockname()[1]
    with tempfile.TemporaryDirectory(prefix="astra-splice-") as temp:
        route = Path(temp) / "route.json"
        route.write_text(
            json.dumps(
                {
                    "engines": {
                        "jarvis": {
                            "url": "http://127.0.0.1:8091",
                            "model": "auto",
                            "aliases": ["jarvis"],
                        }
                    }
                }
            ),
            "utf8",
        )
        with (Path(temp) / "door.log").open("wb") as log:
            process = subprocess.Popen(
                [str(door), str(route), "127.0.0.1", str(port)],
                stdout=log,
                stderr=subprocess.STDOUT,
                creationflags=0x08000000,
            )
            try:
                for _ in range(50):
                    if mo.online(port):
                        break
                    if process.poll() is not None:
                        raise RuntimeError("NeuralSplice exited")
                    time.sleep(0.2)
                models = mo.fetch(port, "/v1/models", timeout=10)
                started = time.monotonic()
                response = mo.fetch(
                    port,
                    "/v1/chat/completions",
                    {
                        "model": "jarvis",
                        "temperature": 0,
                        "max_tokens": 16,
                        "messages": [
                            {
                                "role": "user",
                                "content": "Answer exactly with the digit 7.",
                            }
                        ],
                        "chat_template_kwargs": {"enable_thinking": False},
                    },
                    timeout=90,
                )
                answer = response["choices"][0]["message"]["content"]
                return {
                    "ok": answer.strip() == "7",
                    "answer": answer,
                    "seconds": round(time.monotonic() - started, 3),
                    "models": models,
                    "mode": "Managed HTTP forwarding",
                    "timings": response.get("timings"),
                }
            except (OSError, ValueError, RuntimeError, KeyError) as exc:
                return {"ok": False, "error": str(exc)[:240]}
            finally:
                # The adapter is our own transient child process, not the model router.
                if process.poll() is None:
                    process.terminate()
                process.wait(timeout=10)


if __name__ == "__main__":
    print(json.dumps(smoke(), ensure_ascii=False, indent=2))


def local_capabilities():
    """Only request public feature metadata from the fixed local listener."""
    import http.client

    result = {
        "ok": False,
        "endpoint": "http://127.0.0.1:18092/v1",
        "layersplice": False,
        "tensorfold": False,
    }
    client = http.client.HTTPConnection("127.0.0.1", 18092, timeout=2)
    try:
        client.request("GET", "/v1/models", headers={"Accept": "application/json"})
        response = client.getresponse()
        if response.status != 200:
            return result
        data = response.read(262145)
        if len(data) > 262144:
            return result
        doc = json.loads(data)
        if not isinstance(doc, dict) or not isinstance(doc.get("data"), list):
            return result
        result["ok"] = True
        features = doc.get("capabilities", {})
        if isinstance(features, dict):
            for name in ("layersplice", "tensorfold"):
                result[name] = features.get(name) is True
        return result
    except (OSError, ValueError, http.client.HTTPException):
        return result
    finally:
        client.close()
