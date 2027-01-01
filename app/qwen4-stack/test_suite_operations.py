"""Test local adapters with isolated, synthetic data and no worker or model."""

import hashlib
import json
import os
import sys
from contextlib import nullcontext
from datetime import UTC, datetime
from unittest import TestCase
from unittest.mock import Mock, patch

import suite_commands
import suite_modes
import suite_operations as ops
import test_suite_interfaces


class Operations(TestCase):
    setUp = test_suite_interfaces.Interfaces.setUp
    request = test_suite_interfaces.Interfaces.request

    def app(self):
        return suite_commands.Commands(self.mcp)

    def control(self):
        self.enterContext(
            patch.dict(
                os.environ,
                SUITE_LOCAL_CONTROL="1",
                SUITE_CHAIN_GIB="4",
                SUITE_TRAINING_GIB="6",
            )
        )
        self.enterContext(
            patch.object(suite_modes, "serial", return_value=nullcontext())
        )
        self.enterContext(patch.object(suite_modes, "guard"))
        self.enterContext(patch.object(suite_modes, "free_cuda", return_value=7))
        self.enterContext(patch.object(ops, "RUNTIME", self.folder))

    def test_routes_and_lock(self):
        app = self.app()
        self.lock.write_text('{"active":true}')
        args = {
            "archive.search": dict(query="x"),
            "image.chain.run": dict(preset="color-check"),
            "character.train": dict(name="x", images=[]),
            "program.start": dict(program_id="comfyui"),
            "program.stop": dict(program_id="comfyui"),
        }
        with (
            patch.object(ops.apps, "request") as remote,
            patch("subprocess.run") as child,
        ):
            for key, alias in ops.TOOLS.items():
                fields = args.get(key, {})
                if key in ops.PROTECTED:
                    self.assertEqual(
                        app.execute(key, fields, "cli")["status"], "blocked"
                    )
                    fields["confirm"] = True
                for interface in ("cli", "ui", "mcp"):
                    result = app.execute(alias, fields, interface)
                    self.assertEqual(result["status"], "blocked", key)
                    self.assertIn("GPU lock active", result["error"]["message"])
                self.assertEqual(self.request("/actions/" + key, fields)[0], 409)
                self.assertEqual(
                    self.request("/actions/" + key, fields, token=False)[0], 401
                )
            remote.assert_not_called()
            child.assert_not_called()

    def test_report_has_no_content(self):
        now = datetime.now(UTC).isoformat()
        self.api.core.AUDIT_PATH.write_text(
            json.dumps(dict(timestamp=now, status="ok", prompt="private")) + "\n{}\n",
            encoding="utf8",
        )
        status, result = self.request("/actions/report.daily", {})
        self.assertEqual(status, 200)
        self.assertNotIn("private", json.dumps(result))
        self.assertEqual(result["data"]["counts"]["ok"], 1)
        self.assertEqual(result["data"]["malformed"], 1)

    @staticmethod
    def adapter(path):
        header = json.dumps(
            {
                "__metadata__": {"ss_base_model_version": "sdxl"},
                "lora_down.weight": {
                    "dtype": "F32",
                    "shape": [1],
                    "data_offsets": [0, 4],
                },
            }
        ).encode()
        path.write_bytes(len(header).to_bytes(8, "little") + header + bytes(4))

    def test_classification(self):
        self.adapter(self.folder / "local.safetensors")
        (self.folder / "broken.safetensors").write_bytes(b"x" * 100)
        (self.folder / "ignored.pkl").touch()
        with patch.dict(
            os.environ, SUITE_LORA_DIR=str(self.folder), SUITE_ARCHIVE_PYTHON="missing"
        ):
            result = self.mcp.call("classify_loras", {})
        self.assertEqual(
            result,
            dict(files=[dict(file="local.safetensors", family="sdxl")], skipped=1),
        )

    def test_search_and_portable(self):
        with (
            patch.dict(
                os.environ,
                SUITE_ARCHIVE_INDEX=str(self.folder),
                SUITE_ARCHIVE_PYTHON="",
            ),
            patch("subprocess.run") as run,
        ):
            with self.assertRaises(PermissionError):
                self.mcp.call("archive_search", {"query": "example"})
            run.assert_not_called()
            for name in ("files.json", "vectors.npy", "chunks.jsonl"):
                (self.folder / name).touch()
            run.return_value = Mock(stdout="match", returncode=0)
            self.assertEqual(
                self.mcp.call("archive_search", {"query": "--build"}), "match"
            )
            self.assertEqual(run.call_args.args[0][0], sys.executable)
            self.assertEqual(run.call_args.kwargs["input"], "--build")
            self.assertNotIn("--build", run.call_args.args[0])
            with patch("suite_cpu.lookup", return_value=["portable"]):
                app = suite_commands.Commands(self.mcp, object())
                self.assertEqual(
                    app.execute("search", {"query": "x"}, "cli")["data"], "portable"
                )
                self.assertFalse(
                    app.execute(
                        "program.start",
                        {"program_id": "comfyui", "confirm": True},
                        "cli",
                    )["ok"]
                )

    def test_verify_identity(self):
        with patch.object(ops.apps, "request") as send:
            for invalid in (
                {},
                dict(status="healthy", service="Other", chat_only=True),
                dict(status="healthy", service="Unsloth", chat_only="false"),
            ):
                send.return_value = invalid
                self.assertEqual(
                    self.request("/actions/unsloth.api.verify", dict(confirm=True))[0],
                    409,
                )
            send.return_value = dict(
                status="healthy", service="Unsloth Studio", chat_only=True
            )
            data = self.mcp.call("verify_unsloth_api", dict(confirm=True))
            self.assertTrue(data["chat_only"])
            self.assertFalse(data["training_verified"])

    def test_workflow_submission(self):
        fields = dict(preset="color-check", confirm=True)
        with patch.object(ops.apps, "request") as send:
            with (
                patch.dict(os.environ, SUITE_LOCAL_CONTROL="0"),
                self.assertRaises(PermissionError),
            ):
                self.mcp.call("run_chain", fields)
            self.control()
            with self.assertRaises(ValueError):
                self.mcp.call("run_chain", dict(fields, preset="../invalid"))
            send.assert_not_called()
            send.return_value = dict(prompt_id="job")
            result = self.mcp.call("run_chain", fields)
            self.assertEqual(result, dict(state="queued", job_id="job"))
            self.assertEqual(send.call_args.args[:2], ("comfy", "/prompt"))
            (self.folder / "local.json").write_text(
                json.dumps(send.call_args.args[2]["prompt"])
            )
            with patch.dict(os.environ, SUITE_CHAIN_DIR=str(self.folder)):
                fields["preset"] = "local"
                with (
                    patch.object(suite_modes, "free_cuda", return_value=3),
                    self.assertRaises(PermissionError),
                ):
                    self.mcp.call("run_chain", fields)
                send.return_value = {"node_errors": {"1": "unavailable"}}
                with self.assertRaises(RuntimeError):
                    self.mcp.call("run_chain", fields)

    def test_program_ownership(self):
        self.control()
        fields = dict(program_id="comfyui", confirm=True)
        close = self.enterContext(patch.object(ops, "request_close"))
        child = Mock(pid=91)
        child.create_time.return_value = 100
        child.cmdline.return_value = ["studio"]
        child.exe.return_value = "studio"
        child.poll.return_value = None
        with (
            patch.object(ops, "command", return_value=["studio"]),
            patch("psutil.Popen", return_value=child) as spawn,
            patch("psutil.Process", return_value=child),
        ):
            self.assertEqual(self.mcp.call("program_start", fields)["state"], "started")
            with self.assertRaises(PermissionError):
                self.mcp.call("program_start", fields)
            spawn.assert_called_once()
            child.environ.return_value = {}
            with self.assertRaises(PermissionError):
                self.mcp.call("program_stop", fields)
            child.environ.return_value = spawn.call_args.kwargs["env"]
            child.create_time.return_value = 101
            with self.assertRaises(PermissionError):
                self.mcp.call("program_stop", fields)
            close.assert_not_called()
            child.create_time.return_value = 100
            self.assertEqual(self.mcp.call("program_stop", fields)["state"], "stopped")
            close.assert_called_once_with(child, "comfyui")
            with self.assertRaises(PermissionError):
                self.mcp.call("program_stop", fields)

    def test_trainer_contract(self):
        self.control()
        folder = self.folder / "sample"
        folder.mkdir()
        files = [f"sample{i}.png" for i in range(10)]
        for name in files:
            (folder / name).write_bytes(b"synthetic")
        args = dict(name="sample", images=files, confirm=True)
        exe = self.folder / "fixture.exe"
        exe.write_bytes(b"fixture")
        exe.chmod(0o700)
        digest = hashlib.sha256(exe.read_bytes()).hexdigest()
        with (
            patch.dict(
                os.environ,
                SUITE_TRAINING_DIR=str(self.folder),
                SUITE_UNSLOTH_TRAINER=str(exe),
                SUITE_LOCALLY_UNCENSORED_TRAINER=str(exe),
                SUITE_LOCALLY_UNCENSORED_TRAINER_SHA256=digest,
            ),
            patch("subprocess.run") as run,
            patch.object(ops, "verify") as verify,
        ):
            with self.assertRaises(ValueError):
                self.mcp.call("train_character", dict(args, images=files[:9]))
            with self.assertRaises(ValueError):
                self.mcp.call("train_character", dict(args, name="../dataset"))
            with self.assertRaises(PermissionError):
                self.mcp.call("train_character", args)
            os.environ["SUITE_UNSLOTH_TRAINER_SHA256"] = digest
            verify.return_value = dict(chat_only=True)
            with self.assertRaises(PermissionError):
                self.mcp.call("train_character", args)
            run.assert_not_called()
            verify.return_value = dict(chat_only=False)
            run.return_value = Mock(returncode=0)
            with self.assertRaises(RuntimeError):
                self.mcp.call("train_character", args)

            def produce(argv, **kw):
                self.assertEqual(argv, [str(exe)])
                job = json.loads(kw["input"])
                self.adapter(kw["cwd"] / job["output"])
                return Mock(returncode=0)

            run.side_effect = produce
            for backend in ("unsloth", "locally_uncensored"):
                data = self.mcp.call("train_character", dict(args, backend=backend))
                self.assertEqual(data["state"], "completed")
                with self.assertRaises(PermissionError):
                    self.mcp.call("train_character", args)
                (folder / "adapter.safetensors").unlink()

    def test_local_panel(self):
        fields = ("report.daily", "", "", "", "", "", "", False)
        with self.assertRaises(PermissionError):
            ops.ui_call(*fields, "192.0.2.1")
        self.assertTrue(ops.ui_call(*fields, "127.0.0.1")["ok"])

    def test_search_index_and_stdin(self):
        import io
        from contextlib import redirect_stdout
        from unittest.mock import MagicMock

        with patch.dict(
            os.environ,
            OBSIDIAN_VAULT=str(self.folder),
            ARCHIVE_SEARCH_MOCK="1",
            SUITE_ARCHIVE_INDEX=str(self.folder / "index"),
        ):
            lib = test_suite_interfaces.load("archive-search")
            notes = self.folder / "Memory"
            notes.mkdir()
            (notes / "test.md").write_text("CopperMoon station. " * 30, encoding="utf8")
            opener = MagicMock()
            opener.open.return_value.__enter__.return_value = io.BytesIO(
                b'{"results":[{"index":0,"relevance_score":0.97}]}'
            )
            with redirect_stdout(io.StringIO()):
                lib.build()
            out = io.StringIO()
            with (
                patch.object(lib, "gateway_opener", return_value=opener),
                patch.object(sys, "argv", ["archive-search.py", "--stdin"]),
                patch.object(sys, "stdin", io.StringIO("CopperMoon")),
                redirect_stdout(out),
            ):
                lib.main()
            self.assertEqual(
                opener.open.call_args.args[0].full_url,
                "http://127.0.0.1:8091/v1/rerank",
            )
            self.assertIn("CopperMoon", out.getvalue())
            self.assertIn("0.970", out.getvalue())
