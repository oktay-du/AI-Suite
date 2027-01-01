"""Astra CPU controls, file verification and local feedback summaries."""

import contextlib
import hashlib
import json
import os
import re
import sqlite3
import struct
import subprocess
import time
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DB = ROOT / "suite-data/astra-observations.sqlite3"
MEMORY_DB = ROOT / "suite-data/jarvis-mnemopi.db"


def memory(action, text):
    if (
        action not in ("remember", "recall")
        or not isinstance(text, str)
        or chr(0) in text
    ):
        return {"ok": False, "error": "Invalid memory request."}
    if (
        MEMORY_DB.is_symlink()
        or MEMORY_DB.parent.resolve() != MEMORY_DB.parent
        or (
            MEMORY_DB.exists()
            and (not MEMORY_DB.is_file() or MEMORY_DB.stat().st_nlink != 1)
        )
    ):
        return {"ok": False, "error": "Unsafe memory location."}
    text = text.strip()
    if not text or len(text) > 1500:
        return {"ok": False, "error": "Text missing or too long."}
    if pii_patterns(text)["credential"] or re.search(
        r"(?i)\b(?:Bearer\s+\S+|(?:password|passwort|token|secret|api[_ -]?key)\s*[:=]\s*\S+)",
        text,
    ):
        return {"ok": False, "error": "Never store credentials in memory."}
    if action == "recall" and not MEMORY_DB.exists():
        return {"ok": True, "rows": []}
    env = {
        key: value
        for key, value in os.environ.items()
        if key.upper()
        in {
            "PATH",
            "SYSTEMROOT",
            "WINDIR",
            "TEMP",
            "TMP",
            "LANG",
            "LC_ALL",
            "USERPROFILE",
            "HOME",
            "LOCALAPPDATA",
            "APPDATA",
        }
    }
    env["MNEMOPI_NO_EMBEDDINGS"] = "1"
    bridge = ROOT.parent / "tools/astra-mnemopi/bridge.ts"
    if bridge.resolve() != bridge or bridge.is_symlink():
        return {"ok": False, "error": "Unsafe memory adapter."}
    try:
        proc = subprocess.run(
            ["bun", str(bridge)],
            input=json.dumps({"action": action, "text": text, "db": str(MEMORY_DB)}),
            encoding="utf8",
            capture_output=True,
            env=env,
            timeout=20,
            creationflags=0x08000000 if os.name == "nt" else 0,
            check=True,
        )
        return json.loads(proc.stdout.strip().splitlines()[-1])
    except (OSError, ValueError, IndexError, subprocess.SubprocessError) as exc:
        return {"ok": False, "error": type(exc).__name__}


def control(action, **fields):
    import psutil

    if psutil.virtual_memory().available < 4 * 1024**3:
        return {"ok": False, "error": "RAM reserve"}
    from suite_transport import python_worker_environment
    from suite_v3 import private_environment, worker_command

    env = dict(
        python_worker_environment(private_environment(os.environ)),
        PYTHONUTF8="1",
        CUDA_VISIBLE_DEVICES="",
    )
    dependency = ROOT.parent / "tools/astra-control-deps"
    if dependency.is_dir() and dependency.resolve() == dependency:
        env["PYTHONPATH"] = str(dependency)
    try:
        result = subprocess.run(
            worker_command(ROOT / "suite_astra_controls.py"),
            input=json.dumps(dict(action=action, **fields)),
            encoding="utf8",
            capture_output=True,
            timeout=45,
            env=env,
            creationflags=0x08000000 if os.name == "nt" else 0,
        )
        return json.loads(result.stdout.strip().splitlines()[-1])
    except (OSError, ValueError, IndexError, subprocess.TimeoutExpired) as exc:
        return {"ok": False, "error": type(exc).__name__}


def pii_patterns(text):
    return {
        "email": len(re.findall(r"[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}", text)),
        "iban": len(re.findall(r"(?i)\bDE(?:\s*\d){20}\b", text)),
        "credential": len(
            re.findall(
                r"(?i)\b(?:sk-[\w-]{8,}|(?:api[_ -]?key|password|passwort|token)\s*[:=]\s*\S{6,})",
                text,
            )
        ),
    }


