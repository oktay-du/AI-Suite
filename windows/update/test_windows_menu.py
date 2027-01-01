"""Exercise the Windows front end without launching any external process."""

import io
import os
import tempfile
import unittest
import zipfile
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

import av_update as av
import build_exe
import updater as up
import windows_menu as win
from build_update import candidate


class Console(unittest.TestCase):
    def setUp(self):
        self.temp = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.first = self.temp / "Test Ä"
        self.other = self.temp / "Second Suite"
        self.standard = self.temp / "Programs" / "AI-Suite"
        self.calls = []
        self.screen = self.enterContext(redirect_stdout(io.StringIO()))

    def play(self, *answers, roots=None, pick=None):
        values = iter(answers)
        return win.menu(
            roots if roots is not None else [self.first],
            self.standard,
            self.calls.append,
            lambda _: next(values),
            lambda: pick,
        )

    def test_one_visible_app_version(self):
        self.play("0")
        text = self.screen.getvalue()
        version = up.TAG.removeprefix("v")
        self.assertIn("AI Suite " + version, text)
        self.assertEqual(text.count(version), 1)
        self.assertNotIn("Updater " + version, text)
        self.assertNotIn("Paket ", text)

    def test_close_no_change(self):
        self.assertEqual(self.play("0"), 0)
        self.assertFalse(self.calls)

    def test_install_and_runtime_dispatched(self):
        self.play("5", "6", "0", roots=[])
        self.assertEqual(
            self.calls,
            [
                ["--root", str(self.standard), action]
                for action in ("--install", "--runtime")
            ],
        )
        self.assertFalse(self.standard.exists())

    def test_multiple_require_choice(self):
        self.play("1", "7", "11", "1", "0", roots=[self.first, self.other])
        self.assertEqual(self.calls, [["--root", str(self.other)]])

    def test_dialog_cancel_keeps_current(self):
        self.play("3", "7", "0")
        self.assertEqual(self.calls, [["--root", str(self.first), "--rollback"]])

    def test_dialog_and_standard(self):
        self.play("3", "1", "2", "1", "0", pick=self.other)
        self.assertEqual(
            self.calls, [["--root", str(self.other)], ["--root", str(self.standard)]]
        )

    def test_path_and_invalid(self):
        self.play("4", "relative", "4", f'"{self.other}"', "1", "0")
        self.assertEqual(self.calls, [["--root", str(self.other)]])
        self.assertIn("INVALID_ROOT", self.screen.getvalue())

    def test_deduplication(self):
        for name in up.MARKERS:
            av.create(self.first / name, b"x")
        self.assertEqual(
            win.matches([self.first, self.first, self.other]), [self.first]
        )

    def test_no_abbreviated_apply(self):
        with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as exc:
            up.run(["--a"])
        self.assertEqual(exc.exception.code, 2)

    def test_guard_only_skips_exact_launcher(self):
        from types import SimpleNamespace as Obj

        proc = Obj(
            pid=99,
            info=dict(
                name="host.exe",
                exe=str(self.temp / "host.exe"),
                cmdline=[str(self.first)],
            ),
        )
        fake = Obj(
            net_connections=lambda **kw: [],
            Process=lambda: Obj(ppid=lambda: 99),
            process_iter=lambda fields: [proc],
        )
        with (
            patch.dict("sys.modules", psutil=fake),
            patch("sys.platform", "win32"),
            patch.object(os, "getpid", return_value=123),
        ):
            av.stopped([self.first], launcher=self.temp / "host.exe")
            with self.assertRaisesRegex(av.Stop, "PROCESS_PRESENT"):
                av.stopped([self.first], launcher=self.temp / "other.exe")
            proc.pid = 98
            with self.assertRaisesRegex(av.Stop, "PROCESS_PRESENT"):
                av.stopped([self.first], launcher=self.temp / "host.exe")

    def test_separate_editions_same_package(self):
        bundle = candidate({"test": True})[0]
        hint = self.temp / "hint.py"
        hint.write_text("def locations(): return []")
        for private in (None, hint):
            with zipfile.ZipFile(io.BytesIO(build_exe.program(bundle, private))) as z:
                self.assertEqual("laptop_local.py" in z.namelist(), bool(private))
                self.assertIn("windows_menu.py", z.namelist())
                self.assertEqual(z.read("suite-windows-x64.zip"), bundle)

    def test_runtime_hash(self):
        av.create(self.temp / "LICENSE", b"example")
        av.create(self.temp / next(iter(build_exe.INPUTS)), b"invalid")
        with self.assertRaisesRegex(av.Stop, "RUNTIME_HASH"):
            build_exe.runtime(self.temp, self.temp)

    def test_diagnose_menu_only(self):
        self.play("8", "0")
        self.assertEqual(self.calls, [["--root", str(self.first), "--diagnose"]])

    def test_diagnose_does_not_open_history_or_network(self):
        for name in up.MARKERS:
            av.create(self.first / name, b"x")
        program = self.temp / "tool.pyz"
        program.write_bytes(build_exe.program(candidate({"test": True})[0]))
        calls = []
        with (
            patch.object(up, "home", side_effect=AssertionError("history")),
            patch.object(up.channel, "latest", side_effect=AssertionError("network")),
        ):
            up.run(
                ["--diagnose", "--root", str(self.first)],
                program=program,
                guard=calls.append,
            )
        self.assertEqual(calls, [[self.first]])
        self.assertIn("Nur Prozessdiagnose", self.screen.getvalue())

    def test_diagnose_exclusive(self):
        for option in ("--apply", "--github", "--check", "--rollback"):
            with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                up.run(["--diagnose", option])

    def test_details_redact_and_preserve_original_code(self):
        from types import SimpleNamespace as Obj

        script = self.first / "Start-AI-Suite.py"
        rows = [
            (21, "python.exe", [str(script), "secretArg"]),
            (22, "pwsh.exe", [str(self.first)]),
            (23, "other.exe", []),
            (24, "ollama.exe", []),
            (25, "pythonw.exe", None),
            (26, "invalid\nname", [str(self.first)]),
        ]
        procs = [
            Obj(
                pid=pid,
                info=dict(
                    name=name,
                    exe=str(self.first / name) if pid == 23 else None,
                    cmdline=args,
                ),
            )
            for pid, name, args in rows
        ]
        connection = Obj(status="LISTEN", pid=21, laddr=Obj(port=7861))
        fake = Obj(
            net_connections=lambda **kw: [connection, connection],
            Process=lambda: Obj(ppid=lambda: 99),
            process_iter=lambda fields: procs,
        )
        with (
            patch.dict("sys.modules", psutil=fake),
            patch("sys.platform", "win32"),
            patch.object(os, "getpid", return_value=123),
        ):
            with self.assertRaises(av.Blocked) as exc:
                av.stopped([self.first])
        self.assertEqual(str(exc.exception), "LISTENER_PRESENT")
        self.assertEqual(len(exc.exception.findings), 7)
        win.show_error(exc.exception)
        output = self.screen.getvalue()
        for visible in (
            "7861",
            "PID 21 | python.exe",
            "Start-AI-Suite.py",
            "PID 22",
            "Executable located",
            "Command refers",
            "WORKER_PRESENT",
            "PROCESS_UNKNOWN",
            "PID 26 | unknown",
        ):
            self.assertIn(visible, output)
        for hidden in ("secretArg", str(self.first), "invalid"):
            self.assertNotIn(hidden, output)

    def scan(self, name, args, local=False, strict=False, port=None):
        from types import SimpleNamespace as Obj

        exe = (self.first if local else self.temp) / name
        proc = Obj(
            pid=99,
            info=dict(name=name, exe=str(exe), cmdline=[str(exe), *map(str, args)]),
        )
        conns = [Obj(status="LISTEN", pid=99, laddr=Obj(port=port))] if port else []
        fake = Obj(
            net_connections=lambda **kw: conns,
            Process=lambda: Obj(ppid=lambda: 100),
            process_iter=lambda fields: [proc],
        )
        with (
            patch.dict("sys.modules", psutil=fake),
            patch("sys.platform", "win32"),
            patch.object(os, "getpid", return_value=123),
        ):
            notice = None if strict else lambda pid, n: self.calls.append((pid, n))
            av.stopped([self.first], notice=notice)

    def test_external_paths_advisory(self):
        self.scan("node.exe", [self.first])
        self.scan("node.exe", [self.first / "unrelated.js"])
        self.scan("Notepad.exe", [self.first / "notes.txt"])
        self.assertEqual(
            self.calls, [(99, "node.exe"), (99, "node.exe"), (99, "Notepad.exe")]
        )

    def test_known_targets_take_precedence(self):
        for n in (*av.BASE, *av.PAYLOAD, av.SETTINGS):
            for name in ("Notepad.exe", "node.exe"):
                with self.assertRaisesRegex(av.Blocked, "PROCESS_PRESENT"):
                    self.scan(name, [self.first, self.first / n])
        with self.assertRaisesRegex(av.Blocked, "PROCESS_PRESENT"):
            self.scan(
                "node.exe", [self.first, "--config=" + str(self.first / av.SETTINGS)]
            )
        self.assertFalse(self.calls)

    def test_other_blockers_still_enforced(self):
        for name, kwargs in (
            ("python.exe", {}),
            ("node.exe", {"local": True}),
            ("node.exe", {"strict": True}),
            ("cmd.exe", {}),
        ):
            with self.assertRaisesRegex(av.Blocked, "PROCESS_PRESENT"):
                self.scan(name, [self.first], **kwargs)
        with self.assertRaisesRegex(av.Blocked, "LISTENER_PRESENT"):
            self.scan("node.exe", [self.first], port=7861)

    def test_diagnosis_reports_lock_without_private_path(self):
        win.show_error(av.TargetBusy(self.first / av.SETTINGS, 32))
        output = self.screen.getvalue()
        self.assertIn("TARGET_IN_USE", output)
        self.assertIn("suite-settings.json", output)
        self.assertNotIn(str(self.first), output)
        self.assertEqual(
            str(av.TargetBusy(self.first / av.SETTINGS, 5)), "TARGET_BLOCKED"
        )

    def test_menu_deduplicates_repeated_checks(self):
        def fake_run(args, guard, launcher):
            for _i in range(3):
                guard.keywords["notice"](42, "node.exe")

        with patch.object(up, "run", side_effect=fake_run):
            win.run_suite(self.temp / "host.exe", ["--check"])
        self.assertEqual(self.screen.getvalue().count("PID 42"), 1)
