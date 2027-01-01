"""Local model router: explicit model-to-runtime mapping and serialized GPU use."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "qwen4-stack"))
import gzip
import http.server
import json
import logging
import pathlib
import subprocess
import threading
import time
import urllib.error
import urllib.request

from suite_transport import local_open

ROOT = pathlib.Path(__file__).resolve().parent
CFG = json.loads((ROOT / "routes.json").read_text(encoding="utf-8"))
LOCK = threading.Lock()
ACTIVE = None
logging.basicConfig(
    filename=str(ROOT / "router.log"),
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
)
ALIASES = {}
for name, route in CFG["models"].items():
    for alias in [name] + route.get("aliases", []):
        ALIASES[alias.lower()] = (name, route)


def local_request(url, body=None):
    data = None if body is None else json.dumps(body).encode("utf-8")
    return local_open(
        urllib.request.Request(url, data, {"Content-Type": "application/json"}),
        timeout=300,
    )


def ready(route):
    try:
        path = "/health" if route["engine"] == "llamacpp" else "/v1/models"
        with local_open(route["base_url"] + path, timeout=2):
            return True
    except (OSError, urllib.error.URLError):
        return False


def ensure_backend(route):
    if ready(route):
        return
    if route["engine"] == "llamacpp":
        cmd = [
            (
                str(__import__("pathlib").Path.home())
                + "\\AppData\\Local\\Nvidia Corporation\\Personal AI Router\\engine-bin\\llamacpp\\llama-server.exe"
            ),
            "--host",
            "127.0.0.1",
            "--port",
            "8081",
            "--models-preset",
            r"C:\AI\config\pair-models.ini",
            "--models-max",
            "1",
            "--sleep-idle-seconds",
            "300",
        ]
    else:
        cmd = [
            (
                str(__import__("pathlib").Path.home())
                + "\\AppData\\Local\\Programs\\LM Studio\\LM Studio.exe"
            )
        ]
    info = subprocess.STARTUPINFO()
    info.dwFlags = subprocess.STARTF_USESHOWWINDOW
    info.wShowWindow = 0
    subprocess.Popen(
        cmd,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        startupinfo=info,
        creationflags=subprocess.CREATE_NO_WINDOW,
    )
    for _ in range(120):
        if ready(route):
            return
        time.sleep(0.5)
    raise RuntimeError(
        "The selected application did not become ready within 60 seconds."
    )


def inventory(url):
    try:
        with local_open(url, timeout=5) as f:
            return json.load(f)
    except urllib.error.HTTPError:
        raise
    except (OSError, urllib.error.URLError):
        return {}


def release_old(next_model):
    global ACTIVE
    if ACTIVE is not None and ACTIVE[0] == next_model:
        return
    # Also clear a model loaded directly in an application before the first routed request.
    target = CFG["models"][next_model]
    models = inventory("http://127.0.0.1:8081/models").get("data", [])
    for m in models:
        if m.get("status", {}).get("value") == "loaded" and not (
            target["engine"] == "llamacpp" and m["id"] == target["upstream_model"]
        ):
            with local_request(
                "http://127.0.0.1:8081/models/unload", {"model": m["id"]}
            ):
                pass
    models = inventory("http://127.0.0.1:1235/api/v1/models").get("models", [])
    for m in models:
        if target["engine"] == "lmstudio" and m.get("key") == target["upstream_model"]:
            continue
        for inst in m.get("loaded_instances", []):
            ident = (
                inst
                if isinstance(inst, str)
                else inst.get("id") or inst.get("instance_id") or inst.get("identifier")
            )
            if not ident:
                raise RuntimeError(
                    "Cannot identify an existing LM Studio instance for unloading."
                )
            with local_request(
                "http://127.0.0.1:1235/api/v1/models/unload", {"instance_id": ident}
            ):
                pass
    ACTIVE = None


class Handler(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt, *args):
        logging.info("%s %s", self.command, self.path.split("?")[0])

    def send_json(self, status, data):
        raw = json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode(
            "utf-8"
        )
        compressed = (
            "gzip" in self.headers.get("Accept-Encoding", "").lower()
            and len(raw) > 4096
        )
        if compressed:
            raw = gzip.compress(raw, compresslevel=1)
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        if compressed:
            self.send_header("Content-Encoding", "gzip")
            self.send_header("Vary", "Accept-Encoding")
        self.end_headers()
        for offset in range(0, len(raw), 65536):
            self.wfile.write(raw[offset : offset + 65536])
        self.wfile.flush()

    def do_GET(self):
        if self.path in ["/v1/models", "/models"]:
            self.send_json(
                200,
                {
                    "object": "list",
                    "data": [
                        {
                            "id": k,
                            "object": "model",
                            "owned_by": v["engine"],
                            "context_length": v["context"],
                            "max_output_tokens": v.get("output_limit"),
                            "capabilities": v["capabilities"],
                        }
                        for k, v in CFG["models"].items()
                    ],
                },
            )
        elif self.path == "/health":
            self.send_json(
                200,
                {
                    "status": "ok",
                    "service": "local-model-router",
                    "models": len(CFG["models"]),
                    "active_model": ACTIVE[0] if ACTIVE else None,
                },
            )
        else:
            self.send_json(
                404,
                {
                    "error": {
                        "message": "Use /v1/models, /v1/chat/completions, or /v1/embeddings."
                    }
                },
            )

    def do_POST(self):
        global ACTIVE
        if self.path not in ["/v1/chat/completions", "/v1/embeddings"]:
            self.send_json(404, {"error": {"message": "Unsupported endpoint"}})
            return
        try:
            n = int(self.headers.get("Content-Length", "0"))
            if n < 1 or n > 32 * 1024 * 1024:
                raise ValueError("Invalid request length")
            body = json.loads(self.rfile.read(n))
            requested = body.get("model", "")
            entry = ALIASES.get(str(requested).lower())
            if entry is None:
                self.send_json(
                    400,
                    {
                        "error": {
                            "message": "Unknown model; choose an ID returned by /v1/models."
                        }
                    },
                )
                return
            canonical, r = entry
            if (self.path.endswith("embeddings")) != ("embedding" in r["capabilities"]):
                self.send_json(
                    400, {"error": {"message": "Model does not support this endpoint."}}
                )
                return
            body["model"] = r["upstream_model"]
            if self.path.endswith("completions"):
                for k, v in r.get("sampling", {}).items():
                    body.setdefault(k, v)
                if "max_tokens" not in body and "max_completion_tokens" not in body:
                    body["max_tokens"] = r["output_limit"]
            with LOCK:
                ensure_backend(r)
                release_old(canonical)
                with local_request(r["base_url"] + self.path, body) as upstream:
                    ACTIVE = (canonical, r)
                    if body.get("stream"):
                        self.send_response(upstream.status)
                        self.send_header("Content-Type", "text/event-stream")
                        self.send_header("Cache-Control", "no-cache")
                        self.send_header("Connection", "close")
                        self.end_headers()
                        self.close_connection = True
                        for line in upstream:
                            if (
                                line.startswith(b"data: ")
                                and line.strip() != b"data: [DONE]"
                            ):
                                try:
                                    item = json.loads(line[6:])
                                    item["model"] = canonical
                                    line = (
                                        b"data: "
                                        + json.dumps(item, ensure_ascii=False).encode()
                                        + b"\n"
                                    )
                                except (ValueError, TypeError):
                                    pass
                            self.wfile.write(line)
                            self.wfile.flush()
                    else:
                        result = json.load(upstream)
                        result["model"] = canonical
                        self.send_json(upstream.status, result)
        except urllib.error.HTTPError as e:
            raw = e.read()
            try:
                detail = json.loads(raw)
            except Exception:
                detail = {"error": {"message": "Backend error", "status": e.code}}
            self.send_json(e.code, detail)
        except (BrokenPipeError, ConnectionResetError):
            logging.info("Client disconnected")
        except Exception as e:
            logging.error("%s: %s", type(e).__name__, str(e)[:300])
            self.send_json(
                503, {"error": {"message": str(e), "type": "local_router_error"}}
            )


if __name__ == "__main__":
    http.server.ThreadingHTTPServer(
        ("127.0.0.1", CFG.get("port", 8844)), Handler
    ).serve_forever()
