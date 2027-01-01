"""Private offline contract tests. No registry writes, listeners or device probes."""

import contextlib
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

APP = Path(__file__).resolve().parents[1] / "app"
sys.path[:0] = [str(APP / "scripts"), str(APP / "qwen4-stack"), str(APP)]
import role_guard as guard
import runtime_select as selector
import suite_astra_support as memory
import suite_operations as operations
import suite_v3 as api


def example():
    return dict(
        schema=3,
        python="3.14.11",
        gil=True,
        jit=True,
        base=dict(exe=r"C:\Base\python.exe", sha256="0" * 64, dll_sha256="1" * 64),
        ai=dict(
            exe=r"C:\KI Ä\Scripts\python.exe",
            sha256="2" * 64,
            cfg_sha256="3" * 64,
            torch="2.17.0.dev20261228+cu135",
            cuda="13.5",
        ),
        training=dict(
            exe=r"C:\Train\Scripts\python.exe",
            sha256="2" * 64,
            cfg_sha256="4" * 64,
            torch="2.14.1+cu132",
            cuda="13.2",
            unsloth="2026.12.17",
            unsloth_zoo="2026.12.14",
        ),
    )


class Registry(unittest.TestCase):
    def setUp(self):
        self.doc = example()
        self.reg = SimpleNamespace(
            HKEY_LOCAL_MACHINE=1,
            KEY_QUERY_VALUE=2,
            KEY_WOW64_64KEY=256,
            OpenKey=Mock(side_effect=lambda *a: contextlib.nullcontext(27)),
            REG_SZ=1,
            QueryValueEx=Mock(return_value=(json.dumps(self.doc), 1)),
        )
        self.enterContext(patch.dict(sys.modules, winreg=self.reg))
        self.enterContext(patch.object(sys, "platform", "win32"))
        self.enterContext(patch.dict(os.environ, {}, clear=True))
        self.enterContext(patch.object(sys, "_suite_v3_verified", None, create=True))

    def test_exact_key(self):
        self.assertEqual(api.machine(), ("approved", self.doc))
        self.reg.OpenKey.assert_called_once_with(
            1, r"SOFTWARE\App-Verbund\SharedSetup\v3", 0, 258
        )
        self.reg.QueryValueEx.assert_called_once_with(27, "PythonApproval")
        self.assertEqual(
            api.status(),
            dict(
                schema=3,
                appId="suite",
                roles=["ai", "training"],
                approval="approved",
                verified=False,
            ),
        )
        self.assertNotIn("Scripts", json.dumps(api.report()))

    def test_each_field_is_required(self):
        for scope in ("base", "ai", "training", None):
            for key in list(self.doc[scope] if scope else self.doc) + ["extra"]:
                doc = example()
                target = doc[scope] if scope else doc
                if key == "extra":
                    target[key] = False
                else:
                    del target[key]
                with self.subTest(scope=scope, key=key), self.assertRaises(ValueError):
                    api.decode(json.dumps(doc))

    def test_malformed(self):
        for raw in (
            None,
            [],
            "{}",
            '{"schema":3,' + json.dumps(self.doc)[1:],
            "[" * 3000,
            " " * 131073,
        ):
            self.reg.QueryValueEx.return_value = (raw, 1)
            self.assertEqual(api.machine(), ("invalid", None))
        self.reg.QueryValueEx.return_value = (json.dumps(self.doc), 2)
        self.assertEqual(api.machine(), ("invalid", None))

    def test_values(self):
        for key, v in (
            ("schema", 3.0),
            ("gil", 1),
            ("jit", False),
            ("python", "3.14.10"),
        ):
            with self.assertRaises(ValueError):
                api.decode(json.dumps(dict(self.doc, **{key: v})))
        for role in api.PINS:
            for field in self.doc[role]:
                bad = example()
                bad[role][field] = "F" * 64
                with self.assertRaises(ValueError):
                    api.decode(json.dumps(bad))
        for path in (
            r"\\server\share\Scripts\python.exe",
            r"C:\..\Scripts\python.exe",
            r"C:\NUL\Scripts\python.exe",
            r"C:\train\scripts\python.exe",
            r"C:\dir.\Scripts\python.exe",
            "C:\ud800",
        ):
            bad = example()
            bad["ai"]["exe"] = path
            with self.assertRaises(ValueError):
                api.decode(json.dumps(bad))

    def test_denial_never_uses_local_pin(self):
        for error in (PermissionError, OSError, ValueError):
            self.reg.OpenKey.side_effect = error
            with (
                patch.dict(os.environ, SUITE_PYTHON="untrusted"),
                patch.object(guard, "local") as local,
                self.assertRaises(PermissionError),
            ):
                guard.authorize("ai")
            local.assert_not_called()
            self.assertEqual(api.status()["approval"], "invalid")

    def test_missing_and_v2(self):
        self.reg.OpenKey.side_effect = FileNotFoundError
        self.assertEqual(api.status()["approval"], "missing")
        with (
            patch.dict(os.environ, SUITE_PYTHON="x"),
            patch.object(
                guard, "local", return_value=Mock(read_text=lambda _: "a" * 64)
            ),
            patch.object(guard, "policy", return_value={}),
            patch.object(guard, "preflight", return_value=("x", "y", "z")),
        ):
            self.assertEqual(guard.authorize("ai"), ("x", "v2-" + "a" * 64))
            with self.assertRaises(PermissionError):
                guard.authorize("ai", machine_only=True)
            with self.assertRaises(PermissionError):
                guard.authorize("ai", final=True, expected="v3-" + "a" * 64)
            self.assertFalse(api.status()["verified"])

    def test_receipt_requires_valid_child(self):
        with (
            patch.object(guard, "preflight", return_value=("x", "y", "z")),
            patch.object(guard, "child") as child,
        ):
            _, binding = guard.authorize("training")
            self.assertFalse(api.status()["verified"])
            with self.assertRaises(PermissionError):
                guard.authorize("training", final=True, expected="wrong")
            child.assert_not_called()
            guard.authorize("training", final=True, expected=binding)
            child.assert_called_once_with("x", "y", "z")
            self.assertTrue(api.status()["verified"])
            with patch.object(os, "getpid", return_value=-1):
                self.assertFalse(api.status()["verified"])
            self.doc["base"]["sha256"] = "9" * 64
            self.reg.QueryValueEx.return_value = json.dumps(self.doc), 1
            self.assertFalse(api.status()["verified"])
            with self.assertRaises(PermissionError):
                guard.authorize("training", final=True, expected=binding)

    def test_foreign_override_and_jit(self):
        for env in (dict(SUITE_PYTHON="bad"), dict(SUITE_JIT="0")):
            with (
                patch.dict(os.environ, env),
                patch.object(guard, "local") as local,
                self.assertRaises(PermissionError),
            ):
                guard.authorize("ai")
            local.assert_not_called()

    def test_bundled_survives_invalid(self):
        self.reg.OpenKey.side_effect = PermissionError
        self.assertEqual(
            api.worker_command("job", selector.BUNDLED), [str(selector.BUNDLED), "job"]
        )
        with self.assertRaises(PermissionError):
            api.worker_command("job", "arbitrary")

    def test_worker_mismatch(self):
        with (
            patch.object(selector, "role_python", return_value=("exe", "binding")),
            patch.object(selector.runpy, "run_path") as launch,
        ):
            for role, path in (
                ("ai", "suite_unsloth_worker.py"),
                ("training", "suite-api.py"),
                ("ai", "untrusted.py"),
            ):
                with self.assertRaisesRegex(SystemExit, "ROLE_DENIED"):
                    selector.role_process(
                        role, "binding", [str(APP / "qwen4-stack" / path)]
                    )
            launch.assert_not_called()


