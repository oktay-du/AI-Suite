"""The legacy UI reads drive-letter paths. Exercise it only on a POSIX test filesystem."""

import io
import json
import os
import runpy
import sys
import tempfile
import unittest
from contextlib import chdir, redirect_stdout
from pathlib import Path
from unittest.mock import MagicMock, patch

APP = Path(os.environ["QA_BASE"]) / "app"


@unittest.skipUnless(
    sys.platform == "linux", "Literal Windows filenames require Linux isolation"
)
class Legacy(unittest.TestCase):
    def setUp(self):
        tmp = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(chdir(tmp))
        self.enterContext(
            patch.dict(
                os.environ,
                HOME=str(tmp),
                GRADIO_ANALYTICS_ENABLED="False",
                HF_HUB_OFFLINE="1",
            )
        )
        self.enterContext(patch.object(sys, "path", list(sys.path)))
        self.out = self.enterContext(redirect_stdout(io.StringIO()))

    def test_manager(self):
        Path(r"C:\AI\qwen4-stack\suite-manager-2026-12-22.json").write_text(
            '{"mode":"test"}'
        )
        runpy.run_path(
            str(APP / "qwen4-stack/suite-manager-2026-12-22.py"), run_name="__main__"
        )
        self.assertEqual(json.loads(self.out.getvalue()), {"mode": "test"})

    def test_jarvis(self):
        ns = runpy.run_path(
            str(APP / "qwen4-stack/jarvis-system-2026-12-22.py"), run_name="__main__"
        )
        report = json.loads(self.out.getvalue())
        self.assertEqual(report["config"], {})
        for key, value in list(report["routes"].items())[:1]:
            self.assertEqual(ns["recommend"](key.upper()), value)
        self.assertIn("orchestrator", ns["recommend"](""))
        self.assertEqual(ns["status"]([1])["jobs"], [1])
        self.assertEqual(ns["status"]()["cancel"], "user command only")

    def test_legacy_ui(self):
        import gradio as gr

        tmp = Path.cwd()
        args = ["legacy"]
        for key in (
            "model-dir",
            "shards",
            "image-dir",
            "workspace",
            "inbox",
            "cache-root",
            "voices-dir",
            "whisper-dir",
            "comfy-dir",
        ):
            folder = tmp / key
            folder.mkdir()
            args += ["--" + key, str(folder)]
        args += ["--memory-db", str(tmp / "test.sqlite"), "--port", "7921"]
        import threading

        start = threading.Thread.start

        def controlled_start(thread):
            if getattr(thread._target, "__name__", None) != "inbox_worker":
                return start(thread)

        torch = MagicMock()
        torch.cuda.is_available.return_value = False
        with (
            patch.object(sys, "argv", args),
            patch.dict(sys.modules, {"torch": torch, "airllm": None}),
            patch.object(gr.Blocks, "launch") as launch,
            patch("threading.Thread.start", controlled_start),
            patch("subprocess.Popen", side_effect=OSError("offline")),
            patch("socket.socket.connect", side_effect=OSError("offline")),
        ):
            ns = runpy.run_path(
                str(APP / "AI-Suite-Original-7861.py"), run_name="__main__"
            )
        launch.assert_called_once()
        settings = launch.call_args.kwargs
        self.assertFalse(settings["share"])
        self.assertEqual(settings["server_name"], "127.0.0.1")
        self.assertEqual(settings["server_port"], 7921)
        self.assertTrue((tmp / "test.sqlite").is_file())
        self.assertGreater(len(ns["demo"].blocks), 20)
