"""Synthetic host and adapter acceptance. Never start a program or a model."""

import io
import json
import os
import unittest
from contextlib import nullcontext, redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic
from types import SimpleNamespace
from unittest.mock import Mock, patch

import orchestrator as gateway
import suite_astra as astra
import suite_batch as batch
import suite_commands as commands
import suite_modes as modes
import suite_profiles as profiles
import suite_resources as resources
from suite_review import Access, Review
from test_suite_interfaces import load

BASE = Path(__file__).resolve().parent
SMALL = "granite-1b"
GPU = {"intel": "Vulkan9", "rtx": "CUDA7"}


def row(device, status="loaded"):
    return {
        "status": {"value": status, "args": ["--device", device, "--port", "25000"]}
    }


class Control(unittest.TestCase):
    def test_cases(self):
        service = load("suite-mcp")
        app = commands.Commands(service)
        cases = json.loads((BASE / "suite-cases.json").read_bytes())
        contract = app.contract()
        for field in ("contract_version", "application"):
            self.assertEqual(contract[field], cases[field])
        with patch.object(app.core, "audit_action"):
            for case in cases["cases"]:
                replies = [
                    app.execute(case["action"], case["arguments"], channel)
                    for channel in ("cli", "mcp", "ui")
                ]
                for result in replies:
                    self.assertEqual(
                        result["status"], case["expect"]["status"], case["id"]
                    )
                    if result["ok"]:
                        self.assertEqual(
                            result["data"]["id"], case["expect"]["data_id"]
                        )
                    self.assertEqual(result.get("error"), replies[0].get("error"))

    def test_every_confirmation(self):
        actions = json.loads((BASE / "suite-actions.json").read_bytes())["actions"]
        protected = [
            a for a in actions if a["confirmation"].startswith("explicit_confirmation")
        ]
        self.assertGreater(len(protected), 0)
        for a in protected:
            for arg in (None, 1, "true", False):
                with self.assertRaises(PermissionError):
                    commands.validate(a, {"confirm": arg})

    def test_optional_components_are_explicit(self):
        service = load("suite-mcp")
        with (
            TemporaryDirectory() as temp,
            patch.object(service, "__file__", str(Path(temp) / "suite-mcp.py")),
            patch("subprocess.run") as spawn,
        ):
            self.assertEqual(
                service.availability("daily_report"), "unsupported_missing_script"
            )
            (Path(temp) / "suite_daily_report.py").touch()
            (Path(temp) / "archive-search.py").touch()
            with patch.dict(
                os.environ, SUITE_ARCHIVE_PYTHON=str(Path(temp) / "absent")
            ):
                self.assertEqual(service.availability("daily_report"), "registered")
                self.assertEqual(
                    service.availability("archive_search"), "unavailable_runtime"
                )
            with self.assertRaises(PermissionError):
                service.call(
                    "settings_update",
                    {"changes": {}, "confirm": True},
                    interface="model",
                )
            spawn.assert_not_called()

    def test_untrusted_origins(self):
        app = commands.Commands(load("suite-mcp"))
        with (
            patch.object(app.core, "audit_action"),
            patch.object(commands, "handlers") as handlers,
        ):
            for origin in ("archive", "file", "model"):
                answer = app.execute(
                    "settings.update", {"confirm": True, "changes": {}}, origin
                )
                self.assertEqual(answer["status"], "blocked")
            handlers.assert_not_called()


