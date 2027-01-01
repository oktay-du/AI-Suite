"""Local AI Suite API server.

English is the source language for code, identifiers, schemas, MCP, CLI and
API. The server binds to localhost only and is not started automatically.
Runtime adapters enforce local operator policy, confirmation and GPU locks.
"""

import argparse
import hmac
import importlib.util
import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from suite_commands import validate
from suite_handlers import handlers

CORE_PATH = Path(__file__).resolve().parent / "suite-core.py"
spec = importlib.util.spec_from_file_location("suite_core", CORE_PATH)
core = importlib.util.module_from_spec(spec)
spec.loader.exec_module(core)

STATIC_ACTIONS = handlers(core, "api")


class Handler(BaseHTTPRequestHandler):
    server_version = f"LocalAISuiteAPI/{core.SUITE_VERSION}"

    def log_message(self, format, *args):
        return

    def send_json(self, status, payload):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path in {"/health", "/actions/health.static"}:
            self.send_json(
                200,
                core.result_envelope(
                    "health.static",
                    STATIC_ACTIONS["health.static"]({}),
                    interface="api",
                ),
            )
            return
        if self.path in {"/openapi.json", "/actions/openapi.read"}:
            self.send_json(200, core.load_openapi())
            return
        self.send_json(
            404,
            core.result_envelope(
                "api.not_found", error=ValueError("Unknown API route."), interface="api"
            ),
        )

    def do_POST(self):
        token = os.environ.get("SUITE_API_TOKEN", "")
        authorization = self.headers.get_all("Authorization", [])
        if (
            not token.strip()
            or len(authorization) != 1
            or not hmac.compare_digest(
                authorization[0].encode(), f"Bearer {token}".encode()
            )
        ):
            self.send_json(
                401,
                core.result_envelope(
                    "api.auth",
                    error=PermissionError("Missing or invalid local API token."),
                    interface="api",
                ),
            )
            return
        prefix = "/actions/"
        if not self.path.startswith(prefix):
            self.send_json(
                404,
                core.result_envelope(
                    "api.not_found",
                    error=ValueError("Unknown API route."),
                    interface="api",
                ),
            )
            return
        action_id = self.path[len(prefix) :].strip("/")
        try:
            length = int(self.headers.get("Content-Length") or 0)
            if not 0 <= length <= 1_000_000:
                raise ValueError("Invalid request body length.")
            raw = self.rfile.read(length) if length else b"{}"
            args = json.loads(raw.decode("utf-8") or "{}")
            if not isinstance(args, dict):
                raise ValueError("Request body must be a JSON object.")
            action = core.describe_action(action_id)
            if action_id not in STATIC_ACTIONS:
                if core.gpu_lock().get("active"):
                    core.require_gpu_unlocked(action_id)
                raise PermissionError(
                    "This action is registered but not executed by the local API yet. "
                    "Use the UI, CLI or MCP after runtime acceptance."
                )
            validate(action, args)
            result = STATIC_ACTIONS[action_id](args)
            core.audit_action(action_id, "ok", "api")
            self.send_json(
                200, core.result_envelope(action_id, result, interface="api")
            )
        except Exception as exc:
            status = (
                409
                if "GPU lock active" in str(exc) or isinstance(exc, PermissionError)
                else 400
            )
            core.audit_action(
                action_id, "blocked" if status == 409 else "error", "api", exc
            )
            self.send_json(
                status, core.result_envelope(action_id, error=exc, interface="api")
            )


def main():
    from suite_transport import report_runtime

    report_runtime("http")
    parser = argparse.ArgumentParser(description="Local AI Suite API (localhost only)")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=7863)
    args = parser.parse_args()
    if args.host not in {"127.0.0.1", "localhost", "::1"}:
        raise SystemExit("Refusing to bind the Local AI Suite API outside localhost.")
    if not 1024 <= args.port <= 65535 or args.port in {
        7860,
        7861,
        7862,
        8080,
        8082,
        8083,
        8091,
        8188,
        8191,
        8888,
        11434,
    }:
        parser.error("Select a separate non-reserved API port")
    server = ThreadingHTTPServer((args.host, args.port), Handler)
    print(f"Local AI Suite API listening on http://{args.host}:{args.port}")
    server.serve_forever()


if __name__ == "__main__":
    main()
