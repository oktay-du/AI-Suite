"""Synthetic desktop package fixtures. No signing key is retained and no network is used."""

import hashlib
import json
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace as Options
from unittest.mock import patch

import av_update as av
import windows_menu
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import suite_updates as app
import test_updater


class Matrix(unittest.TestCase):
    def setUp(self):
        self.key = Ed25519PrivateKey.generate()
        self.pub = self.key.public_key().public_bytes_raw().hex()
        self.exe = Path(app.__file__).with_name("AI-Suite.exe").read_bytes()
        self.repo = "example/project"
        self.asset = "AI-Suite-v1.10.0-Setup-Update-win-x64.exe"
        self.release = {
            "draft": False,
            "prerelease": False,
            "tag_name": "v1.10.0",
            "assets": [
                dict(
                    name=self.asset,
                    id=42,
                    size=1234567,
                    digest="sha256:" + "a" * 64,
                    browser_download_url="https://github.com/"
                    + self.repo
                    + "/releases/download/v1.10.0/"
                    + self.asset,
                )
            ],
        }

    def get(self, url, limit):
        return json.dumps(self.release).encode()

    def signed(self, **changes):
        metadata = dict(
            format="AV-WIN64-1",
            app="suite",
            version="1.10.0",
            sha256=hashlib.sha256(self.exe).hexdigest(),
        )
        metadata.update(changes)
        m = json.dumps(metadata).encode().ljust(256, b" ")
        data = self.exe + m + self.key.sign(m)
        plan = dict(size=len(data), version="1.10.0", digest=av.sha(data))
        return data, plan

    def test_valid(self):
        app.verify(*self.signed(), self.pub)
        self.assertEqual(app.offer(self.repo, self.get)["version"], "1.10.0")

    def test_wrong_product_or_digest(self):
        for wrong in (
            {"version": "1.10.1"},
            {"app": "other"},
            {"sha256": "a" * 64},
            {"format": "other"},
        ):
            with self.assertRaises(ValueError):
                app.verify(*self.signed(**wrong), self.pub)

    def test_signature(self):
        data, plan = self.signed()
        data = data[:-1] + bytes([data[-1] ^ 1])
        plan["digest"] = av.sha(data)
        with self.assertRaises(ValueError):
            app.verify(data, plan, self.pub)

    def test_asset_tag_must_match(self):
        self.release["tag_name"] = "v1.10.1"
        with self.assertRaises(LookupError):
            app.offer(self.repo, self.get)

    def test_current(self):
        for tag in (
            "v1.5.0",
            "v0.2.7",
            "v0.2.6",
            "v0.2.5",
            "v0.2.4",
            "v0.2.3",
            "v0.2.2",
            "v0.1.10",
        ):
            self.release["tag_name"] = tag
            self.assertIsNone(app.offer(self.repo, self.get))

    def test_missing_and_duplicate(self):
        for assets in (self.release["assets"] * 2, []):
            self.release["assets"] = assets
            with self.assertRaises(LookupError):
                app.offer(self.repo, self.get)

    def test_no_channel_is_local(self):
        self.assertIsNone(app.check(None, get=lambda *_: self.fail("network"))[1])

    def test_untrusted(self):
        for url in (
            "https://github.com.bad.invalid/a",
            "http://github.com",
            "https://user@github.com",
        ):
            with self.assertRaises(ValueError):
                app.allowed(url)
        self.release["prerelease"] = True
        with self.assertRaises(ValueError):
            app.offer(self.repo, self.get)

    def test_handoff_change_stops(self):
        source = (self.repo, self.pub)
        with (
            patch.object(app.os, "name", "nt"),
            patch.object(app, "channel", return_value=source),
            patch.object(app, "check", return_value=("new", {"different": True})),
            patch.object(
                app, "fetch", side_effect=AssertionError("No download on drift")
            ),
        ):
            with self.assertRaises(ValueError):
                app.handoff(source, {"id": 1}, None)

    def test_links_independent(self):
        opts = Options(desktop=False, start_menu=False)
        with patch.object(windows_menu, "shortcut", return_value="OK") as add:
            answers = iter(["", "j"])
            windows_menu.links("example", opts, True, ask=lambda _: next(answers))
            add.assert_called_once_with("example", False)


