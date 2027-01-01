#!/usr/bin/env python3
"""Two-mode LFM3 router for Hindsight.

Retain and routing/tool-selection requests run with thinking off.
Final Reflect, mental-model edits, and consolidation changes run with
thinking on, detected from the JSON schema Hindsight sends.
Only stdlib is used. Request/response content is never logged.
"""

import json
import threading
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from suite_transport import local_open

HOST = "127.0.0.1"
PORT = 18891
UPSTREAM = "http://127.0.0.1:8080"
MODEL = "lfm3-hindsight"
LOCK = threading.Lock()


def schema_properties(body):
    try:
        schema = body["response_format"]["json_schema"]["schema"]
        props = schema.get("properties", {})
        return set(props.keys()) if isinstance(props, dict) else set()
    except Exception:
        return set()


def thinking_enabled(body):
    props = schema_properties(body)
    if {"markdown", "answer_found"}.issubset(props):
        return True
    if {"facts", "deletes"}.issubset(props):
        return True
    return False


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt, *args):
        pass

    def send_json(self, code, obj):
        data = json.dumps(obj).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path in ("/health", "/v1/health"):
            self.send_json(
                200,
                {"status": "healthy", "router": "lfm3-two-mode", "upstream": UPSTREAM},
            )
            return
        self.proxy(None)

    def do_POST(self):
        length = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(length) if length else b"{}"
        try:
            body = json.loads(raw.decode("utf-8"))
        except Exception:
            self.send_json(400, {"error": "invalid json"})
            return
        if self.path.rstrip("/").endswith("/chat/completions"):
            body["model"] = MODEL
            kwargs = body.get("chat_template_kwargs")
            if not isinstance(kwargs, dict):
                kwargs = {}
            kwargs["enable_thinking"] = thinking_enabled(body)
            body["chat_template_kwargs"] = kwargs
        self.proxy(json.dumps(body).encode("utf-8"))

    def proxy(self, data):
        url = UPSTREAM + self.path
        headers = {"Content-Type": "application/json"}
        auth = self.headers.get("Authorization")
        if auth:
            headers["Authorization"] = auth
        req = urllib.request.Request(
            url, data=data, headers=headers, method=self.command
        )
        # LFM3 has one slot; queue requests instead of parallel contention.
        with LOCK:
            try:
                with local_open(req, timeout=600) as resp:
                    payload = resp.read()
                    self.send_response(resp.status)
                    self.send_header(
                        "Content-Type",
                        resp.headers.get("Content-Type", "application/json"),
                    )
                    self.send_header("Content-Length", str(len(payload)))
                    self.end_headers()
                    self.wfile.write(payload)
            except urllib.error.HTTPError as e:
                payload = e.read()
                self.send_response(e.code)
                self.send_header(
                    "Content-Type", e.headers.get("Content-Type", "application/json")
                )
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)
            except Exception as e:
                self.send_json(
                    502, {"error": f"upstream unavailable: {type(e).__name__}"}
                )


if __name__ == "__main__":
    ThreadingHTTPServer((HOST, PORT), Handler).serve_forever()