class Devices(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.object(resources, "devices", return_value=GPU))

    def test_queue_windows(self):
        for count in (5, 10):
            requests = [
                batch.Request({}, None, "synthetic", name, False, i)
                for i, name in enumerate(list(batch.MEASURED)[:count])
            ]
            initial = batch.choose_group(requests, 10000, 3, 20000)
            self.assertEqual(initial[0], requests[-1])
            self.assertLessEqual(sum(batch.gpu_cost(r.model) for r in initial), 10000)
            self.assertLessEqual(sum(batch.ram_cost(r.model) for r in initial), 20000)
            for n in (0, -1, float("nan"), float("inf"), "unknown"):
                self.assertFalse(batch.choose_group(requests, n, 3, 20000))
                self.assertFalse(batch.choose_group(requests, 10000, 3, n))
            self.assertEqual(
                len(batch.choose_group(requests * 2, 99999, 20, 99999)), count
            )

    def test_pending_primary_precedes_small(self):
        for count in (5, 10):
            jobs = [
                batch.Request({}, None, "demo", m, False, 3, arrived=0)
                for m in list(batch.MEASURED)[:count]
            ]
            events = []

            def run(group, previous, events=events):
                events.append("helpers")
                return [], False, True

            with (
                patch.object(batch, "_queue", jobs.copy()),
                patch.object(batch, "_worker"),
                patch.object(
                    batch, "primary_waiting", side_effect=[True] + [False] * 50
                ),
                patch.object(
                    batch.time,
                    "sleep",
                    side_effect=lambda _, events=events: events.append("primary"),
                ),
                patch.object(batch, "router_slots", return_value=5),
                patch.object(batch, "free_ram", return_value=45000),
                patch.object(batch, "total_vram", return_value=16000),
                patch.object(batch, "run_window", side_effect=run),
                patch.object(modes, "current", return_value="omp"),
                patch.object(modes, "serial", return_value=nullcontext()),
            ):
                batch.run_queue()
            self.assertEqual(events[:2], ["primary", "helpers"])

    def test_active_client_and_exclusive_bench(self):
        items = {modes.MAIN: row("CUDA7")}
        with (
            patch.object(modes.psutil, "net_connections", return_value=[]),
            patch.object(
                modes, "fetch", return_value=[{"is_processing": True}]
            ) as fetch,
        ):
            with self.assertRaises(modes.Busy):
                modes.safe_to_release(items, [modes.MAIN])
            self.assertEqual(fetch.call_count, 1)
            self.assertEqual(fetch.call_args.args[1], "/slots")

    def test_intel_helper(self):
        items = {modes.MAIN: row("CUDA7"), SMALL: row("Vulkan9")}
        with (
            patch.object(modes, "current", return_value="omp"),
            patch.object(modes, "dynamic_enabled", return_value=True),
            patch.object(modes, "guard"),
            patch.object(modes, "registry", return_value=items),
            patch.object(modes, "intel_lane", return_value=nullcontext()),
            patch.object(resources, "admission", return_value=nullcontext()),
            patch.object(
                resources,
                "active",
                return_value={"model": modes.MAIN, "allow_intel": True},
            ),
            patch.object(modes, "unload") as unload,
        ):
            for name, lu, allowed in (
                (SMALL, False, True),
                (modes.MAIN, False, False),
                (SMALL, True, False),
            ):
                result = modes.try_intel(
                    {"model": name}, lambda payload: payload, "demo", lu
                )
                self.assertEqual(result is not modes._NO_FALLBACK, allowed)
            unload.assert_not_called()

    def test_reservation_and_timeouts(self):
        for available in (float("nan"), 0, 0.1, 12):
            with (
                patch.object(modes, "guard"),
                patch.object(
                    modes, "registry", return_value={SMALL: row("CUDA7", "unloaded")}
                ),
                patch.object(modes, "free_cuda", return_value=available),
                patch.object(batch, "free_ram", return_value=45000),
                patch.object(modes, "fetch", side_effect=TimeoutError) as send,
            ):
                with self.assertRaises((modes.Busy, RuntimeError)):
                    batch.load_member(SMALL)
                self.assertEqual(send.call_count, int(available == 12))

    def test_lost_device(self):
        with (
            patch.object(resources, "devices", side_effect=RuntimeError("offline")),
            patch.object(modes, "fetch") as call,
            self.assertRaises(RuntimeError),
        ):
            modes.preflight_model(SMALL, {SMALL: row("CUDA7")})
        call.assert_not_called()

    def test_restore_only_if_previously_loaded(self):
        for warm in (True, False):
            items = {modes.MAIN: row("CUDA7", "loaded" if warm else "unloaded")}
            with (
                patch.object(modes, "registry", return_value=items),
                patch.object(modes, "policy"),
                patch.object(modes, "current", return_value="omp"),
                patch.object(modes, "keep_bot"),
                patch.object(modes, "prepare"),
                patch.object(modes, "unload"),
                patch.object(profiles, "ensure"),
                patch.object(modes, "main_requested", return_value=True),
                patch.object(modes, "warm_main") as restart,
                patch.object(modes, "permit_intel", return_value=nullcontext()),
                patch.object(modes, "route_device", return_value=("CUDA7", "test")),
                patch.object(modes, "dynamic_enabled", return_value=True),
            ):
                items[SMALL] = row("Vulkan9")
                modes.primary_chat({"model": SMALL}, lambda _: {}, "test", False, None)
                self.assertEqual(restart.call_count, int(warm))

    def test_templates_and_benchmark_separation(self):
        for mode in ("omp", "lu"):
            rows = profiles.parse(profiles.template(mode))
            self.assertEqual(len(rows), 14)
            self.assertTrue(all(v["load-on-startup"] == "false" for v in rows.values()))
            self.assertIn(modes.PIN, rows)
            self.assertNotIn("demo-bench", rows)
            with self.assertRaises(modes.Busy):
                modes.preflight_model("demo-bench", {"demo-bench": row("CUDA7")})


