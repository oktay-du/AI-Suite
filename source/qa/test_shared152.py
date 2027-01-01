"""Offline regression fixtures for measured profiles and the UI boundary."""

import hashlib
import json
import os
import sys
import tempfile
import unittest
import warnings
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1] / "app"
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "qwen4-stack")]
import runtime_select as runtime
import suite_neuralsplice as neural
import suite_qwen_tasks as tasks


class Shared(unittest.TestCase):
    def setUp(self):
        self.base = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.catalog = self.base / "verified.json"
        self.enterContext(patch.object(tasks, "VERIFIED_PATH", self.catalog))
        self.model = self.base / "main.gguf"
        self.model.touch()

    def entry(self, **args):
        return {
            "solo": True,
            "model": tasks.TEXT,
            "profile": {
                "device": "CUDA0",
                "ctx-size": "32768",
                "moe-cache-mib": "2560",
                "model": str(self.model),
                **args,
            },
        }

    def test_partial_and_recovery(self):
        missing = self.base / "dflash-Qwen4-35B-A3B-Q4_K_M.gguf"
        draft = self.entry(
            **{"spec-type": "draft-dflash2", "spec-draft-model": str(missing)}
        )
        entries = {
            "fast1": draft,
            "lookup": self.entry(**{"spec-type": "ngram-simple"}),
            "fast2": draft,
            "archive": self.entry(),
            "fast3": draft,
        }
        self.catalog.write_text(json.dumps({"schema": 1, "entries": entries}))
        original = self.catalog.read_bytes()
        with self.assertWarns(RuntimeWarning) as caught:
            result = tasks.load_verified_profiles()
        self.assertEqual(list(result), ["lookup", "archive"])
        self.assertEqual(len(caught.warnings), 3)
        self.assertNotIn(str(self.base), str(caught.warning))
        missing.touch()
        self.assertEqual(tasks.load_verified_profiles(), entries)
        self.assertEqual(self.catalog.read_bytes(), original)

    def test_per_entry_rejection(self):
        entries = {
            "bad": None,
            "no draft": self.entry(**{"spec-type": "draft-dflash2"}),
            "bad number": self.entry(**{"ctx-size": "?"}),
            "safe": self.entry(),
            "bad base": self.entry(model=str(self.base / "missing")),
            tasks.AUTO: self.entry(),
        }
        self.catalog.write_text(json.dumps({"schema": 1, "entries": entries}))
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            self.assertEqual(tasks.load_verified_profiles(), {"safe": entries["safe"]})
        self.assertEqual(len(caught), 5)

    def test_select_and_render_survivors(self):
        import importlib.util
        import re

        script = self.base / "suite_qwen_tasks.py"
        script.write_bytes(Path(tasks.__file__).read_bytes())
        spec = importlib.util.spec_from_file_location("fixture_tasks", script)
        catalog = self.base / "verified-qwen-task-profiles.json"
        with patch.object(
            tasks.modes.resources,
            "devices",
            return_value={"rtx": "CUDA0", "intel": "Vulkan1"},
        ):
            for mode in ("lu", "omp"):
                template = re.sub(
                    r"(?m)^([ \t]*(?:model|lora|mmproj|spec-draft-model)\s*=\s*).*$",
                    lambda m: m[1] + str(self.model),
                    tasks.profiles.template(mode),
                )
                baseline = tasks.profiles.parse(template)
                profile = baseline[tasks.TEXT]
                entries = {
                    name: self.entry(
                        **{**profile, "spec-type": "ngram-simple", "ctx-size": size}
                    )
                    for name, size in [("Lookup", "32000"), ("Archive", "64000")]
                }
                for i in range(3):
                    entries[f"missing{i}"] = self.entry(
                        **{
                            "spec-type": "draft-dflash2",
                            "spec-draft-model": str(self.base / "draft.gguf"),
                        }
                    )
                catalog.write_text(json.dumps({"schema": 1, "entries": entries}))
                loaded = importlib.util.module_from_spec(spec)
                with self.assertWarns(RuntimeWarning):
                    spec.loader.exec_module(loaded)
                self.assertEqual(list(loaded.VERIFIED), ["Lookup", "Archive"])
                self.assertTrue(
                    set(loaded.CHOICES).isdisjoint({"missing0", "missing1", "missing2"})
                )
                for label in loaded.VERIFIED:
                    self.assertEqual(
                        loaded.select(label, [{"content": "short"}]), label
                    )
                    result = tasks.profiles.parse(loaded.render(template, label))
                    self.assertEqual(
                        result[tasks.TEXT]["ctx-size"],
                        entries[label]["profile"]["ctx-size"],
                    )
                    self.assertEqual(
                        {k: v for k, v in result.items() if k != tasks.TEXT},
                        {k: v for k, v in baseline.items() if k != tasks.TEXT},
                    )

    def test_invalid_catalog(self):
        for raw in ("{", '{"schema":2,"entries":{}}', '{"schema":1,"entries":[]}'):
            self.catalog.write_text(raw)
            with self.assertWarns(RuntimeWarning):
                self.assertEqual(tasks.load_verified_profiles(), {})

    def test_layer_integrity(self):
        folder = self.base / "site"
        folder.mkdir()
        item = folder / "test.py"
        item.write_bytes(b"pass")
        lock = self.base / "lock"
        lock.write_text(
            json.dumps({item.name: hashlib.sha256(item.read_bytes()).hexdigest()})
        )
        digest = hashlib.sha256(lock.read_bytes()).hexdigest()

        def verify():
            runtime.verify_layer(folder, lock, digest)

        verify()
        item.write_bytes(b"changed")
        self.assertRaises(ValueError, verify)
        item.unlink()
        self.assertRaises(ValueError, verify)
        item.write_bytes(b"pass")
        extra = folder / "sitecustomize.py"
        extra.touch()
        self.assertRaises(ValueError, verify)
        extra.unlink()
        (folder / "gradio").mkdir()
        seed = folder / "gradio/hash_seed.txt"
        seed.write_bytes(b"a" * 32)
        verify()
        seed.write_bytes(b"z" * 32)
        self.assertRaises(ValueError, verify)
        seed.unlink()
        lock.write_bytes(b"{}")
        self.assertRaises(ValueError, verify)

    def test_no_catalog_execution(self):
        candidate = self.base / "python.exe"
        candidate.touch()
        self.catalog.write_text(
            json.dumps({"environments": [{"executable": str(candidate)}]})
        )
        safe = self.base / "bundled.exe"
        safe.touch()
        with (
            patch.dict(os.environ, SUITE_PYTHON="relative.exe"),
            patch.object(runtime, "BUNDLED", safe),
            patch.object(runtime.subprocess, "run") as run,
        ):
            run.return_value.returncode = 0
            if os.name == "nt":
                with self.assertRaisesRegex(SystemExit, "ROLE_DENIED"):
                    runtime.select()
                run.assert_not_called()
                os.environ.pop("SUITE_PYTHON")
            self.assertEqual(runtime.select(), safe)
            run.assert_called_once()
            self.assertEqual(run.call_args.args[0][0], str(safe))

    def test_neural_capabilities(self):
        for status, body, ok, enabled in (
            (302, b"{}", False, False),
            (200, b"x" * 262145, False, False),
            (
                200,
                b'{"data":[],"capabilities":{"layersplice":true,"tensorfold":1}}',
                True,
                True,
            ),
        ):
            with patch("http.client.HTTPConnection") as constructor:
                client = constructor.return_value
                response = client.getresponse.return_value
                response.status = status
                response.read.return_value = body
                result = neural.local_capabilities()
                constructor.assert_called_once_with("127.0.0.1", 18092, timeout=2)
                client.request.assert_called_once_with(
                    "GET", "/v1/models", headers={"Accept": "application/json"}
                )
                client.close.assert_called_once()
                self.assertEqual(
                    (result["ok"], result["layersplice"], result["tensorfold"]),
                    (ok, enabled, False),
                )
