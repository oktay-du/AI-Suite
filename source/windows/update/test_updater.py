"""Offline channel, settings, selection and journal tests. No real endpoints."""

import base64
import io
import os
import tempfile
import unittest
import zipfile
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

import av_update as av
import channel as ch
import onefile
import updater as up
from build_update import candidate


class Client(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data, cls.files, cls.manifest = candidate({"test": True})
        cls.meta = ch.describe(cls.data, up.TAG)

    def setUp(self):
        self.temp = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.root = self.temp / "Check with Unicode Ä"
        self.program = self.temp / "Generic.pyz"
        self.program.write_bytes(onefile.build(self.data))
        self.guard = lambda roots: None
        self.out = self.enterContext(redirect_stdout(io.StringIO()))
        self.enterContext(
            patch.dict(os.environ, {"LOCALAPPDATA": str(self.temp / "Local")})
        )
        self.enterContext(
            patch("subprocess.Popen", side_effect=AssertionError("process"))
        )
        self.enterContext(patch("socket.socket", side_effect=AssertionError("network")))
        for name in set(av.BASE) - set(av.PAYLOAD):
            av.create(self.root / name, b"# unchanged\n")
        for name in av.PAYLOAD:
            av.create(self.root / name, self.files["payload/" + name])
        for name in ("models-omp.ini", "models-lu.ini", "models.ini"):
            av.create(
                self.root / "models/llm/qwen4-35b-a3b" / name,
                b"[qwen4-35b-a3b-iq2s]\n[qwen4-vision]\n[botpsy-0.8b]\n",
            )
        self.settings = self.root / av.SETTINGS

    def invoke(self, *args, answer=""):
        return up.run(
            ["--root", str(self.root), *args],
            program=self.program,
            guard=self.guard,
            ask=lambda _: answer,
        )

    def test_private_legacy_scripts_survive_update_and_rollback(self):
        # Neither parse nor execute pre-existing private scripts at these names.
        old = b"raise AssertionError('private script must not run')\r\n"
        self.settings.write_bytes(
            av.encode(dict(av.Suite.defaults(), language="de", vault_path="example"))
        )
        settings = self.settings.read_bytes()
        for legacy, active in av.LEGACY_TOOLS.items():
            self.assertNotIn(legacy, av.PAYLOAD)
            self.assertIn(legacy, av.Suite(v026=True).payload)
            (self.root / legacy).write_bytes(old)
            (self.root / active).unlink()
        self.invoke("--check")
        self.invoke(answer="")
        for legacy, active in av.LEGACY_TOOLS.items():
            self.assertEqual((self.root / legacy).read_bytes(), old)
            self.assertFalse((self.root / active).exists())
        self.invoke(answer="UPDATE")
        for legacy, active in av.LEGACY_TOOLS.items():
            self.assertEqual((self.root / legacy).read_bytes(), old)
            self.assertEqual(
                (self.root / active).read_bytes(), self.files["payload/" + active]
            )
        self.assertEqual(self.settings.read_bytes(), settings)
        self.invoke("--check")
        self.assertIn("Keine Änderung erforderlich", self.out.getvalue())
        self.invoke("--rollback", answer="ZURUECK")
        for legacy, active in av.LEGACY_TOOLS.items():
            self.assertEqual((self.root / legacy).read_bytes(), old)
            self.assertFalse((self.root / active).exists())
        self.assertEqual(self.settings.read_bytes(), settings)

    def test_all_managed_conflicts_fail_closed(self):
        names = list(av.LEGACY_TOOLS.values()) + ["Start-AI-Suite.py"]
        for name in names:
            (self.root / name).write_bytes(b"# local edit")
        with self.assertRaisesRegex(av.Stop, "LOCAL_CHANGE"):
            self.invoke("--apply")
        self.assertFalse(self.settings.exists())
        self.assertFalse(up.home().exists())
        for name in names:
            self.assertEqual((self.root / name).read_bytes(), b"# local edit")
            self.assertIn(
                "Unbekannter lokaler Dateistand: " + name, self.out.getvalue()
            )

    def test_synthetic_previous_installation(self):
        import configparser

        import build_update

        old = b"# approved test predecessor\n"
        target = av.ORIGINAL[0]
        (self.root / target).write_bytes(old)
        baseline = {name: [] for name in av.PAYLOAD}
        baseline[target] = [av.sha(old)]
        original_read = build_update.read

        def synthetic(path):
            return (
                av.encode(baseline)
                if path.name == "bases.json"
                else original_read(path)
            )

        with patch.object(build_update, "read", side_effect=synthetic):
            package, files, _ = candidate({"simulation": True})
        self.program.write_bytes(onefile.build(package))
        previous = av.encode(
            {
                "schema": 0,
                "qwen4": {"idle_seconds": 137},
                "vault_path": "Demo Ä folder",
                "future": {"unknown": [2, 7]},
            }
        )
        self.settings.write_bytes(previous)
        folder = Path("models/llm/qwen4-35b-a3b")
        for name in ("models-omp.ini", "models-lu.ini", "models.ini"):
            template = Path(__file__).resolve().parents[1] / folder / name
            source = template.read_text(encoding="utf-8-sig")
            parsed = configparser.ConfigParser(interpolation=None, delimiters=("=",))
            parsed.read_string("[header]\n" + source)
            names = set(parsed.sections()) - {"header"}
            self.assertEqual(len(names), 14)
            self.assertIn("botpsy-0.8b", names)
            self.assertTrue(all(parsed[n]["load-on-startup"] == "false" for n in names))
            (self.root / folder / name).write_bytes(template.read_bytes())
        for path in (
            "Demo Ä folder/note.md",
            "Desktop/Suite.lnk",
            "helpers/Jarvis.txt",
        ):
            av.create(self.root / path, b"synthetic")

        def snapshot():
            return {
                p.relative_to(self.root).as_posix(): av.sha(p.read_bytes())
                for p in self.root.rglob("*")
                if p.is_file()
            }

        before = snapshot()
        self.invoke(answer="UPDATE")
        after = snapshot()
        self.assertEqual(
            {key for key in before if before[key] != after[key]}, {target, av.SETTINGS}
        )
        self.assertEqual(after[target], av.sha(files["payload/" + target]))
        config = av.decode(self.settings.read_bytes())
        self.assertEqual(config["qwen4_idle_seconds"], 137)
        self.assertEqual(config["future"], {"unknown": [2, 7]})
        self.invoke(answer="UPDATE")
        self.assertEqual(snapshot(), after)
        self.assertEqual(len(list(up.home().glob("*/run-*"))), 1)
        self.invoke("--rollback", answer="ROLLBACK")
        self.assertEqual(snapshot(), before)
        real = av.replace

        def interrupt(path, data, expected):
            if path == self.settings and data != previous:
                raise KeyboardInterrupt()
            real(path, data, expected)

        with (
            patch.object(av, "replace", side_effect=interrupt),
            self.assertRaises(av.Stop),
        ):
            self.invoke(answer="UPDATE")
        self.assertEqual(snapshot(), before)

    def test_preview_and_decline(self):
        self.invoke("--check")
        self.invoke()
        self.assertFalse(self.settings.exists())
        self.assertFalse(up.home().exists())

    def test_initial_config_and_undo(self):
        self.invoke(answer="UPDATE")
        self.assertEqual(av.decode(self.settings.read_bytes()), av.Suite.defaults())
        self.invoke(answer="UPDATE")
        self.assertEqual(len(list(up.home().glob("*/run-*"))), 1)
        self.invoke("--rollback", answer="ROLLBACK")
        self.assertFalse(self.settings.exists())

    def test_nested_bom_and_raw_numbers(self):
        data = b'\xef\xbb\xbf{"schema":0,"routing":{"dynamic_devices":false},"qwen4":{"idle_seconds":72},"ports":{"api":9999},"unknown":1.23456789012345678901234,"provider":"private-choice"}'
        self.settings.write_bytes(data)
        self.invoke(answer="UPDATE")
        cfg = av.decode(av.read(self.settings))
        self.assertEqual(
            (cfg["schema"], cfg["qwen4_idle_seconds"], cfg["api_port"]), (1, 72, 9999)
        )
        self.assertFalse(cfg["dynamic_devices"])
        self.assertIn(b"1.23456789012345678901234", self.settings.read_bytes())
        self.assertNotIn("private-choice", self.out.getvalue())
        self.invoke("--rollback", answer="ROLLBACK")
        self.assertEqual(self.settings.read_bytes(), data)

    def test_config_conflicts(self):
        for cfg in (
            {"qwen4_idle_seconds": 33, "qwen4": {"idle_seconds": 50}},
            {"ports": {"api": 7861}},
            {"routing": {"dynamic_devices": "false"}},
        ):
            self.settings.write_bytes(av.encode(cfg))
            with self.assertRaises(av.Stop):
                self.invoke(answer="UPDATE")
            self.assertEqual(self.settings.read_bytes(), av.encode(cfg))

    def test_unchanged_files_keep_timestamp(self):
        before = [(self.root / name).stat().st_mtime_ns for name in av.PAYLOAD]
        self.invoke(answer="UPDATE")
        self.assertEqual(
            before, [(self.root / name).stat().st_mtime_ns for name in av.PAYLOAD]
        )

    def test_external_change_after_preview(self):
        def change(_):
            self.settings.write_bytes(b'{"schema":1}')
            return "UPDATE"

        with self.assertRaisesRegex(av.Stop, "PREVIEW_CHANGED"):
            up.run(
                ["--root", str(self.root)],
                program=self.program,
                guard=self.guard,
                ask=change,
            )
        self.assertEqual(self.settings.read_bytes(), b'{"schema":1}')

    def test_different_locations(self):
        self.assertEqual(up.discover(None, [self.root, self.root]), self.root)
        with self.assertRaisesRegex(av.Stop, "NO_INSTALLATION"):
            up.discover(None, [self.temp])
        for name in up.MARKERS:
            av.create(self.temp / name, b"# dummy")
        with self.assertRaisesRegex(av.Stop, "MULTIPLE_INSTALLATIONS"):
            up.discover(None, [self.temp, self.root])
        self.assertEqual(up.discover(self.root, [self.temp]), self.root)

    def test_private_hint_is_separate(self):
        hint = self.temp / "local.py"
        hint.write_bytes(b"def locations():return []\n")
        with zipfile.ZipFile(self.program) as z:
            self.assertNotIn("laptop_local.py", z.namelist())
        with zipfile.ZipFile(io.BytesIO(onefile.build(self.data, private=hint))) as z:
            self.assertEqual(z.read("laptop_local.py"), hint.read_bytes())
        with self.assertRaises(av.Stop):
            onefile.build(self.data, private=hint, channel={"test": True})

    def reject_online(self, *args):
        with (
            patch.object(ch, "latest") as load,
            redirect_stderr(io.StringIO()),
            self.assertRaises(SystemExit) as err,
        ):
            self.invoke(*args)
        self.assertEqual(err.exception.code, 2)
        load.assert_not_called()
        self.assertFalse(self.settings.exists())
        self.assertFalse(up.home().exists())

    def test_no_connection_in_private_build(self):
        self.reject_online("--connect", "sample/project", "f" * 64)

    def test_no_channel(self):
        self.reject_online("--github")

    def test_existing_pin_preserved_offline(self):
        base = up.home() / av.sha(str(self.root).encode())[:24]
        pin = base / "trusted-channel.json"
        content = av.encode({"repository": "example/project", "public_key": "f" * 64})
        av.create(pin, content)
        with patch.object(ch, "latest") as load:
            self.invoke("--apply")
            self.assertTrue(self.settings.exists())
            self.invoke("--rollback", answer="ZURUECK")
            self.assertFalse(self.settings.exists())
            load.assert_not_called()
        self.assertEqual(pin.read_bytes(), content)

    def test_prohibited_redirects(self):
        for url in (
            "http://github.com/x",
            "https://github.com.other.invalid/x",
            "https://test@github.com/x",
            "file:///demo",
            "https://127.0.0.1/x",
        ):
            with self.assertRaises(av.Stop):
                ch.safe_url(url)

    def test_replayed_version(self):
        self.invoke(answer="UPDATE")
        folder = next(up.home().glob("*/run-*"))
        info = av.decode(av.read(folder / "receipt.json"))
        for changed, reason in (
            ({"tag": "v1.9.1"}, "DOWNGRADE_BLOCKED"),
            ({"sha256": "0" * 64}, "REUSED_TAG"),
        ):
            (folder / "receipt.json").write_bytes(av.encode(dict(info, **changed)))
            with self.assertRaisesRegex(av.Stop, reason):
                self.invoke("--check")


class SignedRelease(unittest.TestCase):
    def setUp(self):
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

        self.key = Ed25519PrivateKey.generate()
        self.channel = dict(
            repository="example/project",
            public_key=self.key.public_key().public_bytes_raw().hex(),
        )
        self.data = candidate({"fixture": True})[0]
        self.tag = up.TAG
        self.base = (
            "https://github.com/example/project/releases/download/" + self.tag + "/"
        )
        self.info = dict(
            tag_name=self.tag,
            draft=False,
            prerelease=False,
            assets=[
                dict(name=x, browser_download_url=self.base + x)
                for x in (ch.PACKAGE, ch.META)
            ],
        )
        self.descriptor = dict(
            ch.describe(self.data, self.tag), repository=self.channel["repository"]
        )
        self.sign()
        self.seen = []

    def sign(self):
        sig = self.key.sign(ch.canonical(self.descriptor))
        self.signed = dict(self.descriptor, signature=base64.b64encode(sig).decode())

    def get(self, url, limit):
        self.seen.append(url)
        return {
            "https://api.github.com/repos/example/project/releases/latest": av.encode(
                self.info
            ),
            self.base + ch.META: av.encode(self.signed),
            self.base + ch.PACKAGE: self.data,
        }[url]

    def test_latest_stable(self):
        desc, raw = ch.latest(self.channel, up.TAG, self.get)
        self.assertEqual((desc, raw), (self.descriptor, self.data))
        self.assertEqual(len(self.seen), 3)

    def test_bad_signature_stops_before_package(self):
        self.signed["size"] += 1
        with self.assertRaisesRegex(av.Stop, "BAD_RELEASE_SIGNATURE"):
            ch.latest(self.channel, up.TAG, self.get)
        self.assertEqual(len(self.seen), 2)

    def test_bad_download(self):
        self.data = self.data[:-1]
        with self.assertRaisesRegex(av.Stop, "PACKAGE_HASH"):
            ch.latest(self.channel, up.TAG, self.get)

    def test_wrong_identity(self):
        self.descriptor["app_id"] = "other"
        self.sign()
        with self.assertRaisesRegex(av.Stop, "WRONG_RELEASE"):
            ch.latest(self.channel, up.TAG, self.get)

    def test_untrusted_key(self):
        self.channel["public_key"] = "a" * 64
        with self.assertRaisesRegex(av.Stop, "BAD_RELEASE_SIGNATURE"):
            ch.latest(self.channel, up.TAG, self.get)

    def test_wrong_destination(self):
        self.info["assets"][0]["browser_download_url"] = "https://other.invalid/example"
        with self.assertRaisesRegex(av.Stop, "UNEXPECTED_ASSET"):
            ch.latest(self.channel, up.TAG, self.get)

    def test_prerelease_and_older_version(self):
        with self.assertRaisesRegex(av.Stop, "DOWNGRADE_BLOCKED"):
            ch.latest(self.channel, "v2.0.0", self.get)
        self.info["prerelease"] = True
        with self.assertRaisesRegex(av.Stop, "NOT_STABLE"):
            ch.latest(self.channel, up.TAG, self.get)
