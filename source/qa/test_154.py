"""Offline role, capability and iGPU regression tests."""

import json
import sys
import unittest
from contextlib import nullcontext
from importlib.metadata import PackageNotFoundError
from pathlib import Path
from unittest.mock import patch, Mock

STACK = Path(__file__).resolve().parents[1] / "app/qwen4-stack"
sys.path.insert(0, str(STACK))
import suite_modes as modes
import suite_resources as resources
import suite_apps as apps


class Optional(unittest.TestCase):
    def test_metadata(self):
        def missing(name):
            raise PackageNotFoundError(name)

        with patch("importlib.metadata.version", side_effect=missing):
            for role in ("ai", "training"):
                result = apps.compute_profile(role)
                self.assertFalse(result["deviceTested"] or result["matches"])
                self.assertTrue(all(v is None for v in result["packages"].values()))

    def test_without_cuda(self):
        with self.assertRaisesRegex(RuntimeError, "CUDA"):
            resources.identify("Vulkan3: Intel Test (512 MiB)")

    def test_capability(self):
        status = json.loads((STACK / "suite-capabilities.json").read_bytes())["system"]
        self.assertEqual(status["availability"], "unverified")
        self.assertFalse(status["deviceTested"])
        self.assertNotRegex(
            json.dumps(status),
            r"(?i)([a-z]:\\|/home/|api.key|credential|token|password)",
        )
        self.assertEqual(
            status["profiles"]["ai"]["optionalTritonWindows"], "3.9.0.post30"
        )

    def test_igpu(self):
        primary = {"allow_intel": False, "model": modes.MAIN}
        rows = {
            k: {"status": {"value": v, "args": ["--device", d]}}
            for k, v, d in [
                (modes.MAIN, "loaded", "CUDA6"),
                ("granite-1b", "unloaded", "Vulkan4"),
            ]
        }
        for obj, key, result in [
            (modes, "current", "omp"),
            (modes, "dynamic_enabled", True),
            (modes, "choose", "granite-1b"),
            (modes, "guard", None),
            (modes, "registry", rows),
            (modes, "preflight_model", None),
            (modes, "intel_lane", nullcontext()),
            (resources, "active", primary),
            (resources, "devices", {"intel": "Vulkan4", "rtx": "CUDA6"}),
            (resources, "publish", None),
            (resources, "admission", nullcontext()),
        ]:
            self.enterContext(patch.object(obj, key, return_value=result))
        send = Mock(return_value="Intel")
        self.assertIs(modes.try_intel({}, send, "test", False), modes._NO_FALLBACK)
        send.assert_not_called()
        primary["allow_intel"] = True
        self.assertEqual(modes.try_intel({}, send, "test", False), "Intel")
        self.assertIs(modes.try_intel({}, send, "test", True), modes._NO_FALLBACK)
        send.assert_called_once_with({"model": "granite-1b"})
        self.assertEqual(modes.state(rows[modes.MAIN]), "loaded")
