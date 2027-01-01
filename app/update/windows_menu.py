"""Windows console front end shared by both Suite editions."""

import ctypes
import os
import subprocess
import sys
import zipfile
from functools import partial
from pathlib import Path

import av_update as av
import channel
import updater as up

VERSION = up.TAG.removeprefix("v")


def pick():
    from ctypes import wintypes as w

    class BrowseInfo(ctypes.Structure):
        _fields_ = [
            ("owner", w.HWND),
            ("root", ctypes.c_void_p),
            ("display", w.LPWSTR),
            ("title", w.LPCWSTR),
            ("flags", w.UINT),
            ("callback", ctypes.c_void_p),
            ("param", w.LPARAM),
            ("image", ctypes.c_int),
        ]

    shell, ole = ctypes.windll.shell32, ctypes.windll.ole32
    browse = shell.SHBrowseForFolderW
    browse.restype = ctypes.c_void_p
    browse.argtypes = [ctypes.POINTER(BrowseInfo)]
    path = shell.SHGetPathFromIDListEx
    path.argtypes = [ctypes.c_void_p, w.LPWSTR, w.DWORD, w.DWORD]
    ole.CoTaskMemFree.argtypes = [ctypes.c_void_p]
    info = BrowseInfo()
    info.title, info.flags = "Choose an existing AI Suite", 0x51
    display = ctypes.create_unicode_buffer(260)
    info.display = ctypes.cast(display, w.LPWSTR)
    initialized = ole.CoInitializeEx(None, 2)
    av.require(initialized >= 0, "DIALOG_ERROR")
    try:
        item = browse(ctypes.byref(info))
        if item:
            try:
                buf = ctypes.create_unicode_buffer(32768)
                av.require(path(item, buf, len(buf), 0), "DIALOG_ERROR")
                return Path(buf.value)
            finally:
                ole.CoTaskMemFree(item)
    finally:
        ole.CoUninitialize()


def matches(paths):
    found = []
    for path in paths:
        try:
            root = up.discover(path, [])
        except (OSError, av.Stop):
            continue
        if root not in found:
            found.append(root)
    return found


def show_error(err):
    if isinstance(err, av.Stop):
        up.show_stop(err)
    else:
        print(
            "Stopped:",
            type(err).__name__,
            "Operation stopped. Review the previous state.",
        )


def menu(found, standard, run, ask=input, choose=pick):
    target = found[0] if len(found) == 1 else (None if found else standard)
    while True:
        print(f"\nAI Suite {VERSION}  |  Windows x64  |  Updater")
        print("Matrix  ·  Desktop and WebUI")
        print("Existing installations only. Services will not start.")
        print("Bundled Python runs only inside the updater.")
        print("Destination:", target or "Choose a matching installation")
        print(" 1  Review changes and optionally update")
        print(" 2  Default folder            3  Select folder")
        print(" 4  Enter folder path         7  Roll back last update")
        print(" 8  Check processes, ports and locks")
        print(" 0  Exit")
        for i, path in enumerate(found, 10):
            print(f"{i:2}  {path}")
        key = ask("Selection: ").strip()
        try:
            if key == "0":
                return 0
            if key in ("1", "7", "8"):
                av.require(target, "MULTIPLE_INSTALLATIONS")
                action = {"1": [], "7": ["--rollback"], "8": ["--diagnose"]}[key]
                run(["--root", str(target)] + action)
            elif key == "2":
                target = standard
            elif key == "3":
                target = choose() or target
            elif key == "4":
                raw = ask("Full local folder path: ").strip().strip('"')
                if raw:
                    av.require(Path(raw).is_absolute(), "INVALID_ROOT")
                    target = Path(raw)
            elif key in ("5", "6"):
                print("Full application package required for a new installation.")
            elif key in {str(i) for i in range(10, 10 + len(found))}:
                target = found[int(key) - 10]
            else:
                print("Enter a number shown above.")
        except (EOFError, KeyboardInterrupt):
            raise
        except Exception as err:
            show_error(err)


