"""AV-UPDATE-1. Trusted host code. Never execute an entrypoint from a package."""

from __future__ import annotations

import argparse
import ast
import configparser
import hashlib
import io
import json
import os
import re
import shutil
import stat
import sys
import tempfile
import unicodedata
import zipfile
from functools import lru_cache
from pathlib import Path

IDS = ("suite", "mtdl", "llm", "phi", "dna")
PHASES = ("plan", "stage", "migrate", "verify", "apply", "rollback")
ORIGINAL = (
    "Start-AI-Suite.py",
    "qwen4-stack/suite_batch.py",
    "qwen4-stack/suite_modes.py",
    "qwen4-stack/suite_resources.py",
    "qwen4-stack/suite_qwen_tasks.py",
)
MATRIX_FILES = (
    "suite_matrix.py",
    "suite_updates.py",
    "suite_matrix.js",
    "suite_matrix.css",
    "AI-Suite.exe",
)
LOCALIZED = (*MATRIX_FILES, "suite_locales.json")
SEEDS = (
    "qwen4-stack/artcraft-integration-2026-12-22.json",
    "qwen4-stack/blender-integration-2026-12-22.json",
    "qwen4-stack/comfyui-improvements-2026-12-22.json",
    "qwen4-stack/feed-presets-2026-12-22.json",
    "qwen4-stack/jarvis-system-2026-12-22.json",
    "qwen4-stack/preset-registry-2026-12-22.json",
    "qwen4-stack/suite-manager-2026-12-22.json",
    "qwen4-stack/suite-runtime-actions-2026-12-22.json",
    "qwen4-stack/suite-tree-strategy-2026-12-22.json",
    "qwen4-stack/unsloth-integration-2026-12-22.json",
    "AI-Suite-AnimateDiff-Starting-Image.json",
    "qwen4-stack/orchestrator-spec.yml",
    "qwen4-stack/program-registry.json",
)
ADDITIONS = (
    *LOCALIZED,
    *SEEDS,
    "qwen4-stack/suite_transport.py",
    *(
        "AI-Suite-CLI.exe",
        "AI-Suite-Original-7861.py",
        "AI-Suite-WebUI.py",
        "DESKTOP.md",
        "LICENSE",
        "LOCAL-ACTIONS.md",
        "NOTICE.md",
        "Start-Portable.py",
        "THIRD_PARTY.md",
        "qwen4-stack/anime-character-2026-12-22.py",
        "qwen4-stack/archive-search.py",
        "qwen4-stack/asr.py",
        "qwen4-stack/character-creator-2026-12-22.py",
        "qwen4-stack/character-training-2026-12-22.py",
        "qwen4-stack/classify-loras.py",
        "qwen4-stack/code-session-2026-12-22.py",
        "qwen4-stack/comfy-auto-free.py",
        "qwen4-stack/comfy.py",
        "qwen4-stack/comfyui-screen-setup-2026-12-22.py",
        "qwen4-stack/create-suite-shortcuts-2026-12-22.py",
        "qwen4-stack/daily-report.py",
        "qwen4-stack/feed-prep-2026-12-22.py",
        "qwen4-stack/image-cutout-compose-2026-12-22.py",
        "qwen4-stack/image-presets.py",
        "qwen4-stack/jarvis-automation-workers-2026-12-22.py",
        "qwen4-stack/jarvis-system-2026-12-22.py",
        "qwen4-stack/lfm3_router.py",
        "qwen4-stack/media-studio-2026-12-22.py",
        "qwen4-stack/model-knowledge.py",
        "qwen4-stack/model-loader.py",
        "qwen4-stack/model-maintenance.py",
        "qwen4-stack/model-registry.py",
        "qwen4-stack/objects-catalog-2026-12-22.py",
        "qwen4-stack/orchestrator.py",
        "qwen4-stack/planned-workers-2026-12-22.py",
        "qwen4-stack/prefill-modules-2026-12-22.py",
        "qwen4-stack/prefill-objects-2026-12-22.py",
        "qwen4-stack/preset-system-2026-12-22.py",
        "qwen4-stack/prompt-age-rules-2026-12-22.py",
        "qwen4-stack/prompt-language-complex-2026-12-22.py",
        "qwen4-stack/prompt-synonym-reinforcement-2026-12-22.py",
        "qwen4-stack/prompt-synonyms-expanded-2026-12-22.py",
        "qwen4-stack/slider-anatomy-details-2026-12-22.py",
        "qwen4-stack/slider-body-fat-2026-12-22.py",
        "qwen4-stack/slider-character-editor-2026-12-22.py",
        "qwen4-stack/slider-character-presets-2026-12-22.py",
        "qwen4-stack/slider-character-state-2026-12-22.py",
        "qwen4-stack/slider-expanded-2026-12-22.py",
        "qwen4-stack/slider-face-2026-12-22.py",
        "qwen4-stack/slider-face-details-2026-12-22.py",
        "qwen4-stack/slider-gape-states-2026-12-22.py",
        "qwen4-stack/slider-health-effects-2026-12-22.py",
        "qwen4-stack/slider-orgasm-state-2026-12-22.py",
        "qwen4-stack/slider-practice-hands-2026-12-22.py",
        "qwen4-stack/slider-pussy-muscle-2026-12-22.py",
        "qwen4-stack/slider-reference-sequence-2026-12-22.py",
        "qwen4-stack/slider-skin-hair-2026-12-22.py",
        "qwen4-stack/slider-tag-prefill-2026-12-22.py",
        "qwen4-stack/slider-youth-skin-2026-12-22.py",
        "qwen4-stack/suite-actions.json",
        "qwen4-stack/suite-api.py",
        "qwen4-stack/suite-capabilities.json",
        "qwen4-stack/suite-core.py",
        "qwen4-stack/suite-i18n.json",
        "qwen4-stack/suite-integration-next-2026-12-22.py",
        "qwen4-stack/suite-manager-2026-12-22.py",
        "qwen4-stack/suite-mcp.py",
        "qwen4-stack/suite-openapi.json",
        "qwen4-stack/suite-portable-installer-2026-12-22.py",
        "qwen4-stack/suite-runtime-integrate-2026-12-22.py",
        "qwen4-stack/suite-self-maintenance-2026-12-22.py",
        "qwen4-stack/suite-structure-2026-12-22.py",
        "qwen4-stack/suite-ui-menus-2026-12-22.py",
        "qwen4-stack/suite-ui-next-2026-12-22.py",
        "qwen4-stack/suite_apps.py",
        "qwen4-stack/suite_astra.py",
        "qwen4-stack/suite_astra_controls.py",
        "qwen4-stack/suite_astra_support.py",
        "qwen4-stack/suite_bench.py",
        "qwen4-stack/suite_commands.py",
        "qwen4-stack/suite_cpu.py",
        "qwen4-stack/suite_guard.py",
        "qwen4-stack/suite_handlers.py",
        "qwen4-stack/suite_image_brain.py",
        "qwen4-stack/suite_image_catalog.py",
        "qwen4-stack/suite_image_finish.py",
        "qwen4-stack/suite_image_player.py",
        "qwen4-stack/suite_image_studio.py",
        "qwen4-stack/suite_image_tail.py",
        "qwen4-stack/suite_loopback.py",
        "qwen4-stack/suite_neuralsplice.py",
        "qwen4-stack/suite_operations.py",
        "qwen4-stack/suite_profiles.py",
        "qwen4-stack/suite_prompt_router.py",
        "qwen4-stack/suite_review.py",
        "qwen4-stack/suite_training.py",
        "qwen4-stack/suite_unsloth_worker.py",
        "qwen4-stack/system-assistant-2026-12-22.py",
        "qwen4-stack/unified-image-pipeline.py",
        "suite.py",
    ),
)
V025_ADDITIONS = ADDITIONS
V026_ADDITIONS = (*V025_ADDITIONS, "prepare_cpu.py")
# Before these programs were part of the Suite, laptops could already have
# unrelated tools with the same filenames. Never read or update those paths.
LEGACY_TOOLS = {
    "qwen4-stack/classify-loras.py": "qwen4-stack/suite_lora_classifier.py",
    "qwen4-stack/daily-report.py": "qwen4-stack/suite_daily_report.py",
}
ADDITIONS = tuple(LEGACY_TOOLS.get(name, name) for name in V026_ADDITIONS)
ADDITIONS += ("qwen4-stack/suite_model_trust.py",)
PAYLOAD = (*ORIGINAL, *ADDITIONS)
SETTINGS = "qwen4-stack/suite-settings.json"
PIN = "qwen4-stack/suite-devices.local.json"
BASE = (
    "AI-Suite-WebUI.py",
    "AI-Suite-Original-7861.py",
    "qwen4-stack/suite-api.py",
    "qwen4-stack/suite_profiles.py",
    "qwen4-stack/orchestrator.py",
    "qwen4-stack/suite-core.py",
)
RESERVED = {7860, 7861, 7862, 7863, 8080, 8082, 8083, 8091, 8188, 8191, 8888, 11434}
LIMIT = 128 * 1024 * 1024


