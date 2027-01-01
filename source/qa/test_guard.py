"""Synthetic trees only. No target interpreter is run."""

import contextlib
import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app/scripts"))
import role_guard as g


def package(site, name, version):
    folder = site / name
    folder.mkdir(exist_ok=True)
    (folder / "__init__.py").write_text("raise RuntimeError('must never import')")
    info = site / f"{name}-{version}.dist-info"
    info.mkdir()
    (info / "METADATA").write_text(
        f"Metadata-Version: 2.1\nName: {name.replace('_', '-')}\nVersion: {version}\n\n"
    )


class Guard(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.top = Path(tmp.name).resolve() / "Prüfung Ä"
        self.base = self.top / "MSI"
        self.base.mkdir(parents=True)
        self.dll = self.base / "python314.dll"
        self.dll.write_bytes(b"synthetic DLL")
        python = self.base / "python.exe"
        python.write_bytes(b"synthetic base")
        self.cfg = {
            "base": {
                "exe": str(python),
                "sha256": g.digest(python),
                "dll_sha256": g.digest(self.dll),
            }
        }
        for role, pins in {
            "ai": {"torch": "2.17.0.dev20261228+cu135", "unsloth": "2024.8"},
            "training": {
                "torch": "2.14.1+cu132",
                "unsloth": "2026.12.17",
                "unsloth_zoo": "2026.12.14",
            },
        }.items():
            folder = self.top / role
            site = folder / "Lib/site-packages"
            site.mkdir(parents=True)
            exe = folder / "Scripts/python.exe"
            exe.parent.mkdir()
            exe.write_bytes(b"identical stub")
            cfg = folder / "pyvenv.cfg"
            cfg.write_text(
                f"home = {self.base}\ninclude-system-site-packages = false\n",
                encoding="utf-8",
            )
            self.cfg[role] = {
                "exe": str(exe),
                "sha256": g.digest(exe),
                "cfg_sha256": g.digest(cfg),
            }
            for name, version in pins.items():
                package(site, name, version)
        self.ai = self.top / "ai"
        self.site = self.ai / "Lib/site-packages"
        self.request = self.cfg["ai"]["exe"]
        self.file = self.top / "approval.json"
        self.file.write_text(json.dumps(self.cfg))
        self.pin = g.digest(self.file)

    def verify(self, role="ai"):
        return g.preflight(self.cfg, role, self.cfg[role]["exe"])

    def test_pins_both(self):
        self.assertEqual(self.cfg["ai"]["sha256"], self.cfg["training"]["sha256"])
        for role in ("ai", "training"):
            self.assertEqual(self.verify(role)[1], self.top / role)

    def test_unexpected_before_io(self):
        with (
            patch.object(g, "local") as access,
            patch.object(g.subprocess, "run") as call,
        ):
            for path in (
                "python",
                "../python.exe",
                r"\\remote\x\python.exe",
                self.cfg["training"]["exe"],
                self.request + " ",
            ):
                with self.assertRaises(ValueError):
                    g.preflight(self.cfg, "ai", path)
            access.assert_not_called()
            call.assert_not_called()

    def test_swapped_approval(self):
        self.cfg["ai"], self.cfg["training"] = self.cfg["training"], self.cfg["ai"]
        with self.assertRaises(ValueError):
            self.verify()

    def test_wrong_actual_prefix_or_dll(self):
        exe, root, base = self.verify()
        actual = [exe, root, base, base / "python.exe", self.site, self.dll]
        g.identity(exe, root, base, actual)
        for i, bad in enumerate(
            [
                self.cfg["training"]["exe"],
                self.top / "training",
                self.ai,
                exe,
                self.top / "training/Lib/site-packages",
                exe,
            ]
        ):
            with self.subTest(field=i), self.assertRaises(ValueError):
                g.identity(exe, root, base, actual[:i] + [bad] + actual[i + 1 :])

    def test_duplicate_torch(self):
        package(self.site, "torch", "2.14.1+cu132")
        with self.assertRaises(ValueError):
            self.verify()

    def test_extra_zoo(self):
        package(self.site, "unsloth_zoo", "2026.12.14")
        with self.assertRaises(ValueError):
            self.verify()

    def test_missing_zoo(self):
        (self.top / "training/Lib/site-packages/unsloth_zoo/__init__.py").unlink()
        with self.assertRaises(ValueError):
            self.verify("training")

    def test_wrong_cuda(self):
        info = next(self.site.glob("torch-*/METADATA"))
        info.write_text(info.read_text().replace("cu135", "cu132"))
        with self.assertRaises(ValueError):
            self.verify()

    def test_alias(self):
        link = self.top / "alias"
        link.symlink_to(self.ai, target_is_directory=True)
        self.cfg["ai"]["exe"] = str(link / "Scripts/python.exe")
        with self.assertRaises(ValueError):
            self.verify()

    def test_wrong_base(self):
        p = self.ai / "pyvenv.cfg"
        p.write_text(
            f"home = {self.ai}\ninclude-system-site-packages = false", encoding="utf-8"
        )
        self.cfg["ai"]["cfg_sha256"] = g.digest(p)
        with self.assertRaises(ValueError):
            self.verify()

    def test_inheritance(self):
        p = self.ai / "pyvenv.cfg"
        p.write_text(
            p.read_text(encoding="utf-8").replace("false", "true"), encoding="utf-8"
        )
        self.cfg["ai"]["cfg_sha256"] = g.digest(p)
        with self.assertRaises(ValueError):
            self.verify()

    def test_tampering(self):
        for p in (
            self.dll,
            self.base / "python.exe",
            self.ai / "pyvenv.cfg",
            Path(self.request),
        ):
            old = p.read_bytes()
            p.write_bytes(old + b"changed")
            with self.assertRaises(ValueError):
                self.verify()
            p.write_bytes(old)

    def test_policy_pin(self):
        self.assertEqual(g.policy(self.file, self.pin), self.cfg)
        self.file.write_text("{}")
        with self.assertRaises(ValueError):
            g.policy(self.file, self.pin)

    def test_override(self):
        (self.ai / "Scripts/python314._pth").touch()
        with self.assertRaises(ValueError):
            self.verify()

    def test_shadow_configuration(self):
        (self.ai / "Scripts/pyvenv.cfg").write_bytes(b"unexpected")
        with self.assertRaises(ValueError):
            self.verify()

    def test_no_fallback_or_inherited_environment(self):
        exe, _, base = self.verify()
        with (
            patch.object(g, "system_directory", return_value=self.top),
            patch.object(g.subprocess, "run") as call,
            contextlib.redirect_stdout(io.StringIO()) as out,
        ):
            for status, output, error in [
                (0, b"PASS training", b""),
                (0, b"PASS ai", b"fallback"),
                (1, b"PASS ai", b""),
            ]:
                call.return_value = subprocess.CompletedProcess(
                    [], status, output, error
                )
                with self.assertRaises(ValueError):
                    g.launch(str(self.file), self.pin, "ai", exe, base)
            self.assertEqual(call.call_count, 3)
            self.assertEqual(out.getvalue(), "")
            call.return_value = subprocess.CompletedProcess([], 0, b"PASS ai\r\n", b"")
            g.launch(str(self.file), self.pin, "ai", exe, base)
            self.assertEqual(out.getvalue(), "PASS ai\n")
            args, kw = call.call_args
            self.assertEqual(args[0][:4], [str(exe), "-sP", "-S", "-B"])
            self.assertEqual(kw["cwd"], base)
            self.assertEqual(set(kw["env"]), {"SystemRoot", "PATH", "PYTHON_JIT"})
            self.assertEqual(kw["env"]["PYTHON_JIT"], "1")

    def test_live_cpython(self):
        import os

        code = (
            "import sys,runpy; "
            "guard=runpy.run_path(sys.argv[1]); "
            "guard['runtime'](); print('ok')"
        )
        for setting in ("1", "0"):
            env = {k: os.environ[k] for k in ("PATH", "SystemRoot") if k in os.environ}
            env["PYTHON_JIT"] = setting
            r = subprocess.run(
                [sys.executable, "-sP", "-S", "-B", "-c", code, g.__file__],
                capture_output=True,
                env=env,
                timeout=10,
            )
            if setting == "1":
                self.assertEqual(
                    (r.returncode, r.stdout.strip(), r.stderr), (0, b"ok", b"")
                )
            else:
                self.assertNotEqual(r.returncode, 0)
                self.assertIn(b"ValueError: DENIED", r.stderr)

    def test_role_from_caller_not_environment(self):
        env = {
            "SUITE_PYTHON": self.request,
            "SUITE_UNSLOTH_PYTHON": self.cfg["training"]["exe"],
        }
        with (
            patch.dict(g.os.environ, env, clear=True),
            patch.object(g, "launch") as launch,
        ):
            args = ["check", str(self.file), self.pin]
            for role in ("ai", "training"):
                self.assertEqual(g.selection([*args, role])[1], self.top / role)
            g.os.environ["SUITE_PYTHON"] = env["SUITE_UNSLOTH_PYTHON"]
            with self.assertRaises(ValueError):
                g.selection([*args, "ai"])
            del g.os.environ["SUITE_PYTHON"]
            with self.assertRaises(KeyError):
                g.selection([*args, "ai"])
            launch.assert_not_called()

    @unittest.skipUnless(sys.platform == "linux", "Linux CPython copies only")
    def test_live_identical_copies(self):
        import shutil

        base = Path(sys._base_executable).resolve()
        copies = []
        for label in ("one", "two"):
            root = self.top / label
            exe = root / "bin/python"
            exe.parent.mkdir(parents=True)
            shutil.copy2(base, exe)
            (root / "pyvenv.cfg").write_text(
                f"home = {base.parent}\ninclude-system-site-packages = false\n"
            )
            copies.append(exe)
        self.assertEqual(g.digest(copies[0]), g.digest(copies[1]))
        self.assertEqual(g.digest(copies[0]), g.digest(base))
        code = (
            "import sys,runpy,pathlib; guard=runpy.run_path(sys.argv[1]); "
            "guard['runtime'](); p=pathlib.Path(sys.argv[2]); "
            "guard['match_paths']((sys.executable,sys.prefix,sys.base_prefix),"
            "(p,p.parents[1],pathlib.Path(sys.argv[3]))); print('ok')"
        )
        for actual, expected in ((0, 0), (1, 1), (1, 0), (0, 1)):
            with self.subTest(actual=actual, expected=expected):
                proc = subprocess.run(
                    [
                        str(copies[actual]),
                        "-sP",
                        "-S",
                        "-B",
                        "-c",
                        code,
                        g.__file__,
                        str(copies[expected]),
                        sys.base_prefix,
                    ],
                    cwd=self.top,
                    env={"PYTHON_JIT": "1"},
                    capture_output=True,
                    timeout=10,
                )
                if actual == expected:
                    self.assertEqual(
                        (proc.returncode, proc.stdout.strip(), proc.stderr),
                        (0, b"ok", b""),
                    )
                else:
                    self.assertNotEqual(proc.returncode, 0)
                    self.assertIn(b"ValueError: DENIED", proc.stderr)

    def test_windows_child_simulated(self):
        import ctypes
        from types import SimpleNamespace

        exe, root, base = self.verify()

        def locate(handle, buf, size):
            self.assertEqual(handle.value, 17)
            buf.value = str(self.dll)
            return len(buf.value)

        api = SimpleNamespace(kernel32=SimpleNamespace(GetModuleFileNameW=locate, GetDriveTypeW=lambda _: 3))
        with (
            patch.object(ctypes, "windll", api, create=True),
            patch.object(sys, "dllhandle", 17, create=True),
            patch.object(sys, "executable", str(exe)),
            patch.object(sys, "prefix", str(root)),
            patch.object(sys, "base_prefix", str(base)),
            patch.object(sys, "_base_executable", str(base / "python.exe")),
            patch.object(g.sysconfig, "get_platform", return_value="win-amd64") as arch,
            patch.object(g.sysconfig, "get_path", return_value=str(self.site)),
            patch.object(g.sysconfig, "get_config_var", return_value=0) as free,
            patch.object(sys, "_jit", SimpleNamespace(is_enabled=lambda: True)),
            patch.object(sys, "_is_gil_enabled", return_value=True) as gil,
        ):
            g.child(exe, root, base)
            with patch.object(sys, "prefix", str(self.top / "training")):
                with self.assertRaises(ValueError):
                    g.child(exe, root, base)
            arch.return_value = "win-arm64"
            with self.assertRaises(ValueError):
                g.child(exe, root, base)
            arch.return_value = "win-amd64"
            free.return_value = 1
            with self.assertRaises(ValueError):
                g.child(exe, root, base)
            free.return_value = 0
            gil.return_value = False
            with self.assertRaises(ValueError):
                g.child(exe, root, base)

    def test_same_file_alias(self):
        other = Path(self.cfg["training"]["exe"])
        other.unlink()
        other.hardlink_to(self.request)
        with self.assertRaises(ValueError):
            self.verify()

    def test_rogue_package_module(self):
        (self.site / "unsloth_zoo.py").write_text("raise RuntimeError('never import')")
        with self.assertRaises(ValueError):
            self.verify()

    def test_recheck_in_child(self):
        args = ["_child", str(self.file), self.pin, "ai", self.request]
        self.assertEqual(g.selection(args)[1], self.ai)
        self.dll.write_bytes(b"changed after parent approval")
        with self.assertRaises(ValueError):
            g.selection(args)

    def test_cli_no_paths(self):
        result = subprocess.run(
            [
                sys.executable,
                "-I",
                "-S",
                "-B",
                g.__file__,
                "check",
                str(self.file),
                "bad",
                "ai",
            ],
            capture_output=True,
            timeout=5,
        )
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stdout, b"")
        self.assertEqual(result.stderr.strip(), b"DENIED")


if __name__ == "__main__":
    unittest.main(verbosity=2)
