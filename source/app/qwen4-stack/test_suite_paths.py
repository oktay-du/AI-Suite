"""File fixtures only. Never access a live installation, service or inference runtime."""

import os
from pathlib import Path
import stat
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import suite_paths as paths


class Paths(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.app = root / "New App"
        self.old = root / "Old App"
        self.app.mkdir()
        self.old.mkdir()
        self.enterContext(patch.object(paths, "APP", self.app))
        self.enterContext(patch.object(paths, "LEGACY", self.old))
        self.enterContext(patch.dict(os.environ, {"SUITE_LLAMA_SERVER": ""}))
        self.backend = self.old / paths.BACKEND

    @staticmethod
    def make(path, data=b"fixture"):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        return path

    def test_missing_or_unapproved(self):
        self.make(self.backend)
        for value in ("", str(self.app / "other.exe"), str(paths.BACKEND)):
            with patch.dict(os.environ, {"SUITE_LLAMA_SERVER": value}):
                with self.assertRaises(FileNotFoundError):
                    paths.llama_server()

    def test_approved_and_local_priority(self):
        self.make(self.backend)
        os.environ["SUITE_LLAMA_SERVER"] = str(self.backend)
        self.assertEqual(paths.llama_server(), self.backend)
        local = self.make(self.app / paths.BACKEND)
        self.assertEqual(paths.llama_server(), local)
        self.assertEqual(self.backend.read_bytes(), b"fixture")

    def test_existing_in_place_install(self):
        self.make(self.backend)
        with patch.object(paths, "APP", self.old):
            self.assertEqual(paths.llama_server(), self.backend)

    def test_read_only_data_and_local_priority(self):
        old = self.make(self.old / "models/llm/model.gguf")
        other = self.make(self.old / "models/mmproj.gguf")
        source = f"model = {old}\nmmproj = {other}\n"
        self.assertEqual(paths.render_models(source), source)
        local = self.make(self.app / "models/llm/model.gguf")
        expected = f"model = {local}\nmmproj = {other}\n"
        self.assertEqual(paths.render_models(source), expected)
        self.assertEqual(paths.model_path("--port"), "--port")
        self.assertEqual(old.read_bytes(), b"fixture")

    def test_image_fallback(self):
        image = self.make(self.old / "models/comfyui/vae/base.safetensors")
        self.assertEqual(paths.legacy_image("vae", image.name), image)
        self.assertIsNone(paths.legacy_image("vae", "../other"))
        self.assertIsNone(paths.legacy_image("vae", "absent"))

    def test_refuse_unsafe_paths(self):
        with self.assertRaises(ValueError):
            paths.model_path(str(self.old / "models/../unrelated.gguf"))
        with patch.object(Path, "lstat") as mock:
            mock.return_value.st_mode = stat.S_IFDIR
            mock.return_value.st_file_attributes = stat.FILE_ATTRIBUTE_REPARSE_POINT
            with self.assertRaises(ValueError):
                paths.plain(self.old / "models")

    def test_discovery_never_executes_without_approval(self):
        import suite_resources as resources

        self.make(self.backend)
        with (
            patch.object(resources, "HOME", self.app),
            patch.object(resources, "_cached", None),
            patch.object(resources, "_expires", 0),
            patch.object(resources.subprocess, "check_output") as run,
        ):
            with self.assertRaises(FileNotFoundError):
                resources.devices(refresh=True)
            run.assert_not_called()
            os.environ["SUITE_LLAMA_SERVER"] = str(self.backend)
            run.return_value = (
                b"CUDA0: NVIDIA RTX (8192 MiB)\nVulkan1: Intel UHD (4096 MiB)"
            )
            self.assertEqual(resources.devices(refresh=True)["rtx"], "CUDA0")
            self.assertEqual(
                run.call_args.args[0], [str(self.backend), "--list-devices"]
            )
            self.assertEqual(run.call_args.kwargs["cwd"], self.app)

    def test_write_active_profile_only_in_app(self):
        import suite_profiles as profiles

        relative = Path("models/llm/qwen4-35b-a3b")
        old = self.make(self.old / relative / "models.ini")
        current = self.make(self.app / relative / "models.ini")
        with (
            patch.object(profiles, "BASE", current.parent),
            patch.object(profiles, "LIVE", current),
        ):
            profiles.write_live("updated\n")
        self.assertEqual(current.read_text(encoding="utf-8"), "updated\n")
        self.assertEqual(old.read_bytes(), b"fixture")


if __name__ == "__main__":
    unittest.main()