class Stop(Exception):
    """Only fixed codes, never values or user paths."""


def require(ok, code):
    if not ok:
        raise Stop(code)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def encode(obj):
    return (
        json.dumps(obj, sort_keys=True, ensure_ascii=False, allow_nan=False, indent=2)
        + "\n"
    ).encode()


def decode(raw):
    def unique(pairs):
        obj = dict(pairs)
        require(len(pairs) == len(obj), "DUPLICATE_KEY")
        return obj

    try:
        value = json.loads(
            raw.decode("utf-8-sig"),
            object_pairs_hook=unique,
            parse_constant=lambda _: require(False, "INVALID_NUMBER"),
        )
        require(isinstance(value, dict), "INVALID_OBJECT")
        return value
    except (UnicodeError, ValueError, RecursionError):
        raise Stop("INVALID_JSON") from None


def relative(name):
    require(
        isinstance(name, str)
        and len(name) <= 230
        and unicodedata.normalize("NFC", name) == name,
        "INVALID_PATH",
    )
    for part in name.split("/"):
        require(
            part
            and not re.search(r'[<>:"\\|?*\x00-\x1f]', part)
            and part[-1] not in " ."
            and part[0] != " "
            and not re.match(
                r"(?i)^(con|prn|aux|nul|clock\$|conin\$|conout\$|(?:com|lpt)[0-9¹²³]) *(?:\.|$)",
                part,
            ),
            "INVALID_PATH",
        )
    return name


