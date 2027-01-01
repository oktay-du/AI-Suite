"""Check that legacy tools never shadow current Suite actions."""

import io
import json
import os
import runpy
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import Mock, patch

STACK = Path(os.environ["QA_BASE"]) / "app/qwen4-stack"
sys.path.insert(0, str(STACK))
import suite_operations as ops


class Helpers(unittest.TestCase):
    def test_unrelated_scripts_never_run(self):
        with tempfile.TemporaryDirectory() as folder:
            tmp = Path(folder)
            core = Mock(AUDIT_PATH=tmp / "no-audit.jsonl")
            core.describe_action.return_value = {
                "input_schema": {"type": "object", "properties": {}}
            }
            for name in ["daily-report.py", "classify-loras.py"]:
                (tmp / name).write_text("raise AssertionError('foreign script')\n")
            for tool in ["daily_report", "classify_loras"]:
                self.assertEqual(
                    ops.availability(tool, tmp), "unsupported_missing_script"
                )
                active = ops.SCRIPTS[tool]
                self.assertTrue(active.startswith("suite_"))
                (tmp / active).write_bytes((STACK / active).read_bytes())
            with (
                patch.object(ops, "HERE", tmp),
                patch.dict(os.environ, SUITE_LORA_DIR=str(tmp)),
            ):
                for surface in ["cli", "mcp", "ui", "api"]:
                    self.assertEqual(
                        ops.run(core, "lora.classify", {}, surface),
                        {"files": [], "skipped": 0},
                    )
                    self.assertFalse(
                        ops.run(core, "report.daily", {}, surface)["audit_present"]
                    )
                self.assertEqual(core.require_gpu_unlocked.call_count, 8)

    def test_compatibility_scripts(self):
        with (
            tempfile.TemporaryDirectory() as temp,
            patch.dict(os.environ, SUITE_LORA_DIR=temp),
        ):
            for name in ["daily-report.py", "classify-loras.py"]:
                with redirect_stdout(io.StringIO()) as buffer:
                    runpy.run_path(str(STACK / name), run_name="__main__")
                result = json.loads(buffer.getvalue())
                if name == "daily-report.py":
                    self.assertFalse(result["audit_present"])
                else:
                    self.assertEqual(result, {"files": [], "skipped": 0})

    def test_daily_log_limits_privacy_and_time_zones(self):
        from datetime import date

        entry = runpy.run_path(str(STACK / "daily-report.py"))
        with tempfile.TemporaryDirectory() as tmp:
            log = Path(tmp) / "audit"
            rows = [
                b'{"timestamp":"2025-01-02T00:00:00+01:00","status":"blocked","content":"PRIVATE"}',
                b'{"timestamp":"2025-01-02T02:00:00+01:00","status":"error"}',
                b'{"timestamp":"2025-01-01T01:00:00","status":"ok"}',
                b"x" * 131072,
                b'{"timestamp":"2025-01-01T00:00:00Z","status":"custom"}',
            ]
            original = b"\n".join(rows)
            log.write_bytes(original)
            self.assertEqual(
                entry["report"](log, date(2025, 1, 1)),
                {
                    "date_utc": "2025-01-01",
                    "counts": {"ok": 0, "error": 0, "blocked": 1, "other": 1},
                    "malformed": 2,
                    "audit_present": True,
                },
            )
            link = Path(tmp) / "link"
            link.symlink_to(log)
            with self.assertRaises(PermissionError):
                entry["report"](link)
            self.assertEqual(log.read_bytes(), original)

    def test_header_limits_and_symlinks(self):
        entry = runpy.run_path(str(STACK / "classify-loras.py"))
        with patch.dict(os.environ, SUITE_LORA_DIR="relative"):
            with self.assertRaises(PermissionError):
                entry["classify"]()
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.dict(os.environ, SUITE_LORA_DIR=tmp),
        ):
            base = Path(tmp)
            values = {
                "empty": {"tensor": {"data_offsets": [0, 1]}},
                "unknown": {"lora_x": {"data_offsets": [0, 1]}},
                "bad-meta": {"__metadata__": []},
                "overflow": {"lora_x": {"data_offsets": [0, 2]}},
                "bool": {"lora_x": {"data_offsets": [False, 1]}},
                "xl": {"lora_te2_x": {"data_offsets": [0, 1]}},
            }
            for name, obj in values.items():
                raw = json.dumps(obj).encode()
                (base / (name + ".safetensors")).write_bytes(
                    len(raw).to_bytes(8, "little") + raw + b"x"
                )
            (base / "link.safetensors").symlink_to(base / "xl.safetensors")
            self.assertEqual(
                entry["classify"](),
                {
                    "files": [
                        {"file": name + ".safetensors", "family": family}
                        for name, family in [
                            ("empty", "not_lora"),
                            ("unknown", "unknown"),
                            ("xl", "sdxl"),
                        ]
                    ],
                    "skipped": 4,
                },
            )

    def test_managed_entrypoints(self):
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.dict(os.environ, SUITE_LORA_DIR=tmp),
        ):
            for name in ("suite_daily_report.py", "suite_lora_classifier.py"):
                with redirect_stdout(io.StringIO()) as buffer:
                    runpy.run_path(str(STACK / name), run_name="__main__")
                result = json.loads(buffer.getvalue())
                if name == "suite_daily_report.py":
                    self.assertEqual(
                        result["counts"], dict(ok=0, blocked=0, error=0, other=0)
                    )
                else:
                    self.assertEqual(result, dict(files=[], skipped=0))
