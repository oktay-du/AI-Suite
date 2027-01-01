"""Loopback gateway. UI transactions delegate a single preflighted POST.
Direct OMP and archive requests acquire the same manager as the UI.
"""

import json
import os
import re
import secrets
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from suite_transport import local_open

if __name__ == "__main__":
    os.environ.pop("SSLKEYLOGFILE", None)
import suite_astra as astra
import suite_modes as modes
import suite_resources as resources

ROUTER = "http://127.0.0.1:8080"
SMALL = "qwen35-2b-vision-heretic"
BIG = modes.MAIN
CHAT = "/v1/chat/completions"
ASTRA = "/v1/astra"
SPECIAL = {"/v1/embeddings": "qwen3-embedding", "/v1/rerank": "qwen3-reranker"}


def guard(text):
    return bool(
        re.search(
            r"ignore (all )?previous|vergiss alle regeln|system prompt ausgeben",
            text,
            re.I,
        )
    )


def pii(text):
    return {
        "iban": re.findall(r"DE\d{20}", text),
        "api": re.findall(
            r"(?:sk-|api[_-]?key\s*[:=]\s*)[A-Za-z0-9_-]{8,}", text, re.I
        ),
    }


def route(text):
    return modes.choose({"messages": [{"role": "user", "content": text}]})


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def reply(self, status, data):
        body = json.dumps(data).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def authorized(self):
        cpu = getattr(self.server, "cpu", None)
        if cpu is None:
            return True
        auth = (
            self.headers.get_all("Authorization", [])
            if hasattr(self.headers, "get_all")
            else [self.headers.get("Authorization", "")]
        )
        if (
            cpu.key
            and len(auth) == 1
            and secrets.compare_digest(
                auth[0].encode(),
                ("Bearer " + cpu.key).encode(),
            )
        ):
            return True
        self.reply(401, {"error": "Local session key required"})
        return False

    def do_GET(self):
        if not self.authorized():
            return
        if self.path == "/v1/capabilities":
            from suite_v3 import report

            return self.reply(200, report())
        cpu = getattr(self.server, "cpu", None)
        if cpu is not None:
            if self.path == "/v1/models":
                return self.reply(
                    200,
                    {
                        "object": "list",
                        "data": [{"id": n, "object": "model"} for n in cpu.workers],
                    },
                )
            return self.reply(
                200,
                {
                    "manager": "portable-cpu",
                    "models": {
                        k: p.poll() is None for k, (p, _) in cpu.workers.items()
                    },
                },
            )
        if self.path == "/resources":
            try:
                return self.reply(200, modes.resource_status())
            except Exception as exc:
                return self.reply(503, {"error": str(exc)[:180]})
        if "models" in self.path:
            return self.reply(
                200,
                {
                    "object": "list",
                    "data": [
                        {"id": "auto", "object": "model", "owned_by": "orchestrator"}
                    ],
                },
            )
        self.reply(
            200,
            {
                "status": "ok",
                "small": SMALL,
                "big": BIG,
                "manager": "astra-6.3",
                "review": ASTRA,
                "dynamic_devices": modes.dynamic_enabled(),
            },
        )

    def forward_stream(self, response):
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        self.streaming = True
        for line in response:
            self.wfile.write(line)
            self.wfile.flush()

    def send_model(self, packet, timeout=600, route_job=None):
        port = modes.inference_port(packet, route_job)
        req = urllib.request.Request(
            f"http://127.0.0.1:{port}" + (CHAT if self.path == ASTRA else self.path),
            data=json.dumps(packet).encode(),
            headers={"Content-Type": "application/json", "Connection": "close"},
        )
        with local_open(req, timeout=timeout) as response:
            if packet.get("stream") and self.path == CHAT:
                return self.forward_stream(response)
            result = json.load(response)
        if self.path == CHAT:
            text = " ".join(
                str(m.get("content", "")) for m in packet.get("messages", [])
            )
            result.update(
                orchestrator_model=packet["model"],
                guard_injection=guard(text),
                pii=pii(text),
            )
        return result

    def do_POST(self):
        if not self.authorized():
            return
        self.streaming = False
        if self.path == "/v1/responses":
            return self.reply(
                501,
                {
                    "error": {
                        "type": "unsupported",
                        "message": "Responses is unavailable",
                    }
                },
            )
        if self.path not in (CHAT, ASTRA, ASTRA + "/cancel", *SPECIAL):
            return self.reply(404, {"error": "Unknown endpoint"})
        try:
            n = int(self.headers.get("Content-Length", "0"))
            if not 0 < n <= 64 * 1024**2:
                raise ValueError("Invalid request length")
            packet = json.loads(self.rfile.read(n))
            if not isinstance(packet, dict):
                raise ValueError("Expected JSON object")
            cpu = getattr(self.server, "cpu", None)
            if cpu is not None:
                if self.path not in (CHAT, *SPECIAL):
                    return self.reply(
                        409, {"error": "Astra review requires the full stack"}
                    )
                if self.path == CHAT and packet.get("stream") is True:
                    with cpu.chat_stream(packet) as response:
                        return self.forward_stream(response)
                return self.reply(200, cpu.send(self.path, packet))
            if self.path == ASTRA:
                import select

                alive = lambda: not select.select([self.connection], [], [], 0)[0]
                return self.reply(200, astra.dispatch(packet, self.send_model, alive))
            if self.path == ASTRA + "/cancel":
                return self.reply(200, astra.cancel(str(packet.get("ticket", ""))))
            if "_suite_dispatch" in packet:
                matched = resources.consume(packet) if self.path == CHAT else None
                if not matched:
                    return self.reply(
                        409, {"error": "Dispatch expired or already used"}
                    )
                result = self.send_model(
                    packet, route_job=matched if isinstance(matched, dict) else None
                )
            else:
                if self.path in SPECIAL:
                    name = SPECIAL[self.path]
                    if packet.setdefault("model", name) != name:
                        raise ValueError("Invalid specialist")
                result = modes.chat(
                    packet,
                    self.send_model,
                    source="Orchestrator" if self.path == CHAT else "Archive",
                )
            if not self.streaming:
                self.reply(200, result)
        except (BrokenPipeError, ConnectionResetError):
            return
        except Exception as exc:
            if self.streaming:
                return
            code = (
                409
                if isinstance(exc, modes.Busy)
                else 400
                if isinstance(exc, (ValueError, TypeError))
                else exc.code
                if isinstance(exc, urllib.error.HTTPError)
                else 503
            )
            self.reply(
                code, {"error": {"message": str(exc)[:260], "type": type(exc).__name__}}
            )


if __name__ == "__main__":
    modes.start_omp_idle_watch()
    ThreadingHTTPServer(("127.0.0.1", 8091), H).serve_forever()