def plain(path, *, directory=False, missing=False):
    require(
        path.is_absolute()
        and ".." not in path.parts
        and not str(path).startswith(("//", "\\\\")),
        "INVALID_ROOT",
    )
    for item in [*reversed(path.parents), path]:
        try:
            info = item.lstat()
        except FileNotFoundError:
            require(missing, "MISSING_FILE")
            return False
        require(
            not stat.S_ISLNK(info.st_mode)
            and not (getattr(info, "st_file_attributes", 0) & 1024),
            "LINK_BLOCKED",
        )
        if item != path or directory:
            require(stat.S_ISDIR(info.st_mode), "NOT_DIRECTORY")
        else:
            require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1, "NOT_PLAIN_FILE")
    return True


def read(path):
    plain(path)
    require(path.stat().st_size <= LIMIT, "SIZE_LIMIT")
    try:
        return path.read_bytes()
    except OSError as exc:
        if getattr(exc, "winerror", None) in (32, 33):
            raise TargetBusy(path, exc.winerror) from None
        raise


def create(path, data):
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    plain(path.parent, directory=True)
    with path.open("xb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())
    require(sha(read(path)) == sha(data), "COPY_FAILED")


def filelist(files):
    return "".join(
        sha(data) + "  " + name + "\n" for name, data in sorted(files.items())
    ).encode()


def unpack(data, expected, app):
    require(app in IDS and len(data) <= LIMIT and sha(data) == expected, "PACKAGE_HASH")
    files, seen = {}, set()
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        require(
            0 < len(z.infolist()) <= 4096
            and sum(f.file_size for f in z.infolist()) <= LIMIT,
            "SIZE_LIMIT",
        )
        for f in z.infolist():
            name = relative(f.orig_filename)
            require(
                f.filename == name
                and name.casefold() not in seen
                and stat.S_IFMT(f.external_attr >> 16) in (0, stat.S_IFREG)
                and not f.external_attr & 1024
                and not f.flag_bits & 1,
                "INVALID_MEMBER",
            )
            require(
                name.rsplit("/", 1)[-1].casefold() != "app-update.json"
                or name == "app-update.json",
                "MANIFEST_COUNT",
            )
            seen.add(name.casefold())
            files[name] = z.read(f)
    require(
        all(
            not any(parent.as_posix().casefold() in seen for parent in Path(n).parents)
            for n in files
        ),
        "PATH_COLLISION",
    )
    require(files.pop("files.sha256", None) == filelist(files), "FILE_LIST")
    m = decode(files.get("app-update.json", b""))
    require(
        m.get("schema") == "AV-UPDATE-1"
        and m.get("app_id") == app
        and m.get("no_start") is True
        and m.get("platform") == "windows-x64"
        and m.get("files_manifest") == "files.sha256"
        and all(
            isinstance(m.get(k), str) and re.fullmatch(r"[a-zA-Z0-9_.+-]{1,96}", m[k])
            for k in ("version", "revision", "build")
        ),
        "MANIFEST",
    )
    for phase in PHASES[:4] + ("rollback",):
        require(relative(m["entrypoints"][phase]) in files, "ENTRYPOINT")
    return m, files


def assignment(root, inventory):
    # A separately captured text inventory is input, never a discovery command.
    if inventory is None or not plain(root / PIN, missing=True):
        return "pending"
    pins = decode(read(root / PIN))
    rows = re.findall(
        r"^\s*((?:CUDA|Vulkan)\d+):\s*(.*?)\s*\(\d+ MiB",
        read(inventory).decode("utf-8-sig"),
        re.M,
    )
    require(len(dict(rows)) == len(rows), "AMBIGUOUS_DEVICE")
    for role, backend, vendor in (
        ("intel", "Vulkan", "intel"),
        ("rtx", "CUDA", "nvidia"),
    ):
        found = [
            d
            for d, name in rows
            if d.startswith(backend)
            and name.strip() == pins.get(role)
            and re.search(r"\b" + vendor + r"\b", name, re.I)
        ]
        require(len(found) == 1, "DEVICE_MISMATCH")
    return "inventory_match_only"


@lru_cache(maxsize=220)
def validate_python(body):
    # Key by bytes, so a changed file always triggers a fresh parse.
    ast.parse(body)


class Suite:
    def __init__(
        self,
        allow_missing=False,
        legacy=False,
        matrix_only=False,
        localized_only=False,
        v025=False,
        v026=False,
    ):
        self.allow_missing = allow_missing
        self.additions = (
            ()
            if legacy
            else MATRIX_FILES
            if matrix_only
            else LOCALIZED
            if localized_only
            else V025_ADDITIONS
            if v025
            else V026_ADDITIONS
            if v026
            else ADDITIONS
        )
        self.payload = (*ORIGINAL, *self.additions)
        self.paths = (*self.payload, SETTINGS)

    @staticmethod
    def defaults():
        return {
            "schema": 1,
            "qwen4_idle_seconds": 60,
            "mode_switch_policy": "manual",
            "language": "en",
            "ui_language": "en",
            "audit_log": True,
            "translation_languages": ["de", "tr", "fa", "ar"],
            "confirm_program_control": True,
            "confirm_gpu_actions": True,
            "audit_include_content": False,
            "warn_open_processes": True,
            **{
                k + "_language": "en"
                for k in ("source", "code", "api", "cli", "ai", "mcp")
            },
        }

    app = "suite"
    settings = SETTINGS
    paths = (*PAYLOAD, SETTINGS)

    def validate(self, root, manifest, files):
        require(
            manifest["config_schema"] == {"read": ["0", "1"], "write": "1"}
            and set(manifest["accepted_base"]) == set(self.payload),
            "SCHEMA",
        )
        for name in BASE:
            body = read(root / name)
            require(body.strip(), "MISSING_COMPONENT")
            validate_python(body)
        for name in self.payload:
            body = files["payload/" + name]
            if name.endswith(".py"):
                validate_python(body)
            elif name.endswith(".exe"):
                pe = int.from_bytes(body[60:64], "little")
                require(
                    body.startswith(b"MZ") and body[pe : pe + 6] == b"PE\0\0\x64\x86",
                    "INVALID_LAUNCHER",
                )
            else:
                require(body.decode("utf-8").strip(), "EMPTY_ASSET")
        mode = root / "qwen4-stack/suite-runtime-mode.json"
        if plain(mode, missing=True):
            require(decode(read(mode)).get("mode") in ("omp", "lu"), "MODE_CONFLICT")
        for name in ("models-omp.ini", "models-lu.ini", "models.ini"):
            ini = root / "models/llm/qwen4-35b-a3b" / name
            cfg = configparser.ConfigParser(interpolation=None, delimiters=("=",))
            cfg.read_string("[header]\n" + read(ini).decode("utf-8-sig"))
            require(
                {"qwen4-35b-a3b-iq2s", "qwen4-vision", "botpsy-0.8b"}
                <= set(cfg.sections()),
                "PROFILE_CONFLICT",
            )
        if plain(root / PIN, missing=True):
            pins = decode(read(root / PIN))
            for role, vendor in (("intel", "intel"), ("rtx", "nvidia")):
                require(
                    isinstance(pins.get(role), str) and vendor in pins[role].lower(),
                    "DEVICE_CONFLICT",
                )

    def migrate(self, data):
        if data is None:
            require(self.allow_missing, "MISSING_CONFIG")
            return encode(self.defaults())
        cfg = decode(data)
        schema = cfg.get("schema", 0)
        require(type(schema) is int and schema in (0, 1), "SCHEMA_CONFLICT")
        additions = {}
        if schema == 0:
            # Only named legacy fields can acquire runtime semantics.
            # The original nested objects and all unknown fields stay in place.
            for section, old, key in (
                ("qwen4", "idle_seconds", "qwen4_idle_seconds"),
                ("routing", "mode_switch_policy", "mode_switch_policy"),
                ("routing", "dynamic_devices", "dynamic_devices"),
                ("ports", "api", "api_port"),
                ("ports", "webui", "webui_port"),
                ("ports", "original", "original_port"),
                ("ports", "router", "router_port"),
                ("ports", "orchestrator", "orchestrator_port"),
            ):
                group = cfg.get(section)
                if not isinstance(group, dict) or old not in group:
                    continue
                v = group[old]
                if key in cfg:
                    require(
                        type(v) is type(cfg[key]) and v == cfg[key],
                        "MIGRATION_CONFLICT",
                    )
                else:
                    additions[key] = v
            cfg.update(additions)
        require(
            type(cfg.get("dynamic_devices", False)) is bool, "DEVICE_POLICY_CONFLICT"
        )
        require(
            cfg.get("mode_switch_policy", "manual") in ("automatic", "manual"),
            "MODE_CONFLICT",
        )
        delay = cfg.get("qwen4_idle_seconds", 60)
        require(type(delay) is int and delay > 0, "IDLE_CONFLICT")
        port = cfg.get("api_port")
        require(
            "api_port" not in cfg
            or type(port) is int
            and 1024 <= port <= 65535
            and port not in RESERVED - {7863},
            "API_PORT_CONFLICT",
        )
        for key, expected in (
            ("webui_port", 7860),
            ("original_port", 7861),
            ("orchestrator_port", 8091),
            ("router_port", 8080),
        ):
            require(
                type(cfg.get(key, expected)) is int
                and cfg.get(key, expected) == expected,
                "PORT_CONFLICT",
            )
        if schema == 1:
            return data
        # Preserve every original JSON value lexeme, including unknown decimal fields.
        # Only replace an existing top-level schema token or insert missing keys.
        text = data.decode("utf-8-sig")
        defaults = {
            "schema": 1,
            "mode_switch_policy": "manual",
            "qwen4_idle_seconds": 60,
        }
        if "schema" in cfg:
            decoder = json.JSONDecoder()

            def skip(i):
                while text[i] in " \t\r\n":
                    i += 1
                return i

            cursor = skip(0) + 1
            while True:
                name, cursor = decoder.raw_decode(text, skip(cursor))
                begin = skip(skip(cursor) + 1)
                _, cursor = decoder.raw_decode(text, begin)
                if name == "schema":
                    text = text[:begin] + "1" + text[cursor:]
                    break
                cursor = skip(cursor) + 1
        insert = {**additions, **{k: v for k, v in defaults.items() if k not in cfg}}
        if insert:
            end = text.rindex("}")
            text = (
                text[:end]
                + ("," if cfg else "")
                + json.dumps(insert)[1:-1]
                + text[end:]
            )
        return (
            b"\xef\xbb\xbf" if data.startswith(b"\xef\xbb\xbf") else b""
        ) + text.encode()


class Blocked(Stop):
    """Preserve the machine-readable code. Details are only for local display."""

    def __init__(self, findings):
        super().__init__(findings[0][0])
        self.findings = tuple(findings)


class TargetBusy(Stop):
    """Only expose the fixed target name, never a full local path."""

    def __init__(self, path, error):
        super().__init__("TARGET_IN_USE" if error in (32, 33) else "TARGET_BLOCKED")
        self.target = next(
            (
                Path(n).name
                for n in (*PAYLOAD, SETTINGS)
                if Path(n).name.casefold() == path.name.casefold()
            ),
            "Target file",
        )


def probe_target(path):
    """Test replacement rights and Windows sharing restrictions without truncation."""
    if os.name != "nt" or not plain(path, missing=True):
        return
    import ctypes as ct
    from ctypes import wintypes as w

    kernel = ct.WinDLL("kernel32", use_last_error=True)
    acquire = kernel.CreateFileW
    acquire.restype = w.HANDLE
    acquire.argtypes = (
        w.LPCWSTR,
        w.DWORD,
        w.DWORD,
        w.LPVOID,
        w.DWORD,
        w.DWORD,
        w.HANDLE,
    )
    close = kernel.CloseHandle
    close.argtypes = (w.HANDLE,)
    close.restype = w.BOOL
    # DELETE access, exclusive share, OPEN_EXISTING, FILE_FLAG_OPEN_REPARSE_POINT.
    # No delete-on-close, no writes. Release immediately after the preflight.
    handle = acquire(str(path), 0x10000, 0, None, 3, 0x00200000, None)
    if handle == ct.c_void_p(-1).value:
        raise TargetBusy(path, ct.get_last_error())
    require(close(handle), "TARGET_BLOCKED")


def stopped(roots, *, launcher=None, notice=None):
    """Collect all Windows preflight hits without exposing command lines."""
    require(sys.platform == "win32" and sys.maxsize > 2**32, "WINDOWS_X64_REQUIRED")
    import psutil

    listeners = sorted(
        {
            (c.laddr.port, c.pid or 0)
            for c in psutil.net_connections(kind="tcp")
            if c.status == "LISTEN" and c.laddr.port in RESERVED
        }
    )
    parent_pid = psutil.Process().ppid()
    scripts = {
        Path(x).name.casefold(): Path(x).name
        for x in (
            *BASE,
            *ORIGINAL,
            *LOCALIZED,
            "AI-Suite-CLI.exe",
            "suite.py",
            "qwen4-stack/suite-mcp.py",
        )
    }
    targets = {Path(x).name.casefold(): Path(x).name for x in PAYLOAD}
    names, hits = {}, []
    for proc in psutil.process_iter(["pid", "name", "exe", "cmdline"]):
        if proc.pid == os.getpid():
            continue
        info = proc.info
        name = info["name"] or ""
        names[proc.pid] = (
            name
            if name.isprintable()
            and len(name) <= 100
            and not ("/" in name or chr(92) in name)
            else "unknown"
        )
        if proc.pid == parent_pid:
            if name.lower() == "py.exe" or (
                launcher and info["exe"] and Path(info["exe"]) == launcher
            ):
                continue  # Only the exact launcher waiting for this Python child.
        if name.lower() in ("llama-server.exe", "ollama.exe"):
            hits.append(("WORKER_PRESENT", proc.pid, "Model server running"))
            continue
        if (
            name.lower() in ("python.exe", "pythonw.exe", "python3.exe")
            and info["cmdline"] is None
        ):
            hits.append(("PROCESS_UNKNOWN", proc.pid, "Cannot read Python invocation"))
            continue
        reason = None
        soft = (
            notice is not None
            and len(roots) == 1
            and info["exe"]
            and name.casefold() in ("node.exe", "notepad.exe")
            and Path(info["exe"]).name.casefold() == name.casefold()
            and Path(info["exe"]).is_absolute()
        )
        for i, arg in enumerate([info["exe"], *(info["cmdline"] or [])]):
            if not arg:
                continue
            token = (
                arg.split("=", 1)[1]
                if i and arg.startswith("-") and "=" in arg
                else arg
            )
            path = Path(token.strip('"'))
            leaf = path.name.rstrip(" .").casefold()
            script = scripts.get(leaf)
            if not script and (
                not path.is_absolute()
                or any(path.is_relative_to(root) for root in roots)
            ):
                script = targets.get(leaf)
            if script or leaf == Path(SETTINGS).name.casefold():
                reason = (
                    "Script in command: " + script
                    if script
                    else "Suite settings in command"
                )
                soft = False
                break
            if any(path.is_relative_to(root) for root in roots):
                if not reason:
                    reason = (
                        "Executable located in the Suite directory"
                        if i == 0
                        else "Command refers to the Suite directory"
                    )
                if (
                    i == 0
                    or ".." in path.parts
                    or path.suffix.casefold()
                    in (".py", ".pyw", ".ps1", ".bat", ".cmd", ".exe")
                ):
                    soft = False
        if reason:
            if soft:
                notice(proc.pid, names[proc.pid])
            else:
                hits.append(("PROCESS_PRESENT", proc.pid, reason))
    ports = [
        ("LISTENER_PRESENT", pid, f"Reserved TCP port {port} in use")
        for port, pid in listeners
    ]
    if ports or hits:
        raise Blocked(
            [
                (code, pid, names.get(pid, "unknown"), why)
                for code, pid, why in ports + hits
            ]
        )


def replace(path, data, expected):
    """Only replace approved existing plain files, never directories."""
    require(sha(read(path)) == expected, "TARGET_CHANGED")
    if sha(data) == expected:
        return
    fd, filename = tempfile.mkstemp(prefix=".av-", dir=path.parent)
    tmp = Path(filename)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        shutil.copymode(path, tmp)
        require(
            sha(read(path)) == expected and sha(read(tmp)) == sha(data),
            "TARGET_CHANGED",
        )
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


def previous(path, optional=False):
    if optional and not plain(path, missing=True):
        return None
    return read(path)


def write_new(path, body):
    # Same-volume, exclusive publication. Never replace a concurrently created file.
    plain(path.parent, directory=True)
    fd, filename = tempfile.mkstemp(prefix=".av-new-", dir=path.parent)
    tmp = Path(filename)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(body)
            stream.flush()
            os.fsync(stream.fileno())
        require(read(tmp) == body, "COPY_FAILED")
        if os.name == "nt":
            os.rename(tmp, path)
        else:
            os.link(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


class Group:
    """A reviewed set of one or five independent adapters. No plugin discovery."""

    def __init__(self, entries, work, *, adapters=None, guard=stopped):
        adapters = {"suite": Suite()} if adapters is None else adapters
        require(len(entries) in (1, 5), "INCOMPLETE_SET")
        self.work, self.guard = Path(work), guard
        self.roots, self.packages, self.adapters, self.inventory = {}, {}, {}, {}
        plain(self.work.parent, directory=True)
        plain(self.work, directory=True, missing=True)
        for entry in entries:
            app = entry["app_id"]
            require(app in IDS and app not in self.roots, "DUPLICATE_ID")
            root = Path(entry["root"])
            plain(root, directory=True)
            m, files = unpack(read(Path(entry["package"])), entry["sha256"], app)
            require(sha(filelist(files)) == entry.get("files_sha256"), "LIST_HASH")
            require(
                sha(files["app-update.json"]) == entry.get("manifest_sha256"),
                "MANIFEST_HASH",
            )
            require(m["revision"] == entry["revision"], "REVISION_MISMATCH")
            require(
                app in adapters and adapters[app].app == app, "ADAPTER_NOT_REVIEWED"
            )
            self.inventory[app] = (
                Path(entry["inventory"]) if entry.get("inventory") else None
            )
            self.roots[app] = root
            self.packages[app] = m, files, entry["sha256"]
            self.adapters[app] = adapters[app]
        locations = [self.work, *self.roots.values()]
        for i, location in enumerate(locations):
            for other in locations[:i]:
                require(
                    not location.resolve().is_relative_to(other.resolve())
                    and not other.resolve().is_relative_to(location.resolve()),
                    "OVERLAP",
                )

    def result(self, phase, rows, status="ok"):
        return {
            "phase": phase,
            "status": status,
            "no_start": True,
            "services_started": 0,
            "return_path": "rollback",
            "activation": "withheld",
            "apps": [
                {
                    "app_id": app,
                    "version": m["version"],
                    "revision": m["revision"],
                    "schema_before": rows[app]["schema"],
                    "schema_after": (
                        rows[app]["schema"]
                        if phase == "rollback"
                        else m["config_schema"]["write"]
                    ),
                    "change": "overlay"
                    if rows[app]["before"] != rows[app]["after"]
                    else "none",
                    "conflicts": [],
                    "check": "offline",
                    "local_assignment": (
                        assignment(self.roots[app], self.inventory[app])
                        if app == "suite" and phase in ("plan", "verify")
                        else "pending"
                    ),
                }
                for app, (m, _, _) in self.packages.items()
            ],
        }

    def snapshot(self, saved=False):
        rows, data = {}, {}
        for app, adapter in self.adapters.items():
            root = self.roots[app]
            m, files, digest = self.packages[app]
            if not saved:
                adapter.validate(root, m, files)
            base = self.work / "before" / app if saved else root
            old = {
                n: previous(
                    base / relative(n),
                    n in getattr(adapter, "additions", ())
                    or (
                        n == adapter.settings
                        and getattr(adapter, "allow_missing", False)
                    ),
                )
                for n in adapter.paths
            }
            new = {}
            conflicts = []
            for name, body in old.items():
                if name == adapter.settings:
                    new[name] = adapter.migrate(body)
                    require(adapter.migrate(new[name]) == new[name], "NOT_IDEMPOTENT")
                elif app == "suite" and name in SEEDS and body is not None:
                    # Existing local presets and registry entries are never overwritten.
                    new[name] = body
                else:
                    new[name] = files["payload/" + name]
                    approved = (
                        (body is None and name in getattr(adapter, "additions", ()))
                        or (body is not None and sha(body) in m["accepted_base"][name])
                        or body == new[name]
                    )
                    if not approved:
                        conflicts.append(name)
            if conflicts:
                for name in conflicts:
                    print("Unbekannter lokaler Dateistand:", name)
                print(
                    f"{len(conflicts)} Dateikonflikt(e). Keine Dateien überschrieben."
                )
                raise Stop("LOCAL_CHANGE")
            rows[app] = {
                "package": digest,
                "root": sha(str(root).encode()),
                "schema": "absent"
                if old[adapter.settings] is None
                else str(decode(old[adapter.settings]).get("schema", 0)),
                "before": {
                    k: sha(v) if v is not None else None for k, v in old.items()
                },
                "after": {k: sha(v) for k, v in new.items()},
            }
            data[app] = old, new
        return rows, data

    def check(self):
        self.guard(list(self.roots.values()))
        rows, data = self.snapshot()
        need = 0
        for app, (old, new) in data.items():
            if app == "suite":
                assignment(self.roots[app], self.inventory[app])
            need += sum(len(v) for v in old.values() if v is not None) + sum(
                map(len, new.values())
            )
            require(
                shutil.disk_usage(self.roots[app]).free
                > sum(map(len, new.values())) + 1048576,
                "DISK_SPACE",
            )
            for name in old:
                p = self.roots[app] / name
                if app == "suite" and old[name] is not None and old[name] != new[name]:
                    probe_target(p)
                if old[name] is None:
                    plain(p.parent, directory=True)
                    require(os.access(p.parent, os.W_OK), "TARGET_BLOCKED")
                    continue
                require(
                    os.access(p.parent, os.W_OK)
                    and os.access(p, os.W_OK)
                    and p.stat().st_mode & stat.S_IWUSR,
                    "TARGET_BLOCKED",
                )
        require(shutil.disk_usage(self.work.parent).free > need + 1048576, "DISK_SPACE")
        return rows, data

    def run(self, phase):
        require(phase in PHASES, "PHASE")
        if phase == "rollback":
            return self.rollback()
        rows, data = self.check()
        if phase == "plan":
            return self.result(phase, rows)
        ledger = self.work / "snapshot.json"
        if phase == "stage":
            self.work.mkdir(mode=0o700, exist_ok=False)
            for app, (old, new) in data.items():
                for name, body in old.items():
                    if body is not None:
                        create(self.work / "before" / app / name, body)
                    if name != self.adapters[app].settings:
                        create(self.work / "after" / app / name, new[name])
            create(ledger, encode(rows))
            return self.result(phase, rows)
        require(read(ledger) == encode(rows), "BASE_DRIFT")
        for app, (old, new) in data.items():
            for name, body in old.items():
                require(
                    previous(self.work / "before" / app / name, body is None) == body,
                    "BACKUP_CHANGED",
                )
                dest = self.work / "after" / app / name
                if (
                    phase == "migrate"
                    and name == self.adapters[app].settings
                    and not plain(dest, missing=True)
                ):
                    create(dest, new[name])
                require(read(dest) == new[name], "STAGE_CHANGED")
        if phase != "apply":
            return self.result(phase, rows)
        create(self.work / "applying", encode({"snapshot": sha(encode(rows))}))
        try:
            for app, (old, new) in data.items():
                self.guard(list(self.roots.values()))
                for name, body in new.items():
                    if old[name] is None:
                        write_new(self.roots[app] / name, body)
                    else:
                        replace(self.roots[app] / name, body, sha(old[name]))
            for app, (_, new) in data.items():
                self.adapters[app].validate(self.roots[app], *self.packages[app][:2])
                for name, body in new.items():
                    require(read(self.roots[app] / name) == body, "POSTCHECK")
            create(self.work / "applied", b"offline")
        except BaseException:
            try:
                self.rollback()
            except BaseException:
                raise Stop("RECOVERY_REQUIRED") from None
            raise Stop("FAILED_ROLLED_BACK") from None
        return self.result(phase, rows)

    def sequence(self, apply=False):
        phases = ["plan", "stage", "migrate", "verify"]
        if apply:
            phases.append("apply")
        return {
            "no_start": True,
            "activation": "withheld",
            "status": "ok",
            "phases": [self.run(phase) for phase in phases],
        }

    def rollback(self):
        self.guard(list(self.roots.values()))
        rows, data = self.snapshot(saved=True)
        require(
            read(self.work / "snapshot.json") == encode(rows)
            and read(self.work / "applying") == encode({"snapshot": sha(encode(rows))}),
            "BACKUP_CHANGED",
        )
        actions = []
        for app, (old, new) in data.items():
            for name, body in old.items():
                path = self.roots[app] / name
                current = previous(path, body is None)
                require(current in (body, new[name]), "ROLLBACK_CONFLICT")
                if current != body:
                    if app == "suite":
                        probe_target(path)
                    actions.append((path, body, sha(current)))
        for path, body, digest in reversed(actions):
            if body is None:
                require(sha(read(path)) == digest, "ROLLBACK_CONFLICT")
                path.unlink()
            else:
                replace(path, body, digest)
        for app, (old, _) in data.items():
            for name, body in old.items():
                require(
                    previous(self.roots[app] / name, body is None) == body,
                    "RECOVERY_REQUIRED",
                )
        return self.result("rollback", rows, "restored")


def main():
    ap = argparse.ArgumentParser(description="AV-UPDATE-1 offline only")
    ap.add_argument("phase", choices=PHASES + ("prepare", "install-offline"))
    ap.add_argument("--set", type=Path, required=True)
    ap.add_argument("--approve-offline", action="store_true")
    args = ap.parse_args()
    try:
        if args.phase in ("apply", "rollback", "install-offline"):
            require(args.approve_offline, "APPROVAL_REQUIRED")
        config = decode(read(args.set))
        group = Group(config["apps"], config["work"])
        if args.phase in ("prepare", "install-offline"):
            result = group.sequence(apply=args.phase == "install-offline")
        else:
            result = group.run(args.phase)
        print(json.dumps(result))
        return 0
    except (Exception, KeyboardInterrupt) as exc:
        code = str(exc) if isinstance(exc, Stop) else "BLOCKED_" + type(exc).__name__
        packages = group.packages if "group" in locals() else {}
        print(
            json.dumps(
                {
                    "phase": args.phase,
                    "status": "blocked",
                    "no_start": True,
                    "apps": [
                        {"app_id": a, "version": p[0]["version"]}
                        for a, p in packages.items()
                    ],
                    "return_path": "rollback"
                    if code == "RECOVERY_REQUIRED"
                    else "inspect",
                    "conflicts": [code],
                    "activation": "withheld",
                }
            )
        )
        return 2


if __name__ == "__main__":
    sys.exit(main())
