"""Model-free coverage for scheduling, locks, benchmark setup and archive indexing."""

import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

import suite_batch as batch
import suite_bench as bench
import suite_modes as modes
import suite_resources as resources
from test_suite_interfaces import load


class Stability(unittest.TestCase):
    def setUp(self):
        self.folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        for module, keys in [
            (modes, ("LOCK", "INTEL_LOCK")),
            (resources, ("JOB", "HISTORY", "INTEL_JOB", "INTEL_HISTORY")),
        ]:
            for key in keys:
                self.enterContext(
                    patch.object(module, key, self.folder / getattr(module, key).name)
                )

    def test_devices_are_selected_by_identity(self):
        raw = "CUDA2: NVIDIA RTX 4060 (8192 MiB)\nVulkan3: Intel UHD (8192 MiB)"
        pins = {"rtx": "NVIDIA RTX 4060", "intel": "Intel UHD"}
        self.assertEqual(resources.identify(raw, pins)["rtx"], "CUDA2")
        self.assertEqual(
            resources.identify(raw.replace("4060", "3090"))["rtx"], "CUDA2"
        )
        for bad in (
            raw.replace("4060", "3090"),
            raw.replace("Vulkan", "CUDA"),
            raw + "\n" + raw,
        ):
            with self.assertRaises(RuntimeError):
                resources.identify(bad, pins)

    def test_contention_and_release(self):
        for gate, path in (
            (modes.serial, modes.LOCK),
            (modes.intel_lane, modes.INTEL_LOCK),
        ):
            with path.open("a+b") as owner:
                modes._file_lock(owner)
                with self.assertRaises(modes.Busy), gate(timeout=0):
                    self.fail("Second handle acquired an occupied lock")
            with self.assertRaisesRegex(RuntimeError, "test failure"), gate(timeout=0):
                raise RuntimeError("test failure")
            with gate(timeout=0):
                pass
        self.assertFalse(resources.JOB.exists())
        self.assertEqual(
            json.loads(resources.HISTORY.read_text().splitlines()[0])["error"],
            "RuntimeError",
        )

    def test_dispatch_once(self):
        packet = {"model": "granite-1b", "text": "test"}
        with modes.serial(timeout=0):
            resources.publish(model=packet["model"])
            with resources.delegate(packet) as request:
                self.assertIsNone(resources.consume(dict(request, text="different")))
                self.assertEqual(
                    resources.consume(dict(request))["model"], packet["model"]
                )
                self.assertIsNone(resources.consume(dict(request)))
        self.assertFalse(list(self.folder.glob("dispatch-*")))

    def test_memory_and_priority(self):
        self.enterContext(
            patch.object(batch, "free_ram", return_value=batch.RAM_RESERVE + 10000)
        )

        def request(name, priority):
            return batch.Request({}, None, "test", name, False, priority)

        first = request("granite-1b", 9)
        other = request("lfm25-1.2b-heretic", 1)
        pending = [request(first.model, 0), other, first]
        self.assertEqual(batch.choose_group(pending, 10000, 1), [first])
        self.assertEqual(batch.choose_group(pending, 10000, 3), [first, other])
        self.assertEqual(batch.choose_group(pending, 10000, 3, ram_budget=0), [])
        self.assertEqual(
            batch.choose_group(pending, batch.gpu_cost(first.model) - 1, 2), [other]
        )

    def test_catalog_is_optional(self):
        catalog = self.folder / "bench-only.json"
        with patch.object(bench, "CONFIG", catalog):
            self.assertEqual(bench.selection()[:2], ([], None))
            for broken in ["[", "{}", "null", '{"manual_only":false}']:
                catalog.write_text(broken, encoding="utf8")
                self.assertEqual(bench.selection()[:2], ([], None))
            catalog.write_text(
                json.dumps(
                    dict(
                        manual_only=True,
                        presets=[],
                        combos=[],
                        extra_baselines=["sample"],
                    )
                )
            )
            self.assertEqual(
                bench.selection()[:2], (["sample::baseline"], "sample::baseline")
            )

    def test_benchmark_variants(self):
        name = "granite-1b"
        data = dict(
            presets=[
                {"id": name + "::" + v}
                for v in ("baseline", "mtp_balanced", "moe_cache_fit")
            ],
            combos=[[name]],
            extra_baselines=[],
            variants={"baseline": {}, "mtp_balanced": {}, "moe_cache_fit": {}},
            profiles={"omp": {name: {"device": "Vulkan1", "ctx-size": "4096"}}},
        )
        before = json.dumps(data)
        with patch.object(
            resources, "devices", return_value={"intel": "Vulkan3", "rtx": "CUDA2"}
        ):
            for option in (
                "*",
                "all",
                name + "::mtp_balanced",
                name + "::moe_cache_fit",
            ):
                with self.assertRaises(ValueError):
                    bench.resolve(data, option, "omp")
            self.assertEqual(
                bench.resolve(data, bench.choices(data)[-1], "omp")[0][1]["device"],
                "Vulkan3",
            )
            with self.assertRaises(ValueError):
                bench.resolve(data, bench.choices(data)[-1], "lu")
        self.assertEqual(json.dumps(data), before)

    def test_archive_incremental(self):
        with patch.dict(
            os.environ, OBSIDIAN_VAULT=str(self.folder), ARCHIVE_SEARCH_MOCK="1"
        ):
            archive = load("archive-search")
            archive.INDEX = self.folder / "test-index"
            for subdir in ("Apps", "14-credentials"):
                path = self.folder / "Knowledge" / subdir / "note.md"
                path.parent.mkdir(parents=True)
                path.write_text("Example for local retrieval. " * 10, encoding="utf8")
            with (
                redirect_stdout(io.StringIO()),
                patch("urllib.request.urlopen") as network,
            ):
                archive.build()
                with patch.object(
                    archive,
                    "embed",
                    side_effect=AssertionError("Re-embedding unchanged data"),
                ):
                    archive.build()
                network.assert_not_called()
            files = json.loads((archive.INDEX / "files.json").read_text())
            self.assertEqual(list(files), [str(self.folder / "Knowledge/Apps/note.md")])
            self.assertGreater(archive.lexical_scores([["a"], ["b"]], ["a"])[0], 0)