class Gateway(unittest.TestCase):
    def request(self, path, body=None):
        h = object.__new__(gateway.H)
        h.path = path
        h.server = SimpleNamespace()
        h.connection = object()
        h.reply = Mock()
        data = json.dumps(body).encode()
        h.rfile = io.BytesIO(data)
        h.headers = {"Content-Length": str(len(data))}
        h.send_model = Mock()
        if body is None:
            h.do_GET()
        else:
            h.do_POST()
        return h

    def test_managed_routes_and_inert_import(self):
        import ast
        import base64

        with patch("urllib.request.urlopen") as network:
            load("asr")
            network.assert_not_called()
        for p in (
            BASE / "asr.py",
            BASE.parent / "AI-Suite-Original-7861.py",
            BASE.parent / "AI-Suite-WebUI.py",
        ):
            self.assertNotIn("8080/v1/chat/completions", p.read_text("utf8"))
        path = BASE.parent / "AI-Suite-WebUI.py"
        tree = ast.parse(path.read_bytes())
        function = next(
            n
            for n in tree.body
            if isinstance(n, ast.FunctionDef) and n.name == "original_understand"
        )
        target = "http://127.0.0.1:8091/v1/chat/completions"
        http = Mock(side_effect=TimeoutError)
        env = {
            "modes": modes,
            "Path": Path,
            "_base64": base64,
            "ORCHESTRATOR_URL": target,
            "_http_json": http,
        }
        # Import only this pure adapter, never the legacy launcher.
        with (
            patch.object(
                modes, "chat", side_effect=lambda req, send, *a, **kw: send(req)
            ),
            TemporaryDirectory() as folder,
        ):
            example = Path(folder) / "sample.png"
            example.write_bytes(b"fixture")
            import types

            code = compile(
                ast.Module(body=[function], type_ignores=[]), str(path), "exec"
            )
            adapter = types.FunctionType(
                next(
                    item for item in code.co_consts if isinstance(item, types.CodeType)
                ),
                env,
            )
            self.assertIn("failed", adapter(example, "sample"))
            http.assert_called_once()
            self.assertEqual(http.call_args.args[0], target)

    def test_transport(self):
        with (
            patch.object(modes, "chat", return_value={"ok": True}) as managed,
            patch.object(astra, "dispatch", return_value={"ok": True}) as review,
            patch.object(modes, "resource_status", return_value={"ok": True}),
        ):
            self.request("/resources")
            managed.assert_not_called()
            self.assertEqual(
                self.request("/v1/responses", {}).reply.call_args.args[0], 501
            )
            self.request(gateway.CHAT, {"model": SMALL})
            self.request(gateway.ASTRA, {"ticket": "demo"})
            self.assertEqual((managed.call_count, review.call_count), (1, 1))
            self.assertEqual(
                self.request("/v1/embeddings", {"model": SMALL}).reply.call_args.args[
                    0
                ],
                400,
            )
            self.assertEqual(managed.call_count, 1)

    def test_timeout_and_cancel_are_not_replayed(self):
        for outcome in ("timeout", "cancel"):
            ticket = "a" * 32
            packet = {"ticket": ticket, "messages": []}
            with (
                patch.object(astra, "_recent", {}),
                patch.object(astra, "Job") as job,
                patch.object(astra.support, "record"),
            ):

                def run(_, outcome=outcome, ticket=ticket):
                    if outcome == "timeout":
                        raise TimeoutError("offline")
                    self.assertTrue(astra.cancel(ticket)["cancelled"])
                    self.assertFalse(job.call_args.args[1]())
                    return {"report": {"notes": []}}

                job.return_value.run.side_effect = run
                if outcome == "timeout":
                    with self.assertRaises(TimeoutError):
                        astra.dispatch(packet, Mock(), lambda: True)
                else:
                    astra.dispatch(packet, Mock(), lambda: True)
                self.assertFalse(astra.cancel(ticket)["cancelled"])
                with self.assertRaises(modes.Busy):
                    astra.dispatch(packet, Mock(), lambda: True)
                job.return_value.run.assert_called_once()
                self.assertEqual(packet["ticket"], ticket)

    def test_legacy_service_port_is_reserved(self):
        import runpy

        launcher = runpy.run_path(str(BASE.parent / "Start-AI-Suite.py"))
        import argparse

        for value in ("7861", "8080", "8091"):
            with self.assertRaises(argparse.ArgumentTypeError):
                launcher["api_port"](value)

    def test_disconnected_stream(self):
        h = object.__new__(gateway.H)
        h.send_response = h.send_header = h.end_headers = Mock()
        h.wfile = Mock()
        h.wfile.write.side_effect = BrokenPipeError
        stream = iter([b"a", b"b"])
        with self.assertRaises(BrokenPipeError):
            h.forward_stream(stream)
        self.assertEqual(next(stream), b"b")

    def test_switch_invalidates_batch_route(self):
        job = {
            "lane": "batch-demo",
            "model": SMALL,
            "device": "CUDA7",
            "worker_port": 25000,
        }
        with (
            patch.object(resources, "active", return_value={"batch_models": [SMALL]}),
            patch.object(resources, "devices", return_value=GPU),
        ):
            self.assertEqual(modes.inference_port({"model": SMALL}, job), 25000)
            with self.assertRaises(modes.Busy):
                modes.inference_port({"model": modes.MAIN}, job)


