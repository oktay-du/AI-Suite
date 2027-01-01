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
    "TARGET_IN_USE": "Windows meldet eine Dateisperre. Bearbeitung speichern und Datei schließen.",
    "TARGET_BLOCKED": "Zugriff auf die Zieldatei nicht möglich. Rechte und Schreibschutz prüfen.",
    "NO_BACKUP": "Keine lokale Sicherung für diesen Ordner gefunden.",
    "PROCESS_UNKNOWN": "Prozess nicht sicher prüfbar. Bitte laufende Python-Anwendungen prüfen.",
    "NO_INSTALLATION": "Keine vorhandene Suite gefunden. Mit --root den Suite-Ordner angeben.",
    "MULTIPLE_INSTALLATIONS": "Mehrere Installationen gefunden. Mit --root genau eine auswählen.",
    "LOCAL_CHANGE": "Eine Programmdatei ist lokal angepasst oder unbekannt. Manuell vergleichen.",
    "LISTENER_PRESENT": "Ein reservierter Port ist belegt. Keine Prozesse wurden beendet.",
    "PROCESS_PRESENT": "Ein Prozess verweist auf Suite-Dateien oder den Installationsordner.",
    "WORKER_PRESENT": "Ein Modellserver läuft noch.",
    "RELEASE_NOT_FOUND": "Kein erreichbares stabiles Release. Keine Ersatzinstallation.",
    "MIGRATION_CONFLICT": "Widersprüchliche Einstellungen. Bitte zuerst lokal prüfen.",
    "API_PORT_CONFLICT": "API-Port fehlt oder ist reserviert. Die Originaloberfläche verwendet 7861.",
    "ROLLBACK_CONFLICT": "Nachträgliche Änderungen gefunden. Keine automatische Rücknahme.",
    "RECOVERY_REQUIRED": "Abbruch. Dienste gestoppt lassen und den letzten Vorgang prüfen.",
    "WINDOWS_X64_REQUIRED": "Die Installation erfordert Windows x64.",
    "GITHUB_DISABLED": "Diese Ausgabe hat noch keinen freigegebenen GitHub-Kanal.",
    "FAILED_ROLLED_BACK": "Update abgebrochen. Vorherstand wurde wiederhergestellt.",
}


def show_stop(err):
    print("Stopp:", err, EXPLAIN.get(str(err), "Keine automatische Fortsetzung."))
    if isinstance(err, av.TargetBusy):
        print("Betroffen:", err.target)
    if isinstance(err, av.Blocked):
        print("Lokale Treffer der Prozessprüfung:")
        for code, pid, name, why in err.findings:
            print(f"  PID {pid or '?'} | {name} | {why} [{code}]")
        print("Im Task-Manager unter Details die PID prüfen. Ein Pfadtreffer allein")
        print("beweist keinen Dateizugriff. Nur bekannte Anwendungen nach dem")
        print(
            "Speichern regulär schließen, dann erneut prüfen. Kein Prozess wurde beendet."
        )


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
                v026=meta["tag"] == "v0.2.6",
                v025=meta["tag"] == "v0.2.5",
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
        print("Lokale Skripte classify-loras.py und daily-report.py bleiben unberührt.")
        rows, _ = g.check()
        row = rows["suite"]
        print("Version des Updatepakets:", descriptor["tag"])
        print("Installationsordner (nur lokal):", root)
        print(
            "Einstellungen:",
            "noch keine" if row["schema"] == "absent" else row["schema"],
            "-> 1",
        )
        changed = [n for n, v in row["before"].items() if row["after"][n] != v]
        for name in changed:
            print("Neu:" if row["before"][name] is None else "Änderung:", name)
        if changed:
            print(
                f"{len(changed)} Dateien im Update. Modellprofile und lokale Gerätezuordnung bleiben erhalten."
            )
            if av.SETTINGS not in changed:
                print("Einstellungen bleiben unverändert.")
            elif row["schema"] == "absent":
                print("Fehlende Suite-Einstellungen werden neu angelegt.")
            else:
                print(
                    "Die alten Einstellungen werden gesichert und auf Schema 1 übertragen."
                )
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
        print(
            "Lokale Sicherung und Prüfung laufen. Bitte das Fenster geöffnet lassen.",
            flush=True,
        )
        print("Sicherung:", folder, flush=True)
        group.sequence()
        av.require(
            av.read(group.work / "snapshot.json") == av.encode(expected),
            "PREVIEW_CHANGED",
        )
        try:
            print("Sicherung geprüft. Aktualisierung läuft ...", flush=True)
            group.run("apply")
        except av.Stop as exc:
            if str(exc) == "FAILED_ROLLED_BACK":
                av.create(folder / "reverted", b"automatic")
            raise
        print("Update geprüft. Lokale Sicherung:", folder)
        print("Alle Dienste bleiben aus.")
        return folder