class MatrixOverlay(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        test_updater.Client.setUpClass()

    def setUp(self):
        self.c = test_updater.Client()
        self.c.setUp()
        self.addCleanup(self.c.doCleanups)
        for name in set(av.ADDITIONS) - set(av.BASE):
            (self.c.root / name).unlink()
        self.settings = (
            b'{"schema":1,"custom":"preserved","value":1.1234567890123456789}'
        )
        self.c.settings.write_bytes(self.settings)

    def test_add_and_restore(self):
        c = self.c
        c.invoke("--check")
        self.assertTrue(
            all(
                not (c.root / name).exists()
                for name in set(av.ADDITIONS) - set(av.BASE)
            )
        )
        c.invoke(answer="UPDATE")
        for name in set(av.ADDITIONS) - set(av.BASE):
            self.assertEqual((c.root / name).read_bytes(), c.files["payload/" + name])
        c.invoke("--rollback", answer="ROLLBACK")
        self.assertTrue(
            all(
                not (c.root / name).exists()
                for name in set(av.ADDITIONS) - set(av.BASE)
            )
        )
        self.assertEqual(c.settings.read_bytes(), self.settings)

    def test_collision(self):
        c = self.c
        path = c.root / "suite_matrix.css"
        path.write_text("user style")
        with self.assertRaisesRegex(av.Stop, "LOCAL_CHANGE"):
            c.invoke("--apply")
        self.assertEqual(path.read_text(), "user style")


class Preferences(unittest.TestCase):
    def setUp(self):
        import tempfile
        import threading

        import suite_matrix

        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "settings.json"
        self.raw = (
            b'\xef\xbb\xbf{\r\n "schema":1, "language":"en", "seed_default":731,'
            b'"extra":{"precise":1.1234567890123456789,"path":"D:\\\\AI","language":"en"},'
            b'"explicit_content":false\r\n}\r\n'
        )
        self.path.write_bytes(self.raw)
        self.save = suite_matrix.legacy_writer(
            dict(
                SETTINGS_FILE=self.path,
                _settings_lock=threading.Lock(),
                SEED_DEFAULT=42,
            )
        )

    def test_legacy_form_keeps_custom_seed(self):
        self.save(dict(language="de", explicit_content=False, seed_default=42))
        self.assertEqual(
            self.path.read_bytes(), self.raw[:-3] + b', "ui_language": "de"}\r\n'
        )

    def test_deliberate_seed_change(self):
        self.save(dict(seed_default=42))
        self.assertEqual(self.path.read_bytes(), self.raw.replace(b"731", b"42"))

    def test_only_catalog(self):
        self.save(dict(explicit_content=True))
        self.assertEqual(self.path.read_bytes(), self.raw.replace(b"false", b"true"))

    def test_extra_keys_and_new_file(self):
        for initial in [self.raw, b"{ }", None]:
            if initial is None:
                self.path.unlink()
            else:
                self.path.write_bytes(initial)
            self.save(dict(mode_switch_policy="manual"))
            self.assertEqual(
                json.loads(self.path.read_bytes())["mode_switch_policy"], "manual"
            )
            if initial == self.raw:
                self.assertIn(b"1.1234567890123456789", self.path.read_bytes())

    def test_invalid_file_stays_untouched(self):
        for raw in [b"", b"null", b'{"x":0,"x":1}', b'{"value":NaN}', b'{"broken":']:
            self.path.write_bytes(raw)
            with self.assertRaises(ValueError):
                self.save(dict(language="tr"))
            self.assertEqual(self.path.read_bytes(), raw)


class Translations(unittest.TestCase):
    def test_english_fallback_and_legacy_language(self):
        from suite_matrix import display_language

        self.assertEqual(display_language({}), "en")
        self.assertEqual(display_language({"ui_language": "unknown"}), "en")
        self.assertEqual(
            display_language({"language": "tr", "ui_language": "en"}), "tr"
        )
        self.assertEqual(
            display_language({"language": "de", "ui_language": "ar"}), "ar"
        )

    def test_complete_catalog(self):
        from suite_matrix import MESSAGES

        for key in (
            "Settings",
            "Interface language",
            "Check for updates",
            "Save settings",
            "Send",
        ):
            self.assertIn(key, MESSAGES)
        for key, translations in MESSAGES.items():
            self.assertEqual(set(translations), {"de", "tr", "ar"}, key)
            self.assertTrue(
                all(isinstance(x, str) and x.strip() for x in translations.values()),
                key,
            )

    def test_interface_only(self):
        from suite_matrix import language_change

        for code in ("en", "de", "tr", "ar", "fa"):
            self.assertEqual(
                language_change(code), dict(ui_language=code, language="en")
            )
        with self.assertRaises(ValueError):
            language_change("invalid")

    def test_previous_matrix_layout(self):
        self.assertNotIn("suite_locales.json", av.Suite(matrix_only=True).payload)
        self.assertIn("suite_locales.json", av.Suite().payload)
