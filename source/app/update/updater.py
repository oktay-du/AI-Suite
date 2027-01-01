"""One-file Suite updater. Runs only trusted host code, never starts an app."""

import argparse
import datetime
import os
import sys
import tempfile
import uuid
import zipfile
from pathlib import Path

import av_update as av
import channel

TAG = "v1.5.5"
MARKERS = (
    "AI-Suite-WebUI.py",
    "AI-Suite-Original-7861.py",
    "qwen4-stack/suite_modes.py",
)
EXPLAIN = {
    "TARGET_IN_USE": "Windows reports a file lock. Save your work and close the application.",
    "TARGET_BLOCKED": "Cannot access the target file. Check permissions and write protection.",
    "NO_BACKUP": "No local backup for this folder.",
    "PROCESS_UNKNOWN": "Unable to inspect process safely. Check running Python applications.",
    "NO_INSTALLATION": "Suite installation not found. Select its directory with --root.",
    "MULTIPLE_INSTALLATIONS": "Multiple installations found. Select one with --root.",
    "LOCAL_CHANGE": "Unknown or locally modified file. Review before continuing.",
    "LISTENER_PRESENT": "Reserved port in use. No processes were stopped.",
    "PROCESS_PRESENT": "A process refers to Suite files or its installation directory.",
    "WORKER_PRESENT": "A model server is running.",
    "RELEASE_NOT_FOUND": "Stable release unavailable. No fallback installation.",
    "MIGRATION_CONFLICT": "Conflicting settings. Review them locally.",
    "API_PORT_CONFLICT": "API port missing or reserved. Check the existing installation.",
    "ROLLBACK_CONFLICT": "Subsequent changes detected. Automatic rollback blocked.",
    "RECOVERY_REQUIRED": "Stopped. Leave services offline and review the previous operation.",
    "WINDOWS_X64_REQUIRED": "Windows x64 required.",
    "GITHUB_DISABLED": "No GitHub release channel configured.",
    "FAILED_ROLLED_BACK": "Update interrupted. Previous state restored.",
}


def show_stop(err):
    print("Stopped:", err, EXPLAIN.get(str(err), "Cannot continue automatically."))
    if isinstance(err, av.TargetBusy):
        print("Affected:", err.target)
    if isinstance(err, av.Blocked):
        print("Local process matches:")
        for code, pid, name, why in err.findings:
            print(f"  PID {pid or '?'} | {name} | {why} [{code}]")
        print("Check the PID on the Details tab of Task Manager. A matching path")
        print("alone does not prove file access. Save your work and close only")
        print("known applications normally. No process was terminated.")


def home():
    base = os.environ.get("LOCALAPPDATA")
    av.require(base and Path(base).is_absolute(), "LOCALAPPDATA_MISSING")
    return Path(base) / "AI-Suite-Updater"


def roots():
    result = [Path.cwd(), Path(sys.argv[0]).absolute().parent]
    for var in ("SUITE_ROOT", "LOCALAPPDATA", "ProgramFiles", "USERPROFILE"):
        value = os.environ.get(var)
        if not value or not Path(value).is_absolute():
            continue
        base = Path(value)
        if var == "SUITE_ROOT":
            result.append(base)
        else:
            for sub in (
                "AI-Suite",
                "AI Suite",
                "AI",
                "Programs/AI-Suite",
                "Programs/AI Suite",
            ):
                result.append(base / sub)
    return result


def discover(explicit, candidates):
    matches = set()
    for root in [explicit] if explicit else candidates:
        root = Path(root).absolute()
        if not str(root).startswith(("//", "\\\\")) and all(
            (root / p).is_file() for p in MARKERS
        ):
            av.plain(root, directory=True)
            matches.add(root.resolve())
    av.require(matches, "NO_INSTALLATION")
    av.require(len(matches) == 1, "MULTIPLE_INSTALLATIONS")
    return matches.pop()


def record(root, bundle, descriptor):
    return dict(
        app_id="suite",
        root=str(root),
        package=str(bundle),
        **{
            k: descriptor[k]
            for k in ("sha256", "revision", "files_sha256", "manifest_sha256")
        },
    )


def transaction(root, folder, guard):
    meta = av.decode(av.read(folder / "receipt.json"))
    av.require(meta["root_id"] == av.sha(str(root).encode()), "WRONG_INSTALLATION")
    entry = record(root, folder / channel.PACKAGE, meta)
    return av.Group(
        [entry],
        folder / "transaction",
        adapters={
            "suite": av.Suite(
                True,
                legacy=meta["tag"] == "v0.2.1",
                localized_only=meta["tag"] == "v0.2.4",
                matrix_only=meta["tag"] in ("v0.2.2", "v0.2.3"),
            )
        },
        guard=guard,
    )


