"""Offline, synthetic transactions. No services or hardware are started."""

import hashlib
import io
import os
import sys
import tarfile
import tempfile
import unittest
import zipfile
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

BASE = Path(os.environ["QA_BASE"])
sys.path[:0] = [str(BASE / "windows/update"), str(BASE / "app")]
import desktop_install as di
import prepare_cpu as cpu

av = di.av


class Sandbox(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.root = self.tmp / "Suite Ä"
        self.out = self.enterContext(redirect_stdout(io.StringIO()))
        self.enterContext(redirect_stderr(io.StringIO()))


class Assets(Sandbox):
    body = b"test model"
    digest = hashlib.sha256(body).hexdigest()

    def test_collision(self):
        def open_stream(url, timeout):
            self.root.write_bytes(b"other")
            return io.BytesIO(self.body)

        with (
            patch.object(cpu, "public_open", open_stream),
            self.assertRaises(FileExistsError),
        ):
            cpu.obtain("fake", self.root, self.digest)
        self.assertEqual(self.root.read_bytes(), b"other")
        self.assertEqual(list(self.tmp.iterdir()), [self.root])


class Installer(Sandbox):
    def setUp(self):
        super().setUp()
        self.enterContext(patch.object(sys, "platform", "win32"))
        self.enterContext(patch.object(sys, "argv", [str(self.tmp / "tool.pyz")]))
        self.enterContext(
            patch.object(di.updater, "home", return_value=self.tmp / "Local")
        )
        self.files = {name: b"# example" for name in di.updater.MARKERS}
        self.files.update(
            {
                ".venv/Scripts/python.exe": b"py",
                "AI-Suite.exe": b"launcher",
                "AI-Suite-CLI.exe": b"cli",
                av.SETTINGS: b"{}",
                "models/demo.ini": b"C:\\AI\\models\\chosen",
            }
        )
        self.bundle()

    def bundle(self):
        arc = self.tmp / "setup.zip"
        with zipfile.ZipFile(arc, "w") as z:
            for k, v in self.files.items():
                z.writestr(k, v)
        self.enterContext(patch.object(di, "DIGEST", av.sha(arc.read_bytes())))

    def invoke(self, *args, mode="--install", answer=""):
        return di.run(["--root", str(self.root), mode, *args], ask=lambda _: answer)

    def test_no_shortened_consent(self):
        with self.assertRaises(SystemExit) as raised:
            self.invoke("--a")
        self.assertEqual(raised.exception.code, 2)
        self.assertFalse(self.root.exists())

    def test_preview_and_cancel(self):
        self.assertFalse(self.invoke("--check"))
        self.assertFalse(self.invoke(answer="install"))
        self.assertFalse(self.root.exists())
        self.assertEqual(set(self.tmp.iterdir()), {self.tmp / "setup.zip"})

    def test_publish_and_reject_overwrite(self):
        self.root.mkdir()
        self.assertTrue(self.invoke(answer=" INSTALL "))
        self.assertEqual(
            (self.root / "models/demo.ini").read_text(),
            str(self.root / "models") + "\\chosen",
        )
        with self.assertRaisesRegex(av.Stop, "FOLDER_NOT_EMPTY"):
            self.invoke("--apply")
        with self.assertRaisesRegex(av.Stop, "RUNTIME_EXISTS"):
            self.invoke("--apply", mode="--runtime")
        self.assertEqual((self.root / av.SETTINGS).read_bytes(), b"{}")
        self.assertFalse(list(self.tmp.glob(".suite-*")))

    def test_restore_directory_after_interruption(self):
        self.root.mkdir()
        with (
            patch.object(di.os, "rename", side_effect=KeyboardInterrupt),
            self.assertRaises(KeyboardInterrupt),
        ):
            self.invoke("--apply")
        self.assertEqual(list(self.root.iterdir()), [])
        self.assertFalse(list(self.tmp.glob(".suite-*")))

    def test_race(self):
        read = zipfile.ZipFile.read

        def race(z, entry, *args):
            self.root.mkdir(exist_ok=True)
            (self.root / "local").write_bytes(b"keep")
            return read(z, entry, *args)

        with (
            patch.object(zipfile.ZipFile, "read", race),
            self.assertRaisesRegex(av.Stop, "FOLDER_NOT_EMPTY"),
        ):
            self.invoke("--apply")
        self.assertEqual(list(self.root.iterdir()), [self.root / "local"])
        self.assertEqual((self.root / "local").read_bytes(), b"keep")
        self.assertFalse(list(self.tmp.glob(".suite-*")))

    def test_runtime_only(self):
        for marker in di.updater.MARKERS:
            av.create(self.root / marker, b"# local")
        av.create(self.root / av.SETTINGS, b'{"language":"tr"}')
        with (
            patch.object(av, "stopped", side_effect=av.Stop("PROCESS_PRESENT")),
            self.assertRaisesRegex(av.Stop, "PROCESS_PRESENT"),
        ):
            self.invoke("--apply", mode="--runtime")
        self.assertFalse((self.root / ".venv").exists())
        with patch.object(av, "stopped") as guard:
            self.assertTrue(self.invoke("--apply", mode="--runtime"))
            guard.assert_called_once_with([self.root], launcher=None)
        self.assertEqual((self.root / ".venv/Scripts/python.exe").read_bytes(), b"py")
        self.assertEqual((self.root / av.SETTINGS).read_bytes(), b'{"language":"tr"}')
        self.assertFalse((self.root / "AI-Suite.exe").exists())

    def test_low_space(self):
        with (
            patch.object(di.shutil, "disk_usage", return_value=SimpleNamespace(free=0)),
            self.assertRaisesRegex(av.Stop, "DISK_SPACE"),
        ):
            self.invoke("--apply")
        self.assertFalse(self.root.exists())

    def test_missing_parent_and_default(self):
        self.root = self.tmp / "no" / "suite"
        with self.assertRaisesRegex(av.Stop, "PARENT_MISSING"):
            self.invoke("--apply")
        self.assertFalse(self.root.parent.exists())
        self.root = self.tmp / "Programs" / "suite"
        self.assertTrue(self.invoke("--apply"))
        self.assertTrue((self.root / "AI-Suite.exe").exists())

    def test_nested(self):
        (self.tmp / "AI-Suite-WebUI.py").touch()
        with self.assertRaisesRegex(av.Stop, "NESTED_INSTALLATION"):
            self.invoke("--apply")
        self.assertFalse(self.root.exists())

    def test_integrity(self):
        with (
            patch.object(di, "DIGEST", "0" * 64),
            self.assertRaisesRegex(av.Stop, "INSTALLATION_HASH"),
        ):
            self.invoke("--apply")
        self.files["ai-suite.exe"] = b"dup"
        self.bundle()
        with self.assertRaisesRegex(av.Stop, "INVALID_MEMBER"):
            self.invoke("--apply")
        del self.files["ai-suite.exe"], self.files[av.SETTINGS]
        self.bundle()
        with self.assertRaisesRegex(av.Stop, "INCOMPLETE_INSTALLER"):
            self.invoke("--apply")
        self.assertFalse(self.root.exists())

    def test_previous_layout(self):
        self.assertEqual(len(av.Suite(v025=True).payload), 125)
        self.assertNotIn("qwen4-stack/suite_model_trust.py", av.Suite(v026=True).payload)
        self.assertIn("qwen4-stack/suite_model_trust.py", av.Suite().payload)
        self.assertEqual(
            av.Suite(v026=True).payload,
            (*av.Suite(v025=True).payload, "prepare_cpu.py"),
        )


class Downloads(Sandbox):
    def test_no_overwrite_and_digest(self):
        expected = hashlib.sha256(b"ok").hexdigest()
        with patch.object(
            cpu, "public_open", side_effect=[io.BytesIO(b"bad"), io.BytesIO(b"ok")]
        ) as fetch:
            with self.assertRaisesRegex(ValueError, "SHA-256"):
                cpu.obtain("mock", self.root, expected)
            self.assertFalse(self.root.exists())
            cpu.obtain("mock", self.root, expected)
            cpu.obtain("mock", self.root, expected)
            with self.assertRaises(ValueError):
                cpu.obtain("mock", self.root, "0" * 64)
            self.assertEqual(self.root.read_bytes(), b"ok")
            self.assertEqual(fetch.call_count, 2)
        self.assertEqual(list(self.tmp.iterdir()), [self.root])

    def test_windows_archives(self):
        zpath = self.tmp / "win.zip"
        for name, error in [
            ("../outside", ValueError),
            ("C:file", ValueError),
            ("aux/file", ValueError),
            ("aux\\file", ValueError),
            ("a/../b", ValueError),
            ("wrong", RuntimeError),
        ]:
            with self.subTest(name=name):
                with zipfile.ZipFile(zpath, "w") as z:
                    z.writestr(name, b"data")
                if "\\" in name:
                    raw = name.encode()
                    zpath.write_bytes(zpath.read_bytes().replace(raw.replace(b"\\", b"/"), raw))
                with self.assertRaises(error):
                    cpu.extract(zpath, self.tmp, "Windows")
                self.assertEqual(list(self.tmp.iterdir()), [zpath])
        with zipfile.ZipFile(zpath, "w") as z:
            z.writestr("llama-server.exe", b"ok")
        cpu.extract(zpath, self.tmp, "Windows")
        self.assertEqual(
            (self.tmp / "llama-b13735/llama-server.exe").read_bytes(), b"ok"
        )

    def test_linux_archives(self):
        path = self.tmp / "linux.tar"
        with tarfile.open(path, "w") as z:
            info = tarfile.TarInfo("pipe")
            info.type = tarfile.FIFOTYPE
            z.addfile(info)
        with self.assertRaisesRegex(ValueError, "Unsupported"):
            cpu.extract(path, self.tmp, "Linux")
        with tarfile.open(path, "w") as z:
            z.addfile(tarfile.TarInfo("llama-b13735/llama-server"))
        cpu.extract(path, self.tmp, "Linux")
        self.assertTrue((self.tmp / "llama-b13735/llama-server").is_file())

    def test_platform_selection(self):
        self.enterContext(
            patch.object(sys, "argv", ["prepare_cpu.py", "--runtime", str(self.root)])
        )
        fetch = self.enterContext(patch.object(cpu, "obtain"))
        extract = self.enterContext(patch.object(cpu, "extract"))
        with (
            patch.object(cpu.platform, "system", return_value="Other"),
            self.assertRaises(SystemExit),
        ):
            cpu.main()
        fetch.assert_not_called()
        with (
            patch.object(cpu.platform, "system", return_value="Windows"),
            patch.object(cpu.platform, "machine", return_value="AMD64"),
        ):
            cpu.main()
            self.assertEqual(fetch.call_count, 1 + len(cpu.SOURCES))
            self.assertTrue(
                fetch.call_args_list[0].args[0].endswith(cpu.BINARY["Windows"][0])
            )
            (self.root / "llama-b13735").mkdir()
            cpu.main()
            extract.assert_called_once()
            self.assertEqual(fetch.call_count, 1 + 2 * len(cpu.SOURCES))
