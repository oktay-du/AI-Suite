"""Offline regression checks for local model loading and release verification."""

import io
import json
import os
import runpy
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch, MagicMock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "app/qwen4-stack"))
import suite_model_trust as trust


class Models(unittest.TestCase):
    def setUp(self):
        self.home = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.enterContext(
            patch.dict(
                os.environ,
                {
                    "SUITE_TRUST_LOCAL_HHEM": "1",
                    "SUITE_HHEM_SHA256": "",
                    "SUITE_VISION_REVISION": "",
                },
            )
        )
        (self.home / "config.json").write_text("{}")
        self.code = self.home / "model.py"
        self.code.write_text('raise RuntimeError("never execute")')

    def test_flag_is_not_approval(self):
        with self.assertRaises(PermissionError):
            trust.approved_hhem(self.home)

    def test_pin_alone_is_not_approval(self):
        os.environ["SUITE_HHEM_SHA256"] = trust.model_digest(self.home)
        os.environ["SUITE_TRUST_LOCAL_HHEM"] = "0"
        with self.assertRaises(PermissionError):
            trust.approved_hhem(self.home)

    def test_match_then_changed_code(self):
        os.environ["SUITE_HHEM_SHA256"] = trust.model_digest(self.home)
        self.assertEqual(trust.approved_hhem(self.home), str(self.home))
        self.code.write_text("changed")
        with self.assertRaises(PermissionError):
            trust.approved_hhem(self.home)

    def test_extra_file(self):
        os.environ["SUITE_HHEM_SHA256"] = trust.model_digest(self.home)
        (self.home / "extra.py").touch()
        with self.assertRaises(PermissionError):
            trust.approved_hhem(self.home)

    def test_link(self):
        (self.home / "alias").symlink_to(self.code)
        with self.assertRaises(PermissionError):
            trust.model_digest(self.home)

    def test_foreign_code(self):
        (self.home / "config.json").write_text(
            '{"auto_map":{"AutoModel":"external/repo--model.Class"}}'
        )
        os.environ["SUITE_HHEM_SHA256"] = trust.model_digest(self.home)
        with self.assertRaises(PermissionError):
            trust.approved_hhem(self.home)

    def test_vision(self):
        self.assertEqual(
            trust.vision_options(self.home),
            {"pretrained_model_name_or_path": str(self.home)},
        )
        for bad in ("", "main", "1" * 39):
            os.environ["SUITE_VISION_REVISION"] = bad
            with self.assertRaises(PermissionError):
                trust.vision_options("team/model")
        os.environ["SUITE_VISION_REVISION"] = "a" * 40
        self.assertEqual(trust.vision_options("team/model")["revision"], "a" * 40)
        with self.assertRaises(PermissionError):
            trust.vision_options("../bad")

    def test_runtime_refuses_custom_model_before_load(self):
        base = self.home / "control"
        base.mkdir()
        (base / "hhem").mkdir()
        fake = MagicMock()
        english = MagicMock(lang="en", prob=1.0)
        lang = MagicMock()
        lang.detect_langs.return_value = [english]
        with patch.dict(
            sys.modules,
            {"langdetect": lang, "torch": MagicMock(), "transformers": fake},
        ):
            scope = runpy.run_path(
                str(ROOT / "app/qwen4-stack/suite_astra_controls.py")
            )
            scope["hhem"].__globals__["BASE"] = self.home
            result = scope["hhem"](
                "a sentence with at least five words",
                "another sentence with five or more words",
            )
            self.assertFalse(result["supported"])
            fake.AutoModelForSequenceClassification.from_pretrained.assert_not_called()


class Release(unittest.TestCase):
    def setUp(self):
        self.lock = Path(self.enterContext(tempfile.TemporaryDirectory())) / "lock"
        self.lock.write_text(json.dumps({"setupVersion": "v2", "releaseDigest": "bd"}))
        self.check = runpy.run_path(str(ROOT / "windows/sharedsetup/build.py"))[
            "check_latest"
        ]
        self.factory = self.enterContext(patch("http.client.HTTPSConnection"))
        self.client = self.factory.return_value

    def query(self, status, data):
        r = io.BytesIO(data)
        r.status = status
        self.client.getresponse.return_value = r
        return self.check(self.lock)

    def test_redirect(self):
        with self.assertRaisesRegex(ValueError, "Unexpected"):
            self.query(302, b"")
        self.client.request.assert_called_once()
        self.client.close.assert_called_once()

    def test_limit(self):
        with self.assertRaisesRegex(ValueError, "too large"):
            self.query(200, b"x" * (2 * 1024 * 1024 + 1))
        self.client.close.assert_called_once()

    def test_pin(self):
        for digest, expected in [("bd", 0), ("cc", 2)]:
            data = json.dumps(
                {
                    "tag_name": "v2",
                    "assets": [
                        {
                            "name": "SharedSetup-win-x64.zip",
                            "digest": "sha256:" + digest,
                        }
                    ],
                }
            ).encode()
            self.assertEqual(self.query(200, data), expected)
            self.assertEqual(self.factory.call_args.args[0], "api.github.com")
            self.assertTrue(self.factory.call_args.kwargs["context"].check_hostname)