def history(base):
    if not av.plain(base, directory=True, missing=True):
        return []
    result = []
    for item in sorted(base.glob("run-*"), reverse=True):
        av.plain(item, directory=True)
        if av.plain(item / "transaction/applying", missing=True):
            meta = av.decode(av.read(item / "receipt.json"))
            result.append((item, meta))
    return result


def installed(history):
    return next(
        ((p, d) for p, d in history if not av.plain(p / "reverted", missing=True)), None
    )


def lock(base):
    # Kernel releases this lock even after an unclean process exit.
    import contextlib

    @contextlib.contextmanager
    def exclusive():
        base.mkdir(parents=True, exist_ok=True, mode=0o700)
        av.plain(base, directory=True)
        file = base / "update.lock"
        av.plain(file, missing=True)
        with file.open("a+b") as fh:
            if not file.stat().st_size:
                fh.write(b"0")
                fh.flush()
            fh.seek(0)
            try:
                if os.name == "nt":
                    import msvcrt

                    msvcrt.locking(fh.fileno(), msvcrt.LK_NBLCK, 1)
                else:
                    import fcntl

                    fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except OSError:
                raise av.Stop("UPDATE_IN_PROGRESS") from None
            yield

    return exclusive()


def preview(root, data, descriptor, guard):
    with tempfile.TemporaryDirectory(prefix="suite-check-") as folder:
        tmp = Path(folder).resolve()
        archive = tmp / channel.PACKAGE
        av.create(archive, data)
        g = av.Group(
            [record(root, archive, descriptor)],
            tmp / "check",
            adapters={"suite": av.Suite(True)},
            guard=guard,
        )
        rows, _ = g.check()
        row = rows["suite"]
        print("Update package version:", descriptor["tag"])
        print("Installation directory (local only):", root)
        print(
            "Settings:",
            "none yet" if row["schema"] == "absent" else row["schema"],
            "-> 1",
        )
        changed = [n for n, v in row["before"].items() if row["after"][n] != v]
        for name in changed:
            print("Neu:" if row["before"][name] is None else "Change:", name)
        return rows, changed


def install(root, base, data, meta, expected, guard):
    with lock(base):
        current = installed(history(base))
        if current:
            av.require(
                av.plain(current[0] / "transaction/applied", missing=True),
                "RECOVERY_REQUIRED",
            )
            av.require(
                channel.version(meta["tag"]) >= channel.version(current[1]["tag"]),
                "DOWNGRADE_BLOCKED",
            )
            if meta["tag"] == current[1]["tag"]:
                av.require(meta["sha256"] == current[1]["sha256"], "REUSED_TAG")
        now = datetime.datetime.now(datetime.UTC).strftime("%Y%m%dT%H%M%S%fZ")
        folder = base / ("run-" + now + "-" + uuid.uuid4().hex[:8])
        folder.mkdir(mode=0o700)
        av.create(folder / channel.PACKAGE, data)
        av.create(
            folder / "receipt.json",
            av.encode(dict(meta, root_id=av.sha(str(root).encode()))),
        )
        group = transaction(root, folder, guard)
        av.require(group.check()[0] == expected, "PREVIEW_CHANGED")
        group.sequence()
        av.require(
            av.read(group.work / "snapshot.json") == av.encode(expected),
            "PREVIEW_CHANGED",
        )
        try:
            group.run("apply")
        except av.Stop as exc:
            if str(exc) == "FAILED_ROLLED_BACK":
                av.create(folder / "reverted", b"automatic")
            raise
        print("Update verified. Local backup:", folder)
        print("All services remain stopped.")
        return folder


def undo(root, base, expected, guard):
    with lock(base):
        last = installed(history(base))
        av.require(last and last[0] == expected, "HISTORY_CHANGED")
        transaction(root, expected, guard).run("rollback")
        av.create(expected / "reverted", b"manual")
        print("Previous state verified and restored. No services started.")


