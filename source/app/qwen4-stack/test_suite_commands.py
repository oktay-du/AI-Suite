"""Cross-interface contract checks. No active model backend required."""

import json
import subprocess
import sys
import unittest
from pathlib import Path

import suite_cpu
import test_suite_interfaces
from suite_commands import Commands, nvunlock_bridge
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent


def invoke(*args, data=None):
    return subprocess.run(
        [sys.executable, "-B", str(ROOT / "suite.py"), *args],
        cwd=ROOT,
        text=True,
        encoding="utf8",
        capture_output=True,
        input=data,
        timeout=15,
    )


def tool(name, args):
    return {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "tools/call",
        "params": {"name": name, "arguments": args},
    }


def mcp_call(name, args):
    proc = invoke("--mcp", data=json.dumps(tool(name, args)) + "\n")
    proc.check_returncode()
    return json.loads(json.loads(proc.stdout)["result"]["content"][0]["text"])


class Contract(unittest.TestCase):
    setUp = test_suite_interfaces.Interfaces.setUp
    request = test_suite_interfaces.Interfaces.request

    def test_export(self):
        result = invoke("--contract")
        result.check_returncode()
        contract = json.loads(result.stdout)
        self.assertEqual(contract["contract_version"], "1.0")
        self.assertEqual(len(contract["actions"]), 103)
        for item in contract["actions"]:
            key = item["id"]
            self.assertEqual((item["mcp"], item["cli"]), (key, key))
            self.assertEqual(bool(item["http"]), key in self.api.STATIC_ACTIONS)

    def test_optional_tools_are_additive(self):
        external = {"name": "nvunlock__studio_status", "inputSchema": {"type": "object"}}
        with patch.object(nvunlock_bridge.MCP, "tools", return_value=[external]):
            tools = Commands(self.mcp).tools()
        self.assertEqual(len(tools), 104)
        self.assertEqual(tools[-1], external)
        self.assertEqual(len({row["name"] for row in tools}), 104)

    @patch.object(nvunlock_bridge.MCP, "tools", return_value=[])
    def test_contract_names(self, _optional):
        commands = Commands(self.mcp)
        rows = commands.tools()
        self.assertEqual(len(rows), 103)
        for row in rows:
            action = self.api.core.describe_action(row["name"])
            self.assertEqual(row["inputSchema"], action["input_schema"])
            for alias in (
                action["interfaces"]["cli"].split()[1],
                action["interfaces"]["mcp"],
            ):
                self.assertEqual(commands.aliases[alias], row["name"])
        self.assertTrue(set(self.api.STATIC_ACTIONS) <= commands.actions.keys())

    def test_common_responses(self):
        for key, args in [
            ("health.static", {}),
            ("settings.read", {}),
            ("actions.describe", {"id": "chat.ask"}),
            ("settings.update", {"changes": {"theme": "dark"}, "confirm": "false"}),
            ("actions.describe", {}),
        ]:
            proc = invoke(key, "--json", json.dumps(args))
            cli = json.loads(proc.stdout)
            mcp = mcp_call(key, args)
            _, api = self.request("/actions/" + key, args)
            for result, interface in [(cli, "cli"), (mcp, "mcp"), (api, "api")]:
                self.assertEqual(result["meta"]["interface"], interface)
                self.assertEqual(result["action"], key)
                for field in ("ok", "status", "action", "data", "error"):
                    self.assertEqual(result[field], cli[field])
            self.assertEqual(
                proc.returncode, {"ok": 0, "blocked": 3, "error": 2}[cli["status"]]
            )

    def test_recovery_and_aliases(self):
        proc = invoke("--cli", "action", "--text", "settings.read")
        self.assertEqual(json.loads(proc.stdout)["data"]["id"], "settings.read")
        msg = json.dumps(tool("settings_read", {}))
        proc = invoke("--mcp", data="{broken\n" + msg + "\n")
        bad, good = map(json.loads, proc.stdout.splitlines())
        self.assertEqual(bad["error"]["code"], -32700)
        self.assertEqual(
            json.loads(good["result"]["content"][0]["text"])["action"], "settings.read"
        )

    def test_no_implicit_gpu_fallback(self):
        self.assertEqual(suite_cpu.request_model(suite_cpu.CHAT, {}), "granite-1b")
        for model in ("qwen4-vision", "qwen3-reranker", "invented"):
            with self.assertRaises(ValueError):
                suite_cpu.request_model(suite_cpu.CHAT, {"model": model})

    def test_unknown_and_unconfirmed(self):
        self.assertEqual(invoke("program.start").returncode, 3)
        for key in ("unknown", "program.unknown"):
            proc = invoke(key)
            self.assertEqual(proc.returncode, 2)
            self.assertEqual(json.loads(proc.stdout)["status"], "error")

    def test_local_actions_across_transports(self):
        cli = invoke("--cli", "report")
        cli.check_returncode()
        for result in (
            json.loads(cli.stdout),
            mcp_call("daily_report", {}),
            self.request("/actions/report.daily", {})[1],
        ):
            self.assertEqual(result["action"], "report.daily")
            self.assertTrue(result["ok"])
            self.assertIn("counts", result["data"])
        for result in (
            json.loads(invoke("--cli", "chain", "--text", "color-check").stdout),
            mcp_call("run_chain", {"preset": "color-check"}),
            self.request("/actions/image.chain.run", {"preset": "color-check"})[1],
        ):
            self.assertEqual(result["status"], "blocked")
