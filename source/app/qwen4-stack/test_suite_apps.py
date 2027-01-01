"""Tests without starting any optional applications or opening a real profile."""

from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, mock

import suite_apps


class Apps(TestCase):
    def test_paths(self):
        for windows in (True, False):
            paths = suite_apps.paths(Path("runtime"), windows)
            for name in (*suite_apps.GUI, *suite_apps.PORTS, "omp"):
                self.assertEqual(paths[name].suffix == ".exe", windows)
                self.assertIn("runtime", paths[name].parts)

    def test_profile_preserves_user_config(self):
        with TemporaryDirectory() as folder:
            config = Path(folder) / "config.json"
            suite_apps.seed(config, {"setting": "original"})
            suite_apps.seed(config, {"setting": "changed"})
            self.assertIn("original", config.read_text())

    def test_no_spawn_if_port_busy(self):
        with mock.patch.object(suite_apps.socket, "socket") as sock:
            sock.return_value.__enter__.return_value.bind.side_effect = OSError(
                "occupied"
            )
            with suite_apps.Companions(Path("runtime")) as apps:
                with (
                    mock.patch.object(apps, "spawn") as spawn,
                    self.assertRaises(OSError),
                ):
                    apps.start()
                spawn.assert_not_called()

    def test_health_checks_content(self):
        with mock.patch.object(suite_apps, "request", return_value=b"not the archive"):
            self.assertFalse(suite_apps.verify("kiwix"))
        with mock.patch.object(
            suite_apps, "request", return_value={"devices": [{"type": "cuda"}]}
        ):
            self.assertFalse(suite_apps.verify("comfy"))

    def test_lu_and_omp_share_router(self):
        import json
        import sqlite3
        from types import SimpleNamespace

        with TemporaryDirectory() as folder:
            base = Path(folder)
            cpu = SimpleNamespace(port=45678, key="test-session")
            suite_apps.lu_profile(base, cpu)
            suite_apps.omp_config(base / "omp", cpu)
            db = sqlite3.connect(next(base.rglob("*.localstorage")))
            try:
                content = db.execute(
                    "SELECT value FROM ItemTable WHERE key='lu-providers'"
                ).fetchone()[0]
            finally:
                db.close()
            providers = json.loads(content.decode("utf-16le"))["state"]["providers"]
            self.assertEqual(list(providers), ["openai"])
            self.assertFalse(providers["openai"]["managed"])
            omp = json.loads((base / "omp/models.yml").read_text())["providers"][
                "suite"
            ]
            self.assertEqual(omp["baseUrl"], "http://127.0.0.1:45678/v1")
            self.assertEqual(providers["openai"]["baseUrl"], omp["baseUrl"])
            self.assertNotIn(cpu.key, str(omp))
            with self.assertRaises(FileExistsError):
                suite_apps.lu_profile(base, cpu)

    def test_stream_rejects_non_chat_before_connection(self):
        from suite_cpu import CpuRuntime

        with self.assertRaises(ValueError):
            with CpuRuntime(Path("unused")).chat_stream({"model": "qwen3-reranker"}):
                self.fail("non-chat model entered the chat route")
