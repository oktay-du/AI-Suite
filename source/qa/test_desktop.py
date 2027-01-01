"""Check desktop entry points with synthetic profiles and local build tools."""

import hashlib
import io
import json
import os
import runpy
import subprocess
import sys
import tarfile
import tempfile
import unittest
import zipfile
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from types import SimpleNamespace as Obj
from unittest.mock import Mock, patch

BASE = Path(os.environ["QA_BASE"])
APP = BASE / "app"
sys.path[:0] = [str(APP), str(APP / "qwen4-stack"), str(APP / "scripts")]
import build_desktop
import desktop_setup as setup
import prepare_demo


class Desktop(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.out = self.enterContext(redirect_stdout(io.StringIO()))
        self.enterContext(redirect_stderr(io.StringIO()))
        self.enterContext(patch.dict(os.environ))
        self.enterContext(patch.object(sys, "path", list(sys.path)))

    def test_package_and_migration(self):
        # Run the actual Go compiler and verify every member, both archive formats.
        with patch.object(sys, "argv", ["build", str(self.tmp), "--platform", "both"]):
            runpy.run_path(str(APP / "scripts/build_desktop.py"), run_name="__main__")
        with zipfile.ZipFile(self.tmp / "AI-Suite-Windows-x64.zip") as z:
            manifest = json.loads(z.read("AI-Suite/distribution.json"))
            self.assertEqual(manifest["platform"], "windows")
            for name, h in manifest["sha256"].items():
                self.assertEqual(
                    hashlib.sha256(z.read("AI-Suite/" + name)).hexdigest(), h
                )
            self.assertEqual(z.read("AI-Suite/AI-Suite.exe")[:2], b"MZ")
        with tarfile.open(self.tmp / "AI-Suite-Linux-x64.tar.gz") as z:
            z.extractall(self.tmp, filter="data")
        root = self.tmp / "AI-Suite"
        self.assertEqual((root / "AI-Suite").read_bytes()[:4], b"\x7fELF")
        if os.name == "nt":
            with self.assertRaisesRegex(setup.av.Stop, "WRONG_PLATFORM"):
                setup.verify(root)
            root = self.tmp / "windows/AI-Suite"
            with zipfile.ZipFile(self.tmp / "AI-Suite-Windows-x64.zip") as z:
                z.extractall(root.parent)
            self.assertIn("AI-Suite-CLI.exe", setup.verify(root))
        else:
            self.assertIn("AI-Suite", setup.verify(root))
        old = self.tmp / "old"
        old.mkdir()
        (old / "AI-Suite-WebUI.py").touch()
        prefs = old / setup.av.SETTINGS
        prefs.parent.mkdir()
        prefs.write_bytes(b'{"qwen4_idle_seconds":93,"language":"tr"}')
        self.enterContext(patch.object(setup, "ROOT", root))
        self.enterContext(
            patch.object(sys, "argv", ["setup", "--from-install", str(old)])
        )
        with (
            patch.object(subprocess, "run") as proc,
            patch("venv.EnvBuilder") as builder,
        ):
            with patch.object(sys, "argv", [*sys.argv, "--check"]):
                setup.main()
            proc.assert_not_called()
            builder.assert_not_called()
            self.assertFalse((root / ".venv").exists())
            setup.main()
            builder.return_value.create.assert_called_once_with(root / ".venv")
            self.assertEqual(proc.call_count, 2)
            self.assertIn("--require-hashes", proc.call_args_list[0].args[0])
            self.assertEqual(proc.call_args.args[0][-1], "check")
        self.assertEqual(
            json.loads((root / setup.av.SETTINGS).read_bytes())["qwen4_idle_seconds"],
            93,
        )
        self.assertEqual(
            prefs.read_bytes(), b'{"qwen4_idle_seconds":93,"language":"tr"}'
        )
        with self.assertRaisesRegex(setup.av.Stop, "CHANGED_FILE"):
            setup.verify(root)

    def test_build_rejects_source_output(self):
        with self.assertRaisesRegex(ValueError, "outside"):
            build_desktop.build(APP, "linux")
        with (
            patch.object(build_desktop, "ROOT", self.tmp),
            patch.object(subprocess, "run") as proc,
        ):
            (self.tmp / "scripts").mkdir()
            (self.tmp / "scripts/source-files.txt").write_text("missing.py")
            with self.assertRaisesRegex(ValueError, "Unexpected"):
                build_desktop.build(self.tmp.parent, "windows")
            proc.assert_not_called()

    def test_private_archive(self):
        saved = runpy.run_path(str(APP / "Start-Portable.py"))
        configure = saved["configure_archive"]
        configure(self.tmp, None)
        vault = Path(os.environ["OBSIDIAN_VAULT"])
        first = os.environ["SUITE_ARCHIVE_INDEX"]
        note = vault / "Knowledge/Apps/Weather.md"
        note.write_bytes(b"my edits")
        configure(self.tmp, None)
        self.assertEqual(note.read_bytes(), b"my edits")
        configure(self.tmp, self.tmp)
        self.assertNotEqual(first, os.environ["SUITE_ARCHIVE_INDEX"])
        with self.assertRaisesRegex(ValueError, "folder"):
            configure(self.tmp, note)

    def test_portable_gates(self):
        saved = runpy.run_path(str(APP / "Start-Portable.py"))
        for flags in [
            ["--smoke", "--vault", "."],
            ["--desktop", "--vault", "."],
            ["--desktop"],
        ]:
            with (
                patch.object(sys, "argv", ["test", *flags]),
                patch("signal.signal"),
                patch.dict(os.environ, {"DISPLAY": ""}),
                patch.object(sys, "platform", "linux"),
                self.assertRaises(SystemExit) as error,
            ):
                saved["main"]()
            self.assertEqual(error.exception.code, 2)
        with self.assertRaises(SystemExit):
            saved["terminate"](15, None)

    def test_portable_smoke_contract(self):
        saved = runpy.run_path(str(APP / "Start-Portable.py"))
        fn = saved["smoke"]
        meta = dict(method="Reranker", sources=["Weather.md"])
        ui = Mock(
            return_value=([{"content": "Paris"}], None, "status", {"model": "cpu"})
        )
        with patch.dict(
            fn.__globals__,
            CHATS=["cpu"],
            lookup=Mock(return_value=("CopperMoon", meta)),
        ):
            fn({"jarvis_chat_v2": ui}, None)
            self.assertEqual(json.loads(self.out.getvalue())["chat"], {"cpu": "Paris"})
            for reply in [
                ([], None, "no output", {}),
                ([{"content": "wrong"}], None, "wrong", {}),
                ([{"content": "Paris"}], None, "model", {}),
            ]:
                ui.return_value = reply
                with self.assertRaises(AssertionError):
                    fn({"jarvis_chat_v2": ui}, None)

    def test_sample_books(self):
        creator = Mock()
        manager = creator.return_value.config_indexing.return_value
        writer = Mock()
        manager.__enter__ = Mock(return_value=writer)
        manager.__exit__ = Mock(return_value=False)
        module = Obj(
            StringProvider=str,
            Creator=creator,
            Hint=Obj(FRONT_ARTICLE="front"),
            Item=object,
        )
        with (
            patch.object(prepare_demo, "FOLDER", self.tmp),
            patch.dict(sys.modules, {"libzim.writer": module}),
        ):
            prepare_demo.build()
        article = writer.add_item.call_args.args[0]
        self.assertEqual(article.get_path(), "archiv")
        self.assertEqual(article.get_hints(), {"front": True})
        self.assertEqual(article.get_mimetype(), "text/html")
        self.assertEqual(article.get_title(), "Sample archive")
        writer.set_mainpath.assert_called_once_with("archiv")
        with zipfile.ZipFile(self.tmp / "Sample.epub") as book:
            self.assertEqual(book.read("mimetype"), b"application/epub+zip")
            self.assertEqual(
                book.read("book.xhtml").decode(), article.get_contentprovider()
            )
            self.assertIn("CopperMoon", article.get_contentprovider())

    def test_control_redacts_values(self):
        controls = runpy.run_path(str(APP / "qwen4-stack/suite_astra_controls.py"))
        detector = Mock()
        model = detector.from_pretrained.return_value.to.return_value
        model.predict_entities.return_value = [
            dict(label="email", text="hidden"),
            dict(label="email", text="hidden"),
        ]
        with (
            patch.dict(sys.modules, {"gliner": Obj(GLiNER=detector)}),
            patch.object(sys, "stdin", io.StringIO('{"action":"pii","text":"hidden"}')),
        ):
            controls["main"]()
        self.assertNotIn("hidden", self.out.getvalue())
        result = json.loads(self.out.getvalue())
        self.assertEqual(result["labels"], ["email"])
        self.assertEqual(result["count"], 2)
        self.assertTrue(detector.from_pretrained.call_args.kwargs["local_files_only"])
        self.out.seek(0)
        self.out.truncate()
        with patch.object(sys, "stdin", io.StringIO('{"action":"none"}')):
            controls["main"]()
        self.assertEqual(json.loads(self.out.getvalue())["error"], "ValueError")

    def test_control_overlap(self):
        import numpy as np

        controls = runpy.run_path(str(APP / "qwen4-stack/suite_astra_controls.py"))
        tokenizer = Mock()
        enc = tokenizer.from_file.return_value.encode
        enc.return_value = Obj(ids=[1], attention_mask=[1], type_ids=[0])
        session = Mock()
        session.return_value.get_inputs.return_value = [Obj(name="input_ids")]
        session.return_value.run.return_value = [np.array([[0.0, 0.0]])]
        with patch.dict(
            sys.modules,
            {
                "onnxruntime": Obj(InferenceSession=session, SessionOptions=Obj),
                "tokenizers": Obj(Tokenizer=tokenizer),
            },
        ):
            result = controls["guard"]("x" * 2401)
            self.assertEqual(result["injection"], 0.5)
            self.assertEqual(result["windows"], 2)
            self.assertEqual(len(enc.call_args.args[0]), 201)
            self.assertEqual(controls["guard"]("")["windows"], 0)