def undo(root, base, expected, guard):
    with lock(base):
        last = installed(history(base))
        av.require(last and last[0] == expected, "HISTORY_CHANGED")
        transaction(root, expected, guard).run("rollback")
        av.create(expected / "reverted", b"manual")
        print("Vorherstand geprüft und wiederhergestellt. Kein Start.")


def run(argv, *, program=None, guard=av.stopped, ask=input, launcher=None):
    p = argparse.ArgumentParser(
        allow_abbrev=False,
        description="AI Suite für Windows x64. Kein automatischer Start.",
        epilog="EXE zusätzlich mit --self-test oder --version." if launcher else None,
    )
    p.add_argument("--root", type=Path, help="Ordner der vorhandenen AI Suite")
    actions = p.add_mutually_exclusive_group()
    actions.add_argument(
        "--diagnose",
        action="store_true",
        help="Prozesse, reservierte Ports und Dateisperren lokal prüfen",
    )
    actions.add_argument(
        "--check", action="store_true", help="Nur prüfen und die Vorschau anzeigen"
    )
    actions.add_argument(
        "--apply", action="store_true", help="Nach Prüfung ohne Rückfrage aktualisieren"
    )
    actions.add_argument(
        "--rollback",
        action="store_true",
        help="Letztes Update nach Bestätigung zurücknehmen",
    )
    p.add_argument(
        "--desktop",
        action="store_true",
        help="Nach erfolgreicher Prüfung eine Desktop-Verknüpfung anlegen",
    )
    p.add_argument(
        "--start-menu", action="store_true", help="Verknüpfung im Startmenü anlegen"
    )
    p.add_argument(
        "--offline", action="store_true", help="Nur das eingebettete Paket prüfen"
    )
    args = p.parse_args(argv)
    if (args.desktop or args.start_menu) and (
        not launcher or args.check or args.diagnose or args.rollback
    ):
        p.error(
            "Verknüpfungen sind nur beim Aktualisieren mit der Windows-EXE verfügbar"
        )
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
    print("Prüfe die bestehende Installation ...", flush=True)
    if args.diagnose:
        guard([root])
        for name in (*av.PAYLOAD, av.SETTINGS):
            av.probe_target(root / name)
        print(
            "Keine blockierenden Prozesse, belegten reservierten Ports oder Dateisperren erkannt."
        )
        print(
            "Nur Prozessdiagnose und Zugriffstest. Paket und Dateiinhalte wurden nicht geprüft."
        )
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
        print("Lokale Rücknahme:", current[0].name)
        if ask("Zum Wiederherstellen ZURUECK eingeben: ").strip() in (
            "ZURUECK",
            "ROLLBACK",
        ):
            undo(root, base, current[0], guard)
        return
    floor = TAG
    if current:
        av.require(
            av.plain(current[0] / "transaction/applied", missing=True),
            "RECOVERY_REQUIRED",
        )
        floor = max(TAG, current[1]["tag"], key=channel.version)
    print("Privater Offline-Modus. Kein GitHub-Zugriff.")
    meta, data = config["offline"], local
    av.require(meta == channel.describe(data, TAG), "BUNDLED_HASH")
    av.require(channel.version(TAG) >= channel.version(floor), "DOWNGRADE_BLOCKED")
    if current and current[1]["tag"] == meta["tag"]:
        av.require(current[1]["sha256"] == meta["sha256"], "REUSED_TAG")
    rows, changed = preview(root, data, meta, guard)
    if not changed:
        print("Keine Änderung erforderlich.")
        return None if args.check else (root, args)
    if args.check:
        print("Nur Vorschau. Keine Installation.")
        return
    if (
        args.apply
        or ask("Zum Sichern und Aktualisieren UPDATE eingeben, sonst Enter: ").strip()
        == "UPDATE"
    ):
        install(root, base, data, meta, rows, guard)
        return root, args
    else:
        print("Abgebrochen. Installation unverändert.")


def main():
    try:
        run(sys.argv[1:])
        return 0
    except av.Stop as exc:
        show_stop(exc)
    except ModuleNotFoundError:
        print(
            "Python-Abhängigkeit fehlt. Für Windows werden Python 3.14.11 x64 und psutil benötigt."
        )
    except (Exception, KeyboardInterrupt) as exc:
        print(
            "Stopp:",
            type(exc).__name__,
            "Letzten Sicherungsstand vor Fortsetzung prüfen.",
        )
    finally:
        if len(sys.argv) == 1 and sys.stdin.isatty():
            try:
                input("Enter zum Schließen.")
            except (EOFError, KeyboardInterrupt):
                pass
    return 2


if __name__ == "__main__":
    sys.exit(main())
