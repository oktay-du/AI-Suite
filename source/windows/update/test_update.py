"""Pure file tests. External apps are synthetic; no service or child process."""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import av_update as av
from build_update import archive, candidate


class Fixture:
    """Synthetic distinct layouts, never registered by production."""

    def __init__(self, app):
        self.app = app
        self.settings = app + " config.json"
        self.paths = (app + ".fixture", self.settings)

    def validate(self, root, m, files):
        av.require(m.get("fixture_only") is True, "FIXTURE")

    def migrate(self, body):
        obj = av.decode(body)
        obj.setdefault("schema", 1)
        return av.encode(obj)


def fake_package(adapter):
    app = adapter.app
    path = adapter.paths[0]
    m = {
        "schema": "AV-UPDATE-1",
        "app_id": app,
        "platform": "windows-x64",
        "version": "0-fixture",
        "revision": "synthetic",
        "build": "test",
        "no_start": True,
        "fixture_only": True,
        "files_manifest": "files.sha256",
        "entrypoints": {s: "test.txt" for s in av.PHASES},
        "config_schema": {"write": "1"},
        "accepted_base": {path: [av.sha(b"old")]},
    }
    files = {
        "app-update.json": av.encode(m),
        "test.txt": b"no executable",
        "payload/" + path: ("new-" + app).encode(),
    }
    files["files.sha256"] = av.filelist(files)
    return archive(files)