class Interfaces(unittest.TestCase):
    def test_cli_and_gui(self):
        import suite_matrix

        data = json.loads(
            subprocess.check_output(
                [sys.executable, "-B", str(APP / "suite.py"), "--system"]
            )
        )
        self.assertEqual(data, suite_matrix.system_status())
        self.assertEqual(data, selector.public_status())
        if sys.platform == "linux":
            self.assertEqual(data["sharedSetupV3"]["approval"], "unsupported")
        self.assertFalse(data["sharedSetupV3"]["verified"])

    def test_orchestrator_auth(self):
        import orchestrator

        endpoint = SimpleNamespace(
            authorized=Mock(return_value=False), reply=Mock(), path="/v1/capabilities"
        )
        orchestrator.H.do_GET(endpoint)
        endpoint.reply.assert_not_called()
        endpoint.authorized.return_value = True
        orchestrator.H.do_GET(endpoint)
        endpoint.reply.assert_called_once_with(200, api.report())

    def test_memory_boundary(self):
        with (
            tempfile.TemporaryDirectory() as folder,
            patch.object(memory, "MEMORY_DB", Path(folder) / "db"),
            patch.object(subprocess, "run") as call,
            patch.dict(
                os.environ,
                SUITE_API_TOKEN="private",
                HF_TOKEN="private",
                MNEMOPI_DB="private",
            ),
        ):
            for action, text in (
                ("recall", "api key: fake_secret_value"),
                ("delete", "x"),
                ("remember", "a\0b"),
                ("remember", None),
            ):
                self.assertFalse(memory.memory(action, text)["ok"])
            call.assert_not_called()
            call.return_value.stdout = '{"ok":true}'
            self.assertTrue(memory.memory("remember", "test")["ok"])
            self.assertNotIn("private", call.call_args.kwargs["env"].values())
            self.assertNotIn("test", call.call_args.args[0])
            self.assertEqual(json.loads(call.call_args.kwargs["input"])["text"], "test")

    def test_archive_boundary(self):
        with (
            tempfile.TemporaryDirectory() as folder,
            patch.object(subprocess, "run") as call,
        ):
            index = Path(folder)
            for leaf in ("vectors.npy", "chunks.jsonl", "target"):
                (index / leaf).touch()
            (index / "files.json").symlink_to(index / "target")
            for root in (folder, "../", "//remote/share"):
                with (
                    patch.dict(os.environ, SUITE_ARCHIVE_INDEX=root),
                    self.assertRaises(PermissionError),
                ):
                    operations.search("test")
            call.assert_not_called()


