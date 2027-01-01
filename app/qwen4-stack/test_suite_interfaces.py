"""Exercise HTTP and MCP with isolated settings and an ephemeral loopback port."""

import http.client
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

BASE = Path(__file__).resolve().parent


def load(stem):
    spec = importlib.util.spec_from_file_location(stem, BASE / (stem + ".py"))
    module = importlib.util.module_from_spec(spec)
    sys.modules[stem] = module
    spec.loader.exec_module(module)
    return module


class Interfaces(unittest.TestCase):
    def setUp(self):
        self.folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        for name in (
            "suite-settings.json",
            "suite-actions.json",
            "suite-openapi.json",
            "program-registry.json",
        ):
            source = "suite-settings.example.json" if name == "suite-settings.json" else name
            shutil.copyfile(BASE / source, self.folder / name)
        self.settings = self.folder / "suite-settings.json"
        self.lock = self.folder / "gpu-lock.json"
        self.enterContext(
            patch.dict(
                os.environ,
                SUITE_STACK_DIR=str(self.folder),
                SUITE_API_TOKEN="test-token",
            )
        )
        self.api = load("suite-api")
        self.mcp = load("suite-mcp")
        self.server = self.enterContext(
            self.api.ThreadingHTTPServer(("127.0.0.1", 0), self.api.Handler)
        )
        thread = threading.Thread(
            target=self.server.serve_forever, args=(0.02,), daemon=True
        )
        thread.start()
        self.addCleanup(thread.join, 2)
        self.addCleanup(self.server.shutdown)

    def request(self, path, payload=None, *, token=True, headers=None):
        conn = http.client.HTTPConnection(*self.server.server_address, timeout=4)
        auth = {"Authorization": "Bearer test-token"} if token else {}
        try:
            data = None if payload is None else json.dumps(payload).encode()
            conn.request(
                "GET" if data is None else "POST",
                path,
                data,
                {**auth, **(headers or {})},
            )
            response = conn.getresponse()
            return response.status, json.load(response)
        finally:
            conn.close()

    def test_health_and_contract(self):
        status, result = self.request("/health")
        self.assertEqual(status, 200)
        self.assertTrue(result["ok"] and result["data"]["registry_exists"])
        status, result = self.request("/openapi.json")
        self.assertEqual((status, result["openapi"]), (200, "3.1.0"))
        for key in self.api.STATIC_ACTIONS:
            self.assertIn("post", result["paths"]["/actions/" + key])
            self.assertEqual(
                result["paths"]["/actions/" + key]["post"]["security"],
                [{"localBearer": []}],
            )
            self.assertEqual(key, self.api.core.describe_action(key)["id"])

    def test_unconfigured_token_denies_actions(self):
        for value in ("", "   "):
            with patch.dict(os.environ, SUITE_API_TOKEN=value):
                for token in (True, False):
                    self.assertEqual(
                        self.request("/actions/tags.catalog", {}, token=token)[0], 401
                    )
                self.assertEqual(self.request("/health")[0], 200)

    def test_tags(self):
        status, result = self.request(
            "/actions/tags.build", {"tags": ["wet sheets", "flash"]}
        )
        self.assertEqual(
            (status, result["data"]["chain_candidates"]), (200, ["ebony-m8"])
        )
        status, catalog = self.request("/actions/tags.catalog", {})
        self.assertEqual(status, 200)
        self.assertGreaterEqual(len(catalog["data"]), 102)
        self.assertEqual(catalog["data"], self.mcp.call("tags_catalog", {}))

    def test_blocked_and_unauthorized(self):
        self.assertEqual(self.request("/actions/tags.catalog", {}, token=False)[0], 401)
        self.lock.write_text('{"active":true}')
        self.assertEqual(self.request("/actions/chat.ask", {"prompt": "test"})[0], 409)
        self.assertEqual(self.request("/actions/comfy.free", {})[0], 409)
        self.assertEqual(self.request("/actions/tags.catalog", [1])[0], 400)
        for length in ("-1", "1000001", "invalid"):
            self.assertEqual(
                self.request(
                    "/actions/tags.catalog", {}, headers={"Content-Length": length}
                )[0],
                400,
            )

    def test_confirmation(self):
        original = self.settings.read_bytes()
        for bad in (None, False, "false", "true", 1, [], {"ok": True}):
            with self.subTest(value=bad):
                body = {"confirm": bad, "changes": {"theme": "dark"}}
                self.assertEqual(self.request("/actions/settings.update", body)[0], 409)
                with self.assertRaises(PermissionError):
                    self.mcp.call("settings_update", body)
                self.assertEqual(self.settings.read_bytes(), original)
        self.assertEqual(
            self.request(
                "/actions/settings.update",
                {"confirm": True, "changes": {"theme": "dark"}},
            )[0],
            200,
        )
        self.assertEqual(self.mcp.call("settings_read", {})["theme"], "dark")

    def test_concurrent_updates(self):
        updates = {
            "density": "compact",
            "ui_language": "tr",
            "theme": "dark",
            "font_scale": 1.2,
        }

        def change(item):
            return self.request(
                "/actions/settings.update", {"changes": dict([item]), "confirm": True}
            )[0]

        with ThreadPoolExecutor(max_workers=4) as pool:
            self.assertEqual(list(pool.map(change, updates.items())), [200] * 4)
        data = json.loads(self.settings.read_bytes())
        self.assertEqual({k: data[k] for k in updates}, updates)
        self.assertEqual(
            self.request(
                "/actions/settings.update",
                {"changes": {"font_scale": True}, "confirm": True},
            )[0],
            400,
        )

    def test_automation_requires_boolean(self):
        body = {"category": "archive", "confirm": "false"}
        self.assertEqual(self.request("/actions/automation.enqueue", body)[0], 409)
        with self.assertRaises(PermissionError):
            self.mcp.call("automation_enqueue", body)
        self.assertFalse(any(self.folder.glob("*queue*")))

    def test_broken_settings_are_preserved(self):
        for content in ("{broken", "[]", "null"):
            self.settings.write_text(content, encoding="utf-8")
            self.assertEqual(
                self.request(
                    "/actions/settings.update",
                    {"confirm": True, "changes": {"theme": "dark"}},
                )[0],
                400,
            )
            self.assertEqual(self.settings.read_text(encoding="utf-8"), content)

    def test_lock_and_no_worker_calls(self):
        self.assertFalse(self.mcp.gpu_lock()["active"])
        with patch("urllib.request.urlopen") as send, patch("subprocess.run") as launch:
            for text in (
                '{"active":true}',
                '{"locked":true}',
                '{"active":false,"locked":true}',
                '{"active":"false"}',
                "{broken",
                "null",
                "{}",
            ):
                self.lock.write_text(text, encoding="utf-8")
                self.assertTrue(
                    self.request("/health")[1]["data"]["gpu_lock"]["active"]
                )
                with self.assertRaises(RuntimeError):
                    self.mcp.call("chat", {"prompt": "test"})
                with self.assertRaises(RuntimeError):
                    self.mcp.call("archive_search", {"query": "test"})
            send.assert_not_called()
            launch.assert_not_called()
        self.lock.write_text('{"active":false}', encoding="utf-8-sig")
        self.assertFalse(self.api.core.gpu_lock()["active"])

    def test_protocol_and_audit(self):
        calls = [
            ("initialize", {}),
            ("tools/list", {}),
            (
                "tools/call",
                {
                    "name": "settings_update",
                    "arguments": {
                        "changes": {"theme": "do-not-log"},
                        "confirm": "false",
                    },
                },
            ),
            ("tools/call", {"name": "settings_read", "arguments": {}}),
        ]
        data = "".join(
            json.dumps(dict(jsonrpc="2.0", id=i, method=m, params=p)) + "\n"
            for i, (m, p) in enumerate(calls)
        )
        proc = subprocess.run(
            [sys.executable, "-B", str(BASE / "suite-mcp.py")],
            input=data,
            text=True,
            capture_output=True,
            timeout=10,
            check=True,
        )
        rows = [json.loads(line) for line in proc.stdout.splitlines()]
        self.assertEqual([row["id"] for row in rows], list(range(4)))
        tools = [tool["name"] for tool in rows[1]["result"]["tools"]]
        self.assertEqual(len(tools), len(set(tools)))
        self.assertTrue(rows[2]["result"]["isError"])
        self.assertTrue(json.loads(rows[3]["result"]["content"][0]["text"])["ok"])
        self.assertNotIn(
            "do-not-log", (self.folder / "suite-audit.jsonl").read_text(encoding="utf8")
        )


if __name__ == "__main__":
    unittest.main()
