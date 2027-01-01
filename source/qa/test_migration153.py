"""Schema 0 data must survive SharedSetup and still be used by the runtime."""

import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

STACK = Path(__file__).resolve().parents[1] / "app/qwen4-stack"
sys.path.insert(0, str(STACK))
import suite_guard as guard
import suite_modes as modes


class Migration(unittest.TestCase):
    def setUp(self):
        self.path = (
            Path(self.enterContext(tempfile.TemporaryDirectory())) / "Ä Test.json"
        )
        self.enterContext(patch.object(modes, "SETTINGS", self.path))
        self.legacy = {
            "schema": 0,
            "qwen4": {"idle_seconds": 92},
            "routing": {
                "mode_switch_policy": "automatic",
                "dynamic_devices": False,
                "executable": "never.exe",
            },
            "local-only": "Ö",
        }
        self.modules = []
        for name in ("suite-core", "suite-mcp"):
            spec = importlib.util.spec_from_file_location(name, STACK / (name + ".py"))
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            module.SETTINGS_PATH = self.path
            self.modules.append(module)

    def test_consumers_preserve_file(self):
        raw = json.dumps(self.legacy, ensure_ascii=False, indent=2).encode("utf-8-sig")
        self.path.write_bytes(raw)
        self.assertEqual(modes.qwen4_idle_seconds(), 92)
        self.assertTrue(modes.automatic())
        self.assertFalse(modes.dynamic_enabled())
        for module in self.modules:
            settings = module.load_settings()
            self.assertEqual(settings["qwen4_idle_seconds"], 92)
            self.assertEqual(settings["mode_switch_policy"], "automatic")
            self.assertIs(settings["dynamic_devices"], False)
            self.assertEqual(settings["local-only"], "Ö")
            self.assertNotIn("executable", settings)
        self.assertEqual(self.path.read_bytes(), raw)

    def test_current_wins_after_edit(self):
        cfg = {
            **self.legacy,
            "qwen4_idle_seconds": 33,
            "mode_switch_policy": "manual",
            "dynamic_devices": True,
        }
        self.path.write_text(json.dumps(cfg))
        self.assertEqual(modes.qwen4_idle_seconds(), 33)
        self.assertFalse(modes.automatic())
        self.assertTrue(modes.dynamic_enabled())
        self.assertEqual(guard.runtime_settings(cfg), cfg)

    def test_missing_schema_and_unsupported_schema(self):
        self.legacy.pop("schema")
        self.assertEqual(guard.runtime_settings(self.legacy)["qwen4_idle_seconds"], 92)
        for schema in (1, 2, False, "0", None):
            cfg = {**self.legacy, "schema": schema}
            self.assertEqual(guard.runtime_settings(cfg), cfg)

    def test_invalid_legacy_values(self):
        for section, key, values in (
            ("qwen4", "idle_seconds", (0, -1, True, "92", None)),
            ("routing", "mode_switch_policy", ("auto", False, ["manual"])),
            ("routing", "dynamic_devices", ("false", 1, None)),
        ):
            for value in values:
                with (
                    self.subTest(section=section, key=key, value=value),
                    self.assertRaises(ValueError),
                ):
                    guard.runtime_settings({"schema": 0, section: {key: value}})
