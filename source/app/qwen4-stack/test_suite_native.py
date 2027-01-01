"""Loopback transport, training artifacts and native adapter isolation."""

import json
import os
import threading
import tomllib
from contextlib import nullcontext
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

import suite_loopback as local
import suite_modes
import suite_operations as ops
import suite_training as training
import test_suite_interfaces
import test_suite_operations
from PIL import Image


class Native(TestCase):
    setUp = test_suite_interfaces.Interfaces.setUp
    request = test_suite_interfaces.Interfaces.request

    def server_for(self, service, respond):
        class Local(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_GET(self):
                body = self.rfile.read(int(self.headers.get("Content-Length", 0)))
                status, payload = respond(
                    self.path,
                    json.loads(body) if body else None,
                    self.headers.get("Authorization"),
                )
                self.send_response(status)
                self.end_headers()
                if payload is not None:
                    self.wfile.write(json.dumps(payload).encode())

            do_POST = do_GET

        server = self.enterContext(ThreadingHTTPServer(("127.0.0.1", 0), Local))
        thread = threading.Thread(
            target=server.serve_forever, args=(0.01,), daemon=True
        )
        thread.start()
        self.addCleanup(thread.join, 2)
        self.addCleanup(server.shutdown)
        self.enterContext(patch.dict(local.PORTS, {service: server.server_port}))

    def test_http_chat_and_alias(self):
        calls = []

        def gateway(path, data, auth):
            calls.append((path, data, auth))
            return 200, dict(choices=[dict(message=dict(content="local"))])

        self.server_for("gateway", gateway)
        args = {"prompt": "sample"}
        self.assertEqual(self.request("/actions/chat.ask", args, token=False)[0], 401)
        self.assertEqual(
            self.request("/actions/chat.ask", dict(args, model="other"))[0], 400
        )
        self.assertEqual(self.request("/actions/chat.ask", args)[1]["data"], "local")
        self.assertEqual(self.mcp.call("chat", args), "local")
        self.assertEqual(
            calls,
            [
                (
                    "/v1/chat/completions",
                    dict(model="auto", messages=[dict(role="user", content="sample")]),
                    None,
                )
            ]
            * 2,
        )

    def test_http_free(self):
        calls = []
        queue = {"queue_running": [1], "queue_pending": []}

        def comfy(path, data, auth):
            calls.append((path, data, auth))
            return 200, queue if path == "/api/queue" else None

        self.server_for("comfy", comfy)
        with (
            patch.object(suite_modes, "serial", return_value=nullcontext()),
            patch.object(suite_modes, "guard"),
            patch.dict(os.environ, SUITE_LOCAL_CONTROL="0"),
        ):
            self.assertEqual(self.request("/actions/comfy.free", {})[0], 409)
            os.environ["SUITE_LOCAL_CONTROL"] = "1"
            self.assertEqual(
                self.request("/actions/comfy.free", {}, token=False)[0], 401
            )
            self.assertEqual(calls, [])
            self.assertEqual(self.request("/actions/comfy.free", {})[0], 409)
            self.assertEqual([c[0] for c in calls], ["/api/queue"])
            queue["queue_running"] = []
            self.assertEqual(self.request("/actions/comfy.free", {})[1]["data"], 200)
            self.assertEqual(self.mcp.call("comfy_free", {}), 200)
            self.assertEqual(
                calls[-1],
                ("/api/free", dict(free_memory=True, unload_models=True), None),
            )

    def test_no_redirects(self):
        self.server_for("gateway", lambda *args: (302, {}))
        self.assertEqual(self.request("/actions/chat.ask", {"prompt": "a"})[0], 400)

    def test_all_http_actions(self):
        self.assertEqual(
            set(self.api.STATIC_ACTIONS),
            {a["id"] for a in self.mcp.load_actions()["actions"]},
        )
        self.assertEqual(len(self.api.STATIC_ACTIONS), 103)

    def dataset(self):
        folder = self.folder / "sample"
        folder.mkdir()
        files = [f"x{i}.png" for i in range(10)]
        for i, name in enumerate(files):
            Image.new("RGB", (12, 12), (i, 60, 15)).save(folder / name)
        (folder / "extra.png").write_bytes(b"not selected")
        (folder / "x0.txt").write_text("my caption")
        (self.folder / "model_index.json").write_text("{}")
        self.enterContext(
            patch.dict(
                os.environ,
                SUITE_TRAINING_DIR=str(self.folder),
                SUITE_UNSLOTH_BASE=str(self.folder),
                SUITE_UNSLOTH_OUTPUTS=str(self.folder),
                SUITE_UNSLOTH_TOKEN="temporary",
                SUITE_UNSLOTH_MODE="studio",
                SUITE_LOCAL_CONTROL="1",
                SUITE_TRAINING_GIB="5",
            )
        )
        self.enterContext(
            patch.object(suite_modes, "serial", return_value=nullcontext())
        )
        self.enterContext(patch.object(suite_modes, "guard"))
        self.enterContext(patch.object(suite_modes, "free_cuda", return_value=7))
        return folder, dict(name="sample", images=files, confirm=True)

    def test_studio_http_completion(self):
        folder, args = self.dataset()
        calls = []
        result = {}

        def studio(path, data, auth):
            calls.append((path, auth))
            if path.endswith("/info"):
                return 200, dict(outputs_root=str(self.folder), families=[])
            if path.endswith("/start"):
                location = Path(data["data_dir"])
                self.assertEqual(len(list(location.glob("*.png"))), 10)
                self.assertEqual(
                    (location / "sample0000.txt").read_text(), "my caption"
                )
                target = self.folder / data["output_dir"] / "lora.safetensors"
                target.parent.mkdir()
                test_suite_operations.Operations.adapter(target)
                result.update(job_id="job1", status="completed", lora_path=str(target))
                return 200, dict(job_id="job1", status="running")
            return 200, result

        self.server_for("unsloth", studio)
        with patch.object(
            ops.apps,
            "request",
            return_value=dict(status="healthy", service="Unsloth", chat_only=False),
        ):
            response = self.request("/actions/character.train", args)
        self.assertEqual(response[0], 200, response)
        self.assertEqual(response[1]["data"]["state"], "completed")
        self.assertTrue((folder / "adapter.safetensors").is_file())
        self.assertTrue(all(auth == "Bearer temporary" for _, auth in calls))
        self.assertFalse((folder / ".studio-job").exists())

    def test_wrong_studio_job(self):
        folder, args = self.dataset()
        with (
            patch.object(ops, "verify", return_value=dict(chat_only=False)),
            patch.object(
                training,
                "studio",
                side_effect=[
                    {"outputs_root": str(self.folder)},
                    {"job_id": "one", "status": "running"},
                    {"job_id": "two"},
                    {"job_id": "two"},
                ],
            ),
        ):
            with self.assertRaises(RuntimeError):
                self.mcp.call("train_character", args)
            with self.assertRaises(PermissionError):
                self.mcp.call("train_character", args)
        self.assertFalse((folder / "adapter.safetensors").exists())

    def test_lu_stages(self):
        folder, args = self.dataset()
        root = self.folder
        python, repo = training.lu_paths(root, os.name == "nt")
        self.assertEqual(
            training.lu_paths(root, True)[0].as_posix().split("/")[-2:],
            ["Scripts", "python.exe"],
        )
        python.parent.mkdir(parents=True)
        python.touch()
        scripts = repo / "src/musubi_tuner"
        scripts.mkdir(parents=True)
        (repo / "pyproject.toml").write_text(
            '[project]\nname="musubi-tuner"\nversion="0.3.4"'
        )
        stages = [
            "zimage_cache_latents",
            "zimage_cache_text_encoder_outputs",
            "zimage_train_network",
            "convert_lora",
        ]
        for step in stages:
            (scripts / (step + ".py")).touch()
        os.environ["SUITE_LU_TRAINER_ROOT"] = str(root)
        for key in ["DIT", "VAE", "TEXT_ENCODER"]:
            model = root / (key + ".safetensors")
            model.touch()
            os.environ["SUITE_LU_" + key] = str(model)
        ran = []

        def simulate(argv, cwd, env):
            self.assertEqual(cwd, repo)
            self.assertNotIn("SUITE_UNSLOTH_TOKEN", env)
            ran.append(argv[3].stem)
            if "--dataset_config" in argv:
                self.assertEqual(
                    tomllib.loads(argv[argv.index("--dataset_config") + 1].read_text())[
                        "general"
                    ]["resolution"],
                    [512, 512],
                )
            if ran[-1] == "convert_lora":
                test_suite_operations.Operations.adapter(
                    argv[argv.index("--output") + 1]
                )

        with patch.object(training, "child", side_effect=simulate):
            result = self.mcp.call(
                "train_character", dict(args, backend="locally_uncensored")
            )
        self.assertEqual(ran, stages)
        self.assertEqual(result["state"], "completed")
        self.assertTrue((folder / "adapter.safetensors").is_file())