class OfflineUpdateGuards(unittest.TestCase):
    def test_missing_vision_does_not_reset_idle(self):
        main = {"status": {"value": "loaded", "args": ["--port", "1234"]}}
        self.assertEqual(modes.idle_models({modes.MAIN: main}), [modes.MAIN])
        self.assertEqual(modes.idle_models({"other": main}), [])
        self.assertEqual(
            len(modes.idle_models({modes.MAIN: main, "qwen4-vision": main})), 2
        )

    def test_ambiguous_or_unknown_gpu_memory(self):
        for raw in ("", "-1", "8120\n452", "N/A"):
            with self.assertRaises(modes.Busy):
                modes.single_gpu_mib(raw)
        self.assertEqual(modes.single_gpu_mib("48\n"), 48)

    def test_ambiguous_adapters(self):
        raw = "Vulkan9: Intel Demo (1 MiB)\nCUDA3: NVIDIA Demo (2 MiB)\nCUDA6: NVIDIA Demo (2 MiB)"
        with self.assertRaises(RuntimeError):
            resources.identify(raw, {"intel": "Intel Demo", "rtx": "NVIDIA Demo"})

    def test_batch_release_timed_out(self):
        req = batch.Request({}, None, "test", "granite-1b", False, 1)
        for method, result in (
            ("registry", {}),
            ("policy", None),
            ("unload", None),
            ("keep_bot", None),
            ("free_cuda", 10),
            ("current", "omp"),
        ):
            self.enterContext(patch.object(modes, method, return_value=result))
        self.enterContext(patch.object(batch.profiles, "ensure"))
        self.enterContext(patch.object(resources, "publish"))
        self.enterContext(
            patch.object(resources, "devices", return_value={"rtx": "CUDA7"})
        )
        self.enterContext(patch.object(batch, "router_slots", return_value=4))
        self.enterContext(patch.object(batch, "free_ram", return_value=24000))
        self.enterContext(patch.object(batch, "load_member", return_value=1234))
        self.enterContext(patch.object(batch, "primary_waiting", return_value=False))
        self.enterContext(
            patch.object(modes, "safe_to_release", side_effect=modes.Busy("pending"))
        )
        self.enterContext(patch.object(batch.time, "sleep"))
        self.enterContext(
            patch.object(batch.time, "monotonic", side_effect=iter(range(0, 10000, 31)))
        )

        def complete(req, names, port, gate, results):
            results[req] = ({"ok": True}, None)

        self.enterContext(patch.object(batch, "execute_member", side_effect=complete))
        retry, restore, _ = batch.run_window([req])
        self.assertFalse(retry or restore)
        self.assertIsInstance(req.error, modes.Busy)
        self.assertIn("Unverified release", str(req.error))
        self.assertTrue(req.done.is_set())
        self.assertIsNone(req.result)


if __name__ == "__main__":
    unittest.main()