@contextlib.contextmanager
def connection():
    DB.parent.mkdir(exist_ok=True)
    conn = sqlite3.connect(DB, timeout=5)
    try:
        with conn:
            conn.execute(
                "CREATE TABLE IF NOT EXISTS jobs (id TEXT PRIMARY KEY, created INTEGER, state TEXT, seconds REAL, calls INTEGER, profile TEXT, vote INTEGER)"
            )
            conn.execute(
                "CREATE INDEX IF NOT EXISTS jobs_created_state ON jobs(created,state)"
            )
            yield conn
    finally:
        conn.close()


def record(ticket, report):
    with connection() as conn:
        conn.execute(
            "INSERT OR IGNORE INTO jobs VALUES (?,?,?,?,?,?,NULL)",
            (
                ticket,
                int(time.time()),
                report.get("status", "Pending"),
                report.get("seconds", 0),
                len(report.get("calls", [])),
                str(report.get("profile", "CPU"))[:100],
            ),
        )
        # Retain limited metadata. Never store prompt, answer, quote, image or source here.
        conn.execute(
            "DELETE FROM jobs WHERE created < ?", (int(time.time()) - 90 * 86400,)
        )
    return ticket


def feedback(ticket, vote):
    if vote not in (-1, 1) or not re.fullmatch("[a-f0-9]{32}", ticket or ""):
        return {"saved": False}
    with connection() as conn:
        changed = conn.execute(
            "UPDATE jobs SET vote=? WHERE id=?", (vote, ticket)
        ).rowcount
    return {"saved": bool(changed), "vote": vote}


def daily_report():
    since = int(time.time()) - 86400
    with connection() as conn:
        rows = conn.execute(
            "SELECT state, COUNT(*), ROUND(AVG(seconds),2), SUM(calls), COALESCE(SUM(vote=1),0), COALESCE(SUM(vote=-1),0) FROM jobs WHERE created>=? GROUP BY state",
            (since,),
        ).fetchall()
    return {
        "window_hours": 24,
        "results": [
            dict(
                zip(
                    (
                        "state",
                        "jobs",
                        "avg_seconds",
                        "model_calls",
                        "positive",
                        "negative",
                    ),
                    row,
                    strict=False,
                )
            )
            for row in rows
        ],
    }