def shortcut(root, desktop):
    """Use a fixed command, passing user paths only as environment data."""
    target = root / "AI-Suite.exe"
    av.plain(target)
    shell = (
        Path(os.environ["SystemRoot"])
        / "System32/WindowsPowerShell/v1.0/powershell.exe"
    )
    av.plain(shell)
    program = """
$ErrorActionPreference='Stop'
$dir=[Environment]::GetFolderPath($env:SUITE_LINK_FOLDER)
if (-not $dir -or -not [IO.Directory]::Exists($dir)) {exit 5}
$file=Join-Path $dir 'AI Suite.lnk'
if (Test-Path -LiteralPath $file) {exit 3}
$temp=Join-Path $dir ([Guid]::NewGuid().ToString()+'.lnk')
try {
 $link=(New-Object -ComObject WScript.Shell).CreateShortcut($temp)
 $link.TargetPath=$env:SUITE_LINK_TARGET
 $link.WorkingDirectory=[IO.Path]::GetDirectoryName($env:SUITE_LINK_TARGET)
 $link.Save()
 [IO.File]::Move($temp,$file)
} finally {
 if (Test-Path -LiteralPath $temp) { [IO.File]::Delete($temp) }
}
"""
    proc = subprocess.run(
        [str(shell), "-NoProfile", "-NonInteractive", "-Command", program],
        env=dict(
            os.environ,
            SUITE_LINK_FOLDER="DesktopDirectory" if desktop else "Programs",
            SUITE_LINK_TARGET=str(target),
        ),
        cwd=shell.parent,
        timeout=25,
        capture_output=True,
        creationflags=0x08000000,
    )
    av.require(proc.returncode in (0, 3), "LINK_FAILED")
    return (
        "Shortcut created." if not proc.returncode else "Existing shortcut unchanged."
    )


def links(root, options, interactive, ask=input):
    for desktop, wanted, label in (
        (True, options.desktop, "Desktop"),
        (False, options.start_menu, "Start menu"),
    ):
        if wanted or (
            interactive
            and ask(f"Create shortcut in {label}? [y/N] ").strip().lower() in ("j", "y")
        ):
            try:
                print(label, shortcut(root, desktop))
            except (OSError, subprocess.SubprocessError, av.Stop):
                print("Shortcut failed. Update succeeded.")


def run_suite(launcher, args, interactive=False):
    seen = set()

    def notify(pid, name):
        if (pid, name) not in seen:
            seen.add((pid, name))
            print(
                f"Note | PID {pid} | {name} | A path match alone does not block updates."
            )

    result = up.run(
        args,
        guard=partial(av.stopped, launcher=launcher, notice=notify),
        launcher=launcher,
    )
    if result:
        root, options = result
        print("Open Matrix interface:", root / "AI-Suite.exe")
        links(root, options, interactive)


def main():
    launcher = Path(sys.argv.pop(1))
    args = sys.argv[1:]
    run = partial(run_suite, launcher, interactive=not args and sys.stdin.isatty())
    try:
        if len(args) == 2 and args[0] == "--from-app":
            chosen = up.discover(Path(args[1]), [])

            def local(argv):
                return run_suite(
                    launcher, argv + ["--offline"], interactive=sys.stdin.isatty()
                )

            print("Handoff received. Close the Suite before updating.")
            return menu([chosen], chosen, local)
        if args == ["--version"]:
            print("AI Suite", VERSION)
        elif args == ["--self-test"]:
            import psutil
            from cryptography.hazmat.primitives.asymmetric.ed25519 import (
                Ed25519PublicKey,
            )

            Ed25519PublicKey.from_public_bytes(bytes(32))
            with zipfile.ZipFile(sys.argv[0]) as z:
                config = av.decode(z.read("bootstrap.json"))
                av.require(
                    config["offline"]
                    == channel.describe(z.read(channel.PACKAGE), up.TAG),
                    "BUNDLED_HASH",
                )
            print(
                "OK | Python",
                sys.version.split()[0],
                "| psutil",
                psutil.__version__,
                "| Ed25519 | Paket",
                up.TAG,
            )
        elif args:
            run(args)
        else:
            paths = [launcher.parent, *up.roots()]
            with zipfile.ZipFile(sys.argv[0]) as z:
                if "laptop_local.py" in z.namelist():
                    from laptop_local import locations

                    paths.extend(locations())
            return menu(matches(paths), up.home().parent / "Programs" / "AI-Suite", run)
        return 0
    except (EOFError, KeyboardInterrupt):
        return 2
    except Exception as err:
        show_error(err)
        return 2
