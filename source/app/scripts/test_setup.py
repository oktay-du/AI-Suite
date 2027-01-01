"""Desktop upgrade safety tests with temporary, invented settings."""

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import desktop_setup as setup


class Settings(unittest.TestCase):
    def setUp(self):
        base = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.old = base / "former version"
        self.root = base / "new version"
        for folder in (self.old, self.root):
            (folder / "qwen4-stack").mkdir(parents=True)
            (folder / "AI-Suite-WebUI.py").touch()
        self.file = self.old / setup.av.SETTINGS
        self.file.write_text(
            '{"routing":{"mode_switch_policy":"manual"},"custom":7,"language":"ar"}'
        )

    def test_preservation(self):
        before = self.file.read_bytes()
        result = setup.plan(self.root, self.old)
        data = json.loads(result[setup.av.SETTINGS])
        self.assertEqual(
            data,
            dict(
                json.loads(before),
                mode_switch_policy="manual",
                schema=1,
                qwen4_idle_seconds=60,
            ),
        )
        self.assertEqual(self.file.read_bytes(), before)
        self.assertFalse((self.root / setup.av.SETTINGS).exists())
        self.file.write_bytes(result[setup.av.SETTINGS])
        self.assertEqual(result, setup.plan(self.root, self.old))

    def test_unknown_schema(self):
        self.file.write_text('{"schema":99}')
        with self.assertRaises(setup.av.Stop):
            setup.plan(self.root, self.old)

    def test_target_and_nesting(self):
        for target in (self.old, self.old / "nested", self.old.parent):
            with self.assertRaises(setup.av.Stop):
                setup.plan(target, self.old)
        (self.root / setup.av.SETTINGS).touch()
        with self.assertRaises(setup.av.Stop):
            setup.plan(self.root, self.old)

    def test_bad_profiles(self):
        profile = self.old / setup.PROFILES[0]
        profile.parent.mkdir(parents=True)
        profile.write_text("[wrong]")
        with self.assertRaises(setup.av.Stop):
            setup.plan(self.root, self.old)

    def test_link(self):
        (self.old / setup.MODE).hardlink_to(self.file)
        with self.assertRaises(setup.av.Stop):
            setup.plan(self.root, self.old)

    def test_only_bundled_paths_move(self):
        for name in setup.PROFILES:
            target = self.root / name
            target.parent.mkdir(exist_ok=True, parents=True)
            target.write_bytes((setup.ROOT / name).read_bytes())
        changes = setup.prepare(self.root, None)
        for raw in changes.values():
            self.assertIn(str(self.root / "models").encode(), raw)
            self.assertNotIn(b"C:\\AI\\models\\", raw)
        source = self.old / setup.PROFILES[0]
        source.parent.mkdir(parents=True)
        source.write_bytes((self.root / setup.PROFILES[0]).read_bytes())
        self.assertEqual(
            setup.prepare(self.root, self.old)[setup.PROFILES[0]], source.read_bytes()
        )