class Update(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pkg, cls.files, cls.m = candidate({"simulation": True})

    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.work = self.root / "Restore and check"
        self.suite = self.root / "Previous Suite Ä"
        self.old = {
            "profile_path": "Books with spaces",
            "provider": "alternative",
            "extra": {"future": [1, 2]},
            "qwen4_idle_seconds": 135,
        }
        self.entries = []
        self.adapters = {"suite": av.Suite()}
        for name in dict.fromkeys((*av.BASE, *av.PAYLOAD)):
            av.create(
                self.suite / name,
                self.files["payload/" + name]
                if name in av.PAYLOAD
                else b"# existing\n",
            )
        for name in ("models-omp.ini", "models-lu.ini", "models.ini"):
            av.create(
                self.suite / "models/llm/qwen4-35b-a3b" / name,
                b"[qwen4-35b-a3b-iq2s]\n[qwen4-vision]\n[botpsy-0.8b]\n",
            )
        av.create(self.suite / av.SETTINGS, av.encode(self.old))
        self.add("suite", self.suite, self.pkg, self.m["revision"])
        self.enterContext(
            patch("subprocess.Popen", side_effect=AssertionError("spawn"))
        )
        self.enterContext(patch("socket.socket", side_effect=AssertionError("network")))

    def add(self, app, root, data, rev):
        package = self.root / (app + ".zip")
        av.create(package, data)
        _, contents = av.unpack(data, av.sha(data), app)
        self.entries.append(
            dict(
                app_id=app,
                package=str(package),
                sha256=av.sha(data),
                files_sha256=av.sha(av.filelist(contents)),
                manifest_sha256=av.sha(contents["app-update.json"]),
                revision=rev,
                root=str(root),
            )
        )

    def group(self):
        return av.Group(
            self.entries, self.work, adapters=self.adapters, guard=lambda _: None
        )

    def five(self):
        for app in av.IDS[1:]:
            a = self.adapters[app] = Fixture(app)
            root = self.root / app
            av.create(root / a.paths[0], b"old")
            av.create(root / a.settings, av.encode(self.old))
            self.add(app, root, fake_package(a), "synthetic")
        return self.group()

    def stages(self, g):
        for phase in ("plan", "stage", "migrate", "migrate", "verify"):
            g.run(phase)

    def test_five_separate_adapters(self):
        g = self.five()
        self.stages(g)
        self.assertEqual(len(g.run("apply")["apps"]), 5)
        for app, a in self.adapters.items():
            cfg = av.decode(av.read(g.roots[app] / a.settings))
            self.assertEqual({k: cfg[k] for k in self.old}, self.old)
            self.assertEqual(cfg["schema"], 1)
        g.run("rollback")
        g.run("rollback")
        for app, a in self.adapters.items():
            self.assertEqual(av.read(g.roots[app] / a.settings), av.encode(self.old))

    def test_combined_invocation(self):
        g = self.five()
        r = g.sequence(apply=True)
        self.assertEqual([s["phase"] for s in r["phases"]], list(av.PHASES[:-1]))
        self.assertEqual(r["activation"], "withheld")
        g.run("rollback")

    def test_wrong_baseline_and_invalid_config_stops_group(self):
        g = self.five()
        (g.roots["dna"] / g.adapters["dna"].settings).write_bytes(b"not json")
        with self.assertRaisesRegex(av.Stop, "INVALID_JSON"):
            g.sequence(apply=True)
        self.assertFalse(self.work.exists())
        self.assertEqual(av.read(self.suite / av.SETTINGS), av.encode(self.old))

    def test_no_unreviewed_adapter(self):
        self.five()
        with self.assertRaisesRegex(av.Stop, "ADAPTER_NOT_REVIEWED"):
            av.Group(self.entries, self.work)

    def test_missing_optional_and_no_mutation(self):
        g = self.group()
        g.run("plan")
        self.assertFalse(self.work.exists())
        self.stages(g)
        self.assertEqual(av.read(self.suite / av.SETTINGS), av.encode(self.old))
        self.assertFalse((self.suite / av.PIN).exists())

    def test_wrong_port(self):
        (self.suite / av.SETTINGS).write_bytes(av.encode({"api_port": 7861}))
        with self.assertRaisesRegex(av.Stop, "API_PORT_CONFLICT"):
            self.group().run("plan")

    def test_bad_settings(self):
        for raw in (
            b'{"schema":1,"schema":1}',
            b'{"schema":9}',
            b'{"schema":true}',
            b'{"qwen4_idle_seconds":0}',
            b"[]",
            b'{"mode_switch_policy":"invalid"}',
        ):
            with self.assertRaises(av.Stop):
                av.Suite().migrate(raw)
        raw = b'\xef\xbb\xbf{ "schema":1, "extra":true }'
        self.assertEqual(av.Suite().migrate(raw), raw)

    def test_decimal_does_not_change(self):
        raw = (
            b'\xef\xbb\xbf{"other":{"schema":0},"x":0.123456789012345678901,"schema":0}'
        )
        data = av.Suite().migrate(raw)
        self.assertTrue(data.startswith(raw[:-2] + b"1,"))
        self.assertEqual(av.Suite().migrate(data), data)
        self.assertEqual(av.decode(av.Suite().migrate(b"{}"))["schema"], 1)

    def test_independent_hashes(self):
        for field in ("files_sha256", "manifest_sha256"):
            original = self.entries[0][field]
            self.entries[0][field] = "0" * 64
            with self.assertRaisesRegex(av.Stop, "HASH"):
                self.group()
            self.entries[0][field] = original

    def test_blocked_target(self):
        p = self.suite / av.SETTINGS
        p.chmod(0o400)
        try:
            with self.assertRaisesRegex(av.Stop, "TARGET_BLOCKED"):
                self.group().run("stage")
        finally:
            p.chmod(0o600)

    def test_interrupted_group(self):
        g = self.five()
        self.stages(g)
        real = av.replace

        def fault(path, data, expected):
            if path.name == "phi.fixture":
                raise KeyboardInterrupt()
            real(path, data, expected)

        with (
            patch.object(av, "replace", side_effect=fault),
            self.assertRaisesRegex(av.Stop, "FAILED_ROLLED_BACK"),
        ):
            g.run("apply")
        for app, a in self.adapters.items():
            self.assertEqual(av.read(g.roots[app] / a.settings), av.encode(self.old))
            if app != "suite":
                self.assertEqual(av.read(g.roots[app] / a.paths[0]), b"old")

    def test_corrupt_archive_and_identity(self):
        for data, app in ((self.pkg[:-10], "suite"), (self.pkg, "phi")):
            with self.assertRaises(av.Stop):
                av.unpack(data, av.sha(self.pkg), app)
        with self.assertRaises(av.zipfile.BadZipFile):
            av.unpack(b"broken", av.sha(b"broken"), "suite")

    def test_member_paths(self):
        for bad in (
            "../outside",
            "/root",
            "a/../../b",
            "x\\bad",
            "C:/file",
            "a:b",
            "NUL.txt",
            "file. ",
            "com1.txt",
            "update/APP-UPDATE.JSON",
            "UPDATE/av_update.py",
        ):
            bundle = archive(dict(self.files, **{bad: b"x"}))
            with self.assertRaises(av.Stop):
                av.unpack(bundle, av.sha(bundle), "suite")

    def test_local_code_drift(self):
        (self.suite / av.PAYLOAD[0]).write_bytes(b"# edited")
        with self.assertRaisesRegex(av.Stop, "LOCAL_CHANGE"):
            self.group().run("plan")

    def test_tamper_and_stale_backup(self):
        g = self.group()
        self.stages(g)
        (self.work / "after/suite" / av.SETTINGS).write_bytes(b"{}")
        with self.assertRaisesRegex(av.Stop, "STAGE_CHANGED"):
            g.run("apply")
        (self.suite / av.SETTINGS).write_bytes(b"{}")
        with self.assertRaisesRegex(av.Stop, "BASE_DRIFT"):
            g.run("verify")

    def test_decline_changed_after_install(self):
        g = self.group()
        self.stages(g)
        g.run("apply")
        (self.suite / av.SETTINGS).write_bytes(b"{}")
        with self.assertRaisesRegex(av.Stop, "ROLLBACK_CONFLICT"):
            g.run("rollback")

    def test_no_symlinks(self):
        p = self.suite / av.SETTINGS
        p.rename(p.with_suffix(".old"))
        p.symlink_to(p.with_suffix(".old"))
        with self.assertRaisesRegex(av.Stop, "LINK_BLOCKED"):
            self.group().run("stage")

    def test_inventory_reordered_or_missing(self):
        capture = self.root / "inventory.txt"
        av.create(
            self.suite / av.PIN,
            av.encode({"rtx": "NVIDIA Synthetic", "intel": "Intel Test"}),
        )
        av.create(
            capture, b"CUDA7: NVIDIA Synthetic (42 MiB)\nVulkan9: Intel Test (22 MiB)"
        )
        self.entries[0]["inventory"] = str(capture)
        self.assertEqual(
            self.group().run("plan")["apps"][0]["local_assignment"],
            "inventory_match_only",
        )
        capture.write_bytes(b"")
        with self.assertRaisesRegex(av.Stop, "DEVICE_MISMATCH"):
            self.group().run("plan")

    def test_blocked_by_guard(self):
        g = self.group()
        g.guard = lambda _: av.require(False, "LISTENER_PRESENT")
        with self.assertRaisesRegex(av.Stop, "LISTENER_PRESENT"):
            g.run("stage")
        self.assertFalse(self.work.exists())


if __name__ == "__main__":
    unittest.main()