def run(argv, *, program=None, guard=av.stopped, ask=input, launcher=None):
    p = argparse.ArgumentParser(
        allow_abbrev=False,
        description="AI Suite for Windows x64. No automatic launch.",
        epilog="The EXE also supports --self-test and --version." if launcher else None,
    )
    p.add_argument("--root", type=Path, help="Existing AI Suite directory")
    actions = p.add_mutually_exclusive_group()
    actions.add_argument(
        "--diagnose",
        action="store_true",
        help="Inspect processes, reserved ports and file locks locally",
    )
    actions.add_argument(
        "--check", action="store_true", help="Check only and display a preview"
    )
    actions.add_argument(
        "--apply",
        action="store_true",
        help="Apply after verification without prompting",
    )
    actions.add_argument(
        "--rollback",
        action="store_true",
        help="Roll back the last update after confirmation",
    )
    p.add_argument(
        "--desktop",
        action="store_true",
        help="Add a desktop shortcut after verification",
    )
    p.add_argument(
        "--start-menu", action="store_true", help="Add a Start menu shortcut"
    )
    p.add_argument(
        "--offline", action="store_true", help="Verify the embedded package only"
    )
    p.add_argument(
        "--github", action="store_true", help="Use the approved channel only"
    )
    p.add_argument(
        "--connect",
        nargs=2,
        metavar=("OWNER/REPO", "PUBLIC_KEY"),
        help="Configure a verified public GitHub channel later",
    )
    args = p.parse_args(argv)
    if args.offline and (args.github or args.connect):
        p.error("Offline and online modes are mutually exclusive")
    if (args.desktop or args.start_menu) and (
        not launcher or args.check or args.diagnose or args.rollback or args.connect
    ):
        p.error("Shortcuts require an update via the Windows EXE")
    if args.diagnose and (args.github or args.connect):
        p.error("--diagnose is local only")
    if args.connect and (args.rollback or args.apply or args.check or args.github):
        p.error("Use --connect separately")
    with zipfile.ZipFile(program or sys.argv[0]) as z:
        config = av.decode(z.read("bootstrap.json"))
        local = z.read(channel.PACKAGE)
        candidates = roots()
        if launcher:
            candidates.append(launcher.parent)
        if "laptop_local.py" in z.namelist() and not args.root:
            from laptop_local import locations

            candidates += locations()
    root = discover(args.root, candidates)
    if args.diagnose:
        guard([root])
        for name in (*av.PAYLOAD, av.SETTINGS):
            av.probe_target(root / name)
        print("No blocking processes, reserved ports in use or file locks detected.")
        print("Process diagnostics only. Package and file contents were not checked.")
        return
    base = home() / av.sha(str(root).encode())[:24]
    av.plain(base, directory=True, missing=True)
    av.require(
        not base.resolve().is_relative_to(root)
        and not root.is_relative_to(base.resolve()),
        "OVERLAP",
    )
    current = installed(history(base))
    if args.rollback:
        av.require(current, "NO_BACKUP")
        print("Local rollback:", current[0].name)
        if ask("Type ROLLBACK to restore: ").strip() == "ROLLBACK":
            undo(root, base, current[0], guard)
        return
    floor = TAG
    if current:
        av.require(
            av.plain(current[0] / "transaction/applied", missing=True),
            "RECOVERY_REQUIRED",
        )
        floor = max(TAG, current[1]["tag"], key=channel.version)
    pin = base / "trusted-channel.json"
    configured = config.get("channel")
    if av.plain(pin, missing=True):
        saved = av.decode(av.read(pin))
        av.require(not configured or configured == saved, "CHANNEL_CONFLICT")
        configured = saved
    if args.connect:
        av.require(not configured, "CHANNEL_ALREADY_PINNED")
        source = dict(repository=args.connect[0], public_key=args.connect[1])
        print(
            "Verify this trust anchor from an independent source:",
            source["repository"],
            source["public_key"],
        )
        if ask("Type CONNECT to verify and connect: ").strip() != "CONNECT":
            return
        meta, data = channel.latest(source, floor)
        if current and meta["tag"] == current[1]["tag"]:
            av.require(current[1]["sha256"] == meta["sha256"], "REUSED_TAG")
        with lock(base):
            av.create(pin, av.encode(source))
        print("Channel saved locally. No installation yet.")
        return
    if args.github or (configured and not args.offline):
        av.require(configured, "GITHUB_DISABLED")
        meta, data = channel.latest(configured, floor)
    else:
        print("Private offline mode. No GitHub connection.")
        meta, data = config["offline"], local
        av.require(meta == channel.describe(data, TAG), "BUNDLED_HASH")
        av.require(channel.version(TAG) >= channel.version(floor), "DOWNGRADE_BLOCKED")
    if current and current[1]["tag"] == meta["tag"]:
        av.require(current[1]["sha256"] == meta["sha256"], "REUSED_TAG")
    rows, changed = preview(root, data, meta, guard)
    if not changed:
        print("No changes required.")
        return None if args.check else (root, args)
    if args.check:
        print("Preview only. Nothing installed.")
        return
    if (
        args.apply
        or ask("Type UPDATE to back up and install, or press Enter to cancel: ").strip()
        == "UPDATE"
    ):
        install(root, base, data, meta, rows, guard)
        return root, args
    else:
        print("Cancelled. Installation unchanged.")


def main():
    try:
        run(sys.argv[1:])
        return 0
    except av.Stop as exc:
        show_stop(exc)
    except ModuleNotFoundError:
        print("Missing Python dependency. Check Python and psutil on Windows.")
    except (Exception, KeyboardInterrupt) as exc:
        print(
            "Stopped:", type(exc).__name__, "Check the latest backup before continuing."
        )
    finally:
        if len(sys.argv) == 1 and sys.stdin.isatty():
            try:
                input("Press Enter to close.")
            except (EOFError, KeyboardInterrupt):
                pass
    return 2


if __name__ == "__main__":
    sys.exit(main())