class Memory(unittest.TestCase):
    def setUp(self):
        self.folder = Path(self.enterContext(TemporaryDirectory()))
        self.enterContext(
            patch.dict(
                os.environ,
                OBSIDIAN_VAULT=str(self.folder),
                ARCHIVE_SEARCH_MOCK="1",
                SUITE_ARCHIVE_INDEX=str(self.folder / "index"),
            )
        )
        self.lib = load("archive-search")
        self.enterContext(redirect_stdout(io.StringIO()))
        self.enterContext(patch.object(astra, "_archive_cache", {}))
        self.review = Review(self.folder, "demo", self.lib.build)
        self.writer = self.grant("suggest")
        self.reader = self.grant("read")
        self.owner = self.grant("review")

    def grant(self, role, project="demo", life=30):
        return self.review.issue(
            Access(
                "reader-app" if role == "read" else "suite",
                project,
                role,
                monotonic() + life,
            )
        )

    def test_correction_and_cache(self):
        with patch.object(
            astra.mo,
            "fetch",
            return_value={"results": [{"index": 0, "relevance_score": 1}]},
        ):
            for word in ("CopperMoon", "GreenComet"):
                note = (word + " sample station data. ") * 6
                self.review.suggest(self.writer, "station", note)
                if word == "CopperMoon":
                    self.assertFalse(self.lib.scan_files())
                with self.assertRaises(PermissionError):
                    self.review.approve(self.owner, "station", note, confirm=False)
                self.review.approve(self.owner, "station", note, confirm=True)
                self.assertEqual(self.review.read(self.reader, "station"), note)
                found, _ = astra.archive("station")
                self.assertIn(word, found)
            self.assertNotIn("CopperMoon", found)
            self.assertEqual(len(astra._archive_cache), 1)

    def test_access_scope(self):
        for key in (
            self.writer,
            self.grant("read", "other"),
            self.grant("read", life=-1),
            object(),
        ):
            with self.assertRaises(PermissionError):
                self.review.read(key, "station")
        with self.assertRaises(ValueError):
            self.review.read(self.reader, "../station")

    def test_deleted_and_changed_sources(self):
        text = "Synthetic note. " * 10
        self.review.suggest(self.writer, "sample", text)
        self.review.approve(self.owner, "sample", text, confirm=True)
        p = self.review.note("sample")
        p.write_text("Changed " * 50)
        with patch.object(astra.mo, "fetch") as send, self.assertRaises(ValueError):
            astra.archive("sample")
        send.assert_not_called()
        p.unlink()
        with self.assertRaises(SystemExit):
            self.lib.build()
        self.assertFalse((self.lib.INDEX / "chunks.jsonl").read_bytes())
        self.assertFalse((self.lib.INDEX / "vectors.npy").exists())

    def test_external_link_and_pending_file(self):
        pending = self.folder / "Knowledge/03-proposals/item.md"
        pending.parent.mkdir(parents=True)
        pending.write_text("Unapproved " * 20)
        self.assertFalse(self.lib.scan_files())
        link = self.folder / "Memory"
        try:
            link.symlink_to(pending.parent, target_is_directory=True)
        except OSError:
            self.skipTest("Creating links unavailable")
        self.assertFalse(self.lib.scan_files())