class Privacy(unittest.TestCase):
    def test_gateway_credentials(self):
        from email.message import Message

        import orchestrator

        for keys, expected in (
            ([], 401),
            (["wrong"], 401),
            (["ok", "ok"], 401),
            (["ok"], 200),
        ):
            handler = object.__new__(orchestrator.H)
            handler.server = SimpleNamespace(cpu=SimpleNamespace(key="ok"))
            handler.reply = Mock()
            handler.path = "/v1/capabilities"
            handler.headers = Message()
            for key in keys:
                handler.headers["Authorization"] = "Bearer " + key
            handler.do_GET()
            handler.reply.assert_called_once()
            code, data = handler.reply.call_args.args
            self.assertEqual(code, expected)
            self.assertEqual("sharedSetupV3" in data, expected == 200)
            self.assertNotIn("Bearer", json.dumps(data))

    def test_health_never_serializes_custom_lock(self):
        from suite_handlers import handlers

        core = Mock()
        core.shared_status.return_value = api.report()
        core.gpu_lock.return_value = {
            "active": True,
            "reason": "private",
            "owner": "private",
        }
        core.REGISTRY_PATH.exists.return_value = False
        value = handlers(core, "api")["health.static"]({})
        self.assertEqual(value["gpu_lock"], {"active": True})
        self.assertNotIn("private", json.dumps(value))

    def test_inventory(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            binaries = api.paths(root, os.name == "nt")
            for name in ("comfy", "omp"):
                binaries[name].parent.mkdir(parents=True)
                binaries[name].touch()
            state = api.inventory(root)
            self.assertTrue(state["omp"])
            self.assertFalse(state["comfy"])
            (root / "ComfyUI/main.py").touch()
            binaries["omp"].unlink()
            binaries["omp"].symlink_to(binaries["comfy"])
            state = api.inventory(root)
            self.assertFalse(state["omp"])
            self.assertTrue(state["comfy"])
            self.assertNotIn(temp, json.dumps(state))
            self.assertEqual(len(state), 10)

    def test_profile(self):
        import suite_apps

        with (
            tempfile.TemporaryDirectory() as folder,
            patch.dict(
                os.environ,
                SUITE_API_TOKEN="hidden",
                GITHUB_TOKEN="hidden",
                PYTHONPATH="hidden",
                AWS_SECRET_ACCESS_KEY="hidden",
            ),
        ):
            root = Path(folder)
            with suite_apps.Companions(root) as apps:
                home, env = apps.profile("comfy")
                self.assertNotIn("hidden", env.values())
                self.assertEqual(env["HOME"], str(home))
                (apps.profiles / "lu").symlink_to(home, target_is_directory=True)
                with self.assertRaises(PermissionError):
                    apps.profile("lu")
                with self.assertRaises(PermissionError):
                    apps.profile("../evil")
            cmd = root / ("AI-Suite-CLI.exe" if os.name == "nt" else "AI-Suite")
            cmd.touch()
            with patch.object(suite_apps, "ROOT", root):
                self.assertEqual(
                    suite_apps.mcp_entry(), dict(command=str(cmd), args=["--mcp"])
                )

    def test_memory_hardlink_and_bearer(self):
        with (
            tempfile.TemporaryDirectory() as temp,
            patch.object(subprocess, "run") as call,
        ):
            store = Path(temp) / "memory"
            with patch.object(memory, "MEMORY_DB", store):
                self.assertFalse(memory.memory("recall", "Bearer a")["ok"])
                store.touch()
                (store.parent / "second").hardlink_to(store)
                self.assertFalse(memory.memory("remember", "demo")["ok"])
                call.assert_not_called()
                self.assertEqual(store.read_bytes(), b"")

    def test_api_direct_child(self):
        import runpy

        import suite_v3
        entry = APP / "Start-AI-Suite.py"
        if os.name == "nt":
            # Use a synthetic private runtime. The process itself is mocked below.
            root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
            executable = root / ".suite-runtime-31411/Scripts/python.exe"
            executable.parent.mkdir(parents=True)
            executable.touch()
            self.enterContext(patch.object(sys, "executable", str(executable)))
            self.enterContext(patch.object(suite_v3, "__file__", str(root / "qwen4-stack/suite_v3.py")))
        with (
            patch.object(
                sys, "argv", [str(entry), "--api", "--api-port", "7863", "--desktop"]
            ),
            patch.dict(os.environ, SUITE_API_TOKEN="synthetic", PYTHONPATH="bad"),
            patch.object(subprocess, "Popen") as start,
            patch("suite_matrix.desktop", return_value=0),
        ):
            start.return_value.poll.return_value = None
            self.assertEqual(runpy.run_path(str(entry))["main"](), 0)
            self.assertEqual(
                start.call_args.args[0][:2],
                [sys.executable, str(APP / "qwen4-stack/suite-api.py")],
            )
            self.assertNotIn("PYTHONPATH", start.call_args.kwargs["env"])
            start.return_value.terminate.assert_called_once()
            start.return_value.wait.assert_called_once_with(timeout=10)

    def test_no_windows_companion_python_with_invalid_approval(self):
        with (
            patch.object(sys, "platform", "win32"),
            patch.object(api, "machine", return_value=("invalid", None)),
            patch.object(subprocess, "run") as run,
        ):
            with self.assertRaisesRegex(PermissionError, "ROLE_DENIED"):
                api.companion(Path(sys.executable), python=True)
            run.assert_not_called()

    def test_selector_uses_real_receipt_only(self):
        with patch.dict(os.environ, SUITE_VERIFIED_RUNTIME="1", SUITE_JIT="1"):
            self.assertFalse(api.status()["verified"])
