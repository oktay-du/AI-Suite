"""Offline behavior of the real schedulers with synthetic backends."""

import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "app/qwen4-stack"))
import suite_apps as apps
import suite_batch as batch
import suite_cpu as cpu
import suite_modes as modes
import suite_resources as resources


class Scheduler(unittest.TestCase):
    def setUp(self):
        self.home = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.object(modes, "LOCK", self.home / "lock"))
        self.enterContext(patch.object(resources, "JOB", self.home / "data/job.json"))
        for key in ("HISTORY", "BATCH_HISTORY"):
            self.enterContext(patch.object(resources, key, self.home / key))

    def test_ten_jobs(self):
        # 1 Qwen, 2-6 helpers (one cancelled), 7 memory rejection, 8 vision, 9 LU, 10 training.
        events = []
        results = {}
        names = [
            modes.MAIN,
            "granite-1b",
            "lfm25-1.2b-heretic",
            "qwen3-embedding",
            "qwen3-reranker",
            "qwen35-2b-abl",
            "qwen35-4b-abl",
            "qwen35-0.8b-vision-heretic",
        ]
        rows = {
            n: dict(
                status=dict(
                    value="unloaded",
                    args=["--device", "CUDA6", "--port", str(14000 + i)],
                )
            )
            for i, n in enumerate(names)
        }

        def fetch(port, path, body=None, timeout=0):
            if path == "/slots":
                return [{"is_processing": False}]
            if body is None:
                raise AssertionError("Missing simulated backend payload")
            name = body["model"]
            if path == "/models/load":
                self.assertEqual(modes.state(rows[name]), "unloaded")
                rows[name]["status"]["value"] = "loaded"
                events.append(("load", name))
            else:
                self.assertEqual(path, "/models/unload")
                self.assertEqual(modes.state(rows[name]), "loaded")
                rows[name]["status"]["value"] = "unloaded"
                events.append(("ack", name))
            return {"success": True}

        def send(packet):
            self.assertEqual(modes.state(rows[packet["model"]]), "loaded")
            return {"id": packet["id"]}

        for key, ret in {
            "registry": rows,
            "current": "omp",
            "guard": None,
            "policy": None,
            "keep_bot": None,
            "free_cuda": 20,
        }.items():
            self.enterContext(patch.object(modes, key, return_value=ret))
        self.enterContext(patch.object(modes, "fetch", side_effect=fetch))
        self.enterContext(
            patch.object(modes.psutil, "net_connections", return_value=[])
        )
        self.enterContext(
            patch.object(
                resources, "devices", return_value={"rtx": "CUDA6", "intel": "Vulkan4"}
            )
        )
        self.enterContext(patch.object(batch.profiles, "ensure"))
        self.enterContext(patch.object(batch, "router_slots", return_value=4))
        self.enterContext(patch.object(batch, "free_ram", return_value=32000))

        def req(i):
            return batch.Request(
                {"model": names[i - 1], "id": i}, send, "test", names[i - 1], False, i
            )

        helpers = [req(i) for i in (2, 3, 4, 5, 6, 8)]
        helpers[0].arrived -= 60
        helpers[4].alive = lambda: False
        selected = batch.choose_group(helpers, 12000, 3, 26000)
        self.assertEqual([r.body["id"] for r in selected], [2, 8, 5])
        self.assertEqual(batch.choose_group([req(7)], 250, 3, 300), [])
        results[7] = "denied"
        fetch(8080, "/models/load", {"model": modes.MAIN})
        saved = ("approved", 1)
        events.append(("saved", modes.MAIN))
        for group in (selected, [r for r in helpers if r not in selected]):
            with modes.serial():
                retry, _, _ = batch.run_window(group)
                self.assertFalse(retry)
            for r in group:
                self.assertTrue(r.done.is_set())
                if r.body["id"] == 6:
                    self.assertIsInstance(r.error, modes.Busy)
                    results[6] = "cancelled"
                else:
                    self.assertIsNone(r.error)
                    results[r.body["id"]] = r.result["id"]
            self.assertEqual(modes.residents(rows), [])
        self.assertEqual(
            events[:3],
            [("load", modes.MAIN), ("saved", modes.MAIN), ("ack", modes.MAIN)],
        )
        self.assertNotIn(("load", names[5]), events)
        self.assertNotIn(("load", names[6]), events)
        self.assertFalse(modes.main_requested())
        with batch.primary_demand(modes.MAIN), modes.serial():
            self.assertTrue(modes.main_requested())
            fetch(8080, "/models/load", {"model": modes.MAIN})
            self.assertEqual(saved, ("approved", 1))
            results[1] = saved[1]
            modes.unload([modes.MAIN])
        for i, kind in [(9, "LU"), (10, "training")]:
            with modes.exclusive(kind):
                with self.assertRaises(modes.Busy), modes.serial(timeout=0):
                    self.fail("double allocation")
                results[i] = i
        self.assertEqual(
            results,
            {
                i: ("denied" if i == 7 else "cancelled" if i == 6 else i)
                for i in range(1, 11)
            },
        )
        self.assertFalse(
            resources.batch_jobs() or modes.residents(rows) or resources.active()
        )
        self.assertEqual(events[-1], ("ack", modes.MAIN))

    def test_worker_revision_idle_and_error(self):
        runtime = cpu.CpuRuntime(self.home)
        runtime._active = True
        runtime.exe.parent.mkdir()
        runtime.exe.touch()
        m = cpu.CHATS[0]
        file = self.home / cpu.MODELS[m][0]
        file.touch()
        children = []

        def start(name):
            child = Mock()
            child.poll.return_value = None
            children.append(child)
            runtime.workers[name] = (child, 12345)

        def stop(child):
            child.poll.return_value = 0

        with (
            patch.object(runtime, "_start", side_effect=start),
            patch.object(cpu, "stop_child", side_effect=stop),
            patch("psutil.virtual_memory", return_value=Mock(available=3 * 1024**3)),
        ):
            for user in ("one", "one", "two"):
                with runtime.checkout(m, {"user": user}):
                    pass
            self.assertEqual(len(children), 2)
            file.write_text("revision")
            with runtime.checkout(m, {"user": "two"}):
                pass
            self.assertEqual(len(children), 3)
            runtime._expire(runtime._leases[m][1] + 61)
            self.assertFalse(runtime.workers)
            with self.assertRaises(ValueError), runtime.checkout(m, {}):
                raise ValueError("cancel")
            self.assertFalse(runtime.workers or runtime._leases)
            self.assertTrue(all(c.poll() == 0 for c in children))

    def test_node_policy(self):
        workflow = {"1": {"class_type": "RMBG SAM3"}}
        with self.assertRaisesRegex(RuntimeError, "torch.jit.script"):
            apps.require_nodes(workflow, {}, False)
        apps.require_nodes(workflow, {"RMBG SAM3": {}}, False)
        script = self.home / "main.py"
        status = {
            "gil": True,
            "nvidia": True,
            "tritonImport": "3.9.0",
            "platform": "win32",
            "triton-windows": "3.9.0.post30",
            "kitchenImport": True,
            "available": True,
        }
        self.assertEqual(apps.comfy_options(script, status, {}), [])
        (self.home / "comfy").mkdir()
        (self.home / "comfy/cli_args.py").write_text(
            "--enable-triton-backend --disable-triton-backend"
        )
        self.assertEqual(
            apps.comfy_options(script, status, {}), ["--enable-triton-backend"]
        )
        self.assertEqual(
            apps.comfy_options(script, status, {"SUITE_COMFY_TRITON": "off"}),
            ["--disable-triton-backend"],
        )
        self.assertEqual(apps.comfy_options(script, dict(status, nvidia=False), {}), [])

    def test_bridge_scope(self):
        python = Path(sys.executable)
        original = {"PYTHONPATH": "untrusted"}
        with patch.object(
            apps.subprocess,
            "run",
            return_value=Mock(stdout='{"vapoursynth":true,"gil":true}'),
        ):
            cmd, env = apps.comfy_launch(
                [str(python), str(self.home / "main.py")], original
            )
        self.assertEqual(env["DLSS5_PYTHON"], str(python))
        self.assertNotIn("PYTHONPATH", env)
        self.assertEqual(env["PYTHON_JIT"], "1")
        self.assertNotIn("DLSS5_PYTHON", original)
        self.assertNotIn("--enable-triton-backend", cmd)

    def test_checkpoint_stopped(self):
        alive = Mock(return_value=True)
        with (
            patch.object(modes, "current", return_value="omp"),
            batch.primary_turn(modes.MAIN, alive) as checkpoint,
        ):
            alive.return_value = False
            with self.assertRaises(modes.Busy):
                checkpoint()
        self.assertFalse(resources.active())

    def test_archive_blocks(self):
        import numpy as np
        import suite_astra

        data = np.zeros((4099, 2), dtype="float32")
        data[4098, 0] = 3
        data[2048, 0] = 2
        ranked = suite_astra.best_vectors(data, np.array([1.0, 0.0]))
        self.assertEqual(ranked, [4098, 2048, *range(10)])
        data[0, 1] = float("nan")
        with self.assertRaises(ValueError):
            suite_astra.best_vectors(data, np.array([1.0, 0.0]))

    def test_no_unrequested_restore(self):
        with (
            patch.object(modes, "warm_main") as warm,
            patch.object(modes.threading, "Thread") as new,
        ):
            modes.schedule_omp_restore()
            new.assert_not_called()
            warm.assert_not_called()

    def test_identity(self):
        initial = resources.context_key("m", 1, {}, "d", "u")
        for k in (
            "adapter",
            "chat_template",
            "vision",
            "n_ctx",
            "user",
            "profile",
            "session_id",
        ):
            self.assertNotEqual(
                initial, resources.context_key("m", 1, {k: 1}, "d", "u")
            )

    def test_http_boundaries(self):
        import threading

        import suite_loopback as loop

        with (
            patch.object(loop, "_session", threading.local()),
            patch.object(loop.http.client, "HTTPConnection") as connect,
        ):
            one, two = Mock(), Mock()
            connect.side_effect = [one, two]
            for c in (one, two):
                r = c.getresponse.return_value
                r.will_close = False
                r.status = 200
                r.read.return_value = b'{"ok":true}'
            for token in ("first", "first", "second"):
                self.assertEqual(
                    loop.request("gateway", "/status", token=token), {"ok": True}
                )
            self.assertEqual(connect.call_count, 2)
            one.close.assert_called_once()
            self.assertEqual(one.request.call_count, 2)
            self.assertEqual(two.request.call_count, 1)

    def test_failure_releases_waiter(self):
        r = batch.Request({}, None, "test", "granite-1b", False, 3, arrived=0)
        with (
            patch.object(batch, "_queue", [r]),
            patch.object(batch, "_worker"),
            patch.object(batch, "primary_waiting", return_value=False),
            patch.object(batch, "free_ram", return_value=30000),
            patch.object(batch, "total_vram", return_value=12000),
            patch.object(batch, "router_slots", return_value=4),
            patch.object(modes, "current", return_value="omp"),
            patch.object(modes, "registry", side_effect=OSError("backend unavailable")),
        ):
            batch.run_queue()
            self.assertTrue(r.done.is_set())
            self.assertIsInstance(r.error, OSError)
            self.assertFalse(resources.active())