def export_daily_report():
    import uuid
    from datetime import datetime

    folder = Path.home() / "Obsidian/QwenArchiv/Knowledge/16-code"
    if not folder.is_dir():
        raise ValueError("QwenArchiv is missing.")
    report = daily_report()
    stamp = datetime.now()
    path = (
        folder
        / f"AI-Suite-Astra-DailyReport-{stamp:%Y-%m-%d-%H%M%S}-{uuid.uuid4().hex[:6]}.md"
    )
    lines = [
        "# Astra · Daily report",
        "",
        f"Stand {stamp:%Y-%m-%d %H:%M:%S}. Last 24 hours.",
        "",
        "| Verdict | Jobs | Mean seconds | Model calls |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for row in report["results"]:
        lines.append(
            "| "
            + " | ".join(
                str(row[key])
                for key in (
                    "state",
                    "jobs",
                    "avg_seconds",
                    "model_calls",
                    "positive",
                    "negative",
                )
            )
            + " |"
        )
    with path.open("x", encoding="utf8") as out:
        out.write("\n".join(lines) + "\n")
    return {"status": "done", "output": str(path), "report": report}


def verify_artifact(path):
    if not path:
        raise ValueError("Missing file.")
    file = Path(path)
    if not file.is_file() or file.stat().st_size > 100 * 1024**2:
        raise ValueError("File missing or larger than 100 MiB.")
    size = file.stat().st_size
    with file.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    result = dict(name=file.name, bytes=size, sha256=digest, valid=False)
    ext = file.suffix.lower()
    with file.open("rb") as stream:
        header = stream.read(16)
    if ext in (".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif"):
        from PIL import Image

        expected = {
            ".png": "PNG",
            ".jpg": "JPEG",
            ".jpeg": "JPEG",
            ".webp": "WEBP",
            ".bmp": "BMP",
            ".gif": "GIF",
        }[ext]
        with Image.open(file) as im:
            result.update(
                type=im.format,
                width=im.width,
                height=im.height,
                frames=getattr(im, "n_frames", 1),
            )
            im.verify()
            result["valid"] = im.format == expected
    elif ext in (
        ".wav",
        ".mp3",
        ".flac",
        ".ogg",
        ".m4a",
        ".mp4",
        ".webm",
        ".mkv",
        ".mov",
    ):
        if ext == ".wav":
            import wave

            with wave.open(str(file), "rb") as wav:
                duration = wav.getnframes() / wav.getframerate()
                result.update(
                    type="WAV",
                    duration_seconds=duration,
                    channels=wav.getnchannels(),
                    sample_rate=wav.getframerate(),
                    valid=duration > 0,
                )
            return result
        import shutil

        probe = shutil.which("ffprobe")
        if not probe:
            ffmpeg = shutil.which("ffmpeg")
            if ffmpeg:
                sibling = Path(ffmpeg).with_name("ffprobe.exe")
                if sibling.is_file():
                    probe = str(sibling)
        if not probe:
            raise ValueError("ffprobe unavailable.")
        proc = subprocess.run(
            [
                probe,
                "-v",
                "error",
                "-show_format",
                "-show_streams",
                "-of",
                "json",
                str(file),
            ],
            capture_output=True,
            text=True,
            timeout=20,
            creationflags=0x08000000,
            check=True,
        )
        meta = json.loads(proc.stdout)
        streams = [
            {
                k: s.get(k)
                for k in (
                    "codec_type",
                    "codec_name",
                    "width",
                    "height",
                    "sample_rate",
                    "channels",
                    "duration",
                )
            }
            for s in meta["streams"]
        ]
        duration = float(meta["format"].get("duration", 0))
        wanted = "video" if ext in (".mp4", ".webm", ".mkv", ".mov") else "audio"
        matching = {
            "wav": "wav",
            "mp3": "mp3",
            "flac": "flac",
            "ogg": "ogg",
            "m4a": "mov",
            "mp4": "mp4",
            "webm": "webm",
            "mkv": "matroska",
            "mov": "mov",
        }
        result.update(
            type=meta["format"]["format_name"],
            duration_seconds=duration,
            streams=streams,
            valid=duration > 0
            and any(s["codec_type"] == wanted for s in streams)
            and matching[ext[1:]] in meta["format"]["format_name"].split(","),
        )
    elif ext == ".glb":
        with file.open("rb") as stream:
            magic, version, total = struct.unpack("<4sII", stream.read(12))
            if magic != b"glTF" or version != 2 or total != size:
                raise ValueError("Invalid GLB header.")
            length, kind = struct.unpack("<I4s", stream.read(8))
            if kind != b"JSON" or length > min(size - 20, 8 * 1024**2):
                raise ValueError("Invalid GLB JSON chunk.")
            scene = json.loads(stream.read(length))
            remaining = size - stream.tell()
            binary = 0
            if remaining:
                n, k = struct.unpack("<I4s", stream.read(8))
                if k != b"BIN\x00" or n + 8 != remaining:
                    raise ValueError("Invalid GLB BIN chunk.")
                binary = n
            buffers = scene.get("buffers", [])
            valid = all(
                "uri" not in b and 0 <= b.get("byteLength", -1) <= binary
                for b in buffers
            )
            result.update(
                type="GLB",
                version=version,
                meshes=len(scene.get("meshes", [])),
                materials=len(scene.get("materials", [])),
                textures=len(scene.get("textures", [])),
                valid=valid and scene.get("asset", {}).get("version") == "2.0",
            )
    elif ext in (".docx", ".xlsx", ".pptx", ".epub"):
        with zipfile.ZipFile(file) as z:
            infos = z.infolist()
            if sum(i.file_size for i in infos) > 200 * 1024**2:
                raise ValueError("Uncompressed archive exceeds the limit.")
            needed = {
                ".docx": "word/document.xml",
                ".xlsx": "xl/workbook.xml",
                ".pptx": "ppt/presentation.xml",
                ".epub": "META-INF/container.xml",
            }[ext]
            result.update(
                type=ext[1:],
                entries=len(infos),
                valid=needed in z.namelist() and z.testzip() is None,
            )
    elif ext == ".pdf":
        with file.open("rb") as stream:
            stream.seek(max(0, size - 2048))
            result.update(
                type="PDF",
                valid=header.startswith(b"%PDF-") and b"%%EOF" in stream.read(),
                scope="header and EOF",
            )
    elif ext in (".txt", ".md", ".json", ".py"):
        text = file.read_text("utf-8-sig")
        if ext == ".json":
            json.loads(text)
        if ext == ".py":
            compile(text, "<artifact>", "exec")
        result.update(
            type=ext[1:], valid=True, characters=len(text), pii=pii_patterns(text)
        )
    else:
        raise ValueError("Unsupported file type.")
    return result
