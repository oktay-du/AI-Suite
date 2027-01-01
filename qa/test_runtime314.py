"""Synthetic interpreter inventory and worker isolation."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "app/scripts"))
sys.path.insert(0, str(ROOT / "app/qwen4-stack"))
import shared_runtime
from suite_transport import python_worker_environment


class Runtime(unittest.TestCase):
    def test_child(self):
        env = dict(
            os.environ,
            PYTHONPATH="poison-path",
            PYTHONHOME="bad",
            PYTHON_JIT="0",
            PythonStartup="trap",
        )
        clean = python_worker_environment(env)
        self.assertEqual(
            {k: v for k, v in clean.items() if k.upper().startswith("PYTHON")},
            {"PYTHON_JIT": "1"},
        )
        self.assertEqual(env["PYTHON_JIT"], "0")
        out = subprocess.check_output(
            [
                sys.executable,
                "-sP",
                "-B",
                "-c",
                "import sys; print(sys._jit.is_available(), sys._jit.is_enabled(), sys._is_gil_enabled(), sys.flags.safe_path, sys.flags.no_user_site, '' in sys.path)",
            ],
            env=clean,
            text=True,
        )
        self.assertEqual(out.strip(), "True True True True 1 False")

    def test_inventory(self):
        with tempfile.TemporaryDirectory() as d:
            catalog = Path(d) / "inventory.json"
            policy = Path(d) / "policy"
            check = shared_runtime.verify
            with self.assertRaisesRegex(ValueError, "NO_CATALOG"):
                check(catalog, policy)
            row = {"executable": sys.executable}
            catalog.write_text(json.dumps({"interpreters": [row, row]}))
            with self.assertRaisesRegex(ValueError, "NO_UNIQUE_ENV"):
                check(catalog, policy)
            catalog.write_text(json.dumps({"interpreters": [row]}))
            original = catalog.read_bytes()
            policy.write_text("gradio==1\nGradio==2")
            with (
                patch.object(sys, "base_prefix", d),
                self.assertRaisesRegex(ValueError, "INVALID_POLICY"),
            ):
                check(catalog, policy)
            policy.write_text(
                "gradio==1\npsutil==1\ncryptography==1\nnumpy==1\npillow==1"
            )
            with (
                patch.object(sys, "base_prefix", d),
                patch.object(
                    shared_runtime.importlib.metadata, "distributions", return_value=[]
                ),
                self.assertRaisesRegex(ValueError, "PACKAGE_MISMATCH"),
            ):
                check(catalog, policy)
            self.assertEqual(catalog.read_bytes(), original)
