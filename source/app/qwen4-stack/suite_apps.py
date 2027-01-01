"""Local companion applications for the portable profile. No global app settings."""

import base64
import http.client
import json
import os
import re
import signal
import socket
import sqlite3
import subprocess
import sys
import time
from contextlib import ExitStack
from pathlib import Path
from urllib.parse import urlencode

from suite_v3 import GUI as GUI
from suite_v3 import paths as paths

ROOT = Path(__file__).resolve().parents[1]
PORTS = {"comfy": 8188, "unsloth": 8888, "kiwix": 8191}


def installed():
    apps = ROOT.parent / "AI-Suite-runtime" / "apps"
    from suite_v3 import inventory

    return inventory(apps)


def request(name, path, data=None, binary=False):
    if name == "comfy":
        path = "/api" + path
    con = http.client.HTTPConnection("127.0.0.1", PORTS[name], timeout=5)
    try:
        con.request(
            "GET" if data is None else "POST",
            path,
            None if data is None else json.dumps(data),
            {"Content-Type": "application/json"},
        )
        res = con.getresponse()
        raw = res.read(2_000_000)
        if res.status != 200:
            raise RuntimeError(f"{name} HTTP {res.status}")
        return raw if binary else json.loads(raw)
    finally:
        con.close()


def verify(name):
    if name == "kiwix":
        return b"CopperMoon" in request(name, "/content/beispiel/archiv", binary=True)
    if name == "comfy":
        return request(name, "/system_stats")["devices"][0]["type"] == "cpu"
    data = request(name, "/api/health")
    return (
        data["status"] == "healthy"
        and "Unsloth" in data["service"]
        and data["chat_only"]
    )


def stop(process):
    if os.name == "nt":
        from suite_cpu import stop_child

        stop_child(process)
        return
    try:
        os.killpg(process.pid, signal.SIGTERM)
        process.wait(timeout=7)
    except subprocess.TimeoutExpired:
        os.killpg(process.pid, signal.SIGKILL)
        process.wait()
    except ProcessLookupError:
        process.poll()


def sample_image():
    """Exercise the CPU graph and validate the returned PNG, without a checkpoint."""
    from io import BytesIO

    from PIL import Image

    graph = {
        "1": {
            "class_type": "EmptyImage",
            "inputs": {"width": 64, "height": 64, "batch_size": 1, "color": 0x2468AC},
        },
        "2": {"class_type": "PreviewImage", "inputs": {"images": ["1", 0]}},
    }
    key = request("comfy", "/prompt", {"prompt": graph})["prompt_id"]
    for _ in range(120):
        entry = request("comfy", "/history/" + key).get(key)
        if entry:
            if not entry["status"]["completed"]:
                raise RuntimeError("ComfyUI graph failed")
            source = entry["outputs"]["2"]["images"][0]
            raw = request("comfy", "/view?" + urlencode(source), binary=True)
            with Image.open(BytesIO(raw)) as image:
                if image.size != (64, 64) or image.convert("RGB").getpixel((0, 0)) != (
                    36,
                    104,
                    172,
                ):
                    raise RuntimeError("Unexpected ComfyUI image")
            return
        time.sleep(0.25)
    raise TimeoutError("ComfyUI graph")


def seed(file, obj):
    if file.is_symlink() or file.resolve() != file.absolute():
        raise PermissionError("Unsafe configuration location")
    file.parent.mkdir(parents=True, exist_ok=True)
    if not file.exists():
        with file.open("x", encoding="utf8") as handle:
            json.dump(obj, handle, ensure_ascii=False)


def lu_profile(data_dir, cpu):
    """New Linux demo profile only. LU 3.1.9 uses WebKitGTK and provider schema v2."""
    storage = data_dir / "com.purpledoubled.locally-uncensored/localstorage"
    storage.mkdir(parents=True, exist_ok=True, mode=0o700)
    target = storage / "tauri_localhost_0.localstorage"
    # Never modify an existing user's database or migrate login state.
    target.touch(mode=0o600, exist_ok=False)
    provider = {
        "id": "openai",
        "name": "AI Suite · llama.cpp",
        "enabled": True,
        "baseUrl": f"http://127.0.0.1:{cpu.port}/v1",
        "isLocal": True,
        "managed": False,
        "apiKey": base64.b64encode(cpu.key[::-1].encode("ascii")).decode("ascii"),
    }
    state = {
        "version": 2,
        "state": {"providers": {"openai": provider}, "engineOptedOut": True},
    }
    db = sqlite3.connect(target)
    try:
        with db:
            db.execute(
                "CREATE TABLE ItemTable (key TEXT UNIQUE ON CONFLICT REPLACE, value BLOB NOT NULL ON CONFLICT FAIL)"
            )
            db.execute(
                "INSERT INTO ItemTable VALUES (?, ?)",
                ("lu-providers", json.dumps(state).encode("utf-16le")),
            )
    finally:
        db.close()


def mcp_entry():
    # Keep the parent bootstrap in control of role selection for new OMP profiles.
    launcher = ROOT / ("AI-Suite-CLI.exe" if os.name == "nt" else "AI-Suite")
    if (
        launcher.is_file()
        and not launcher.is_symlink()
        and launcher.resolve() == launcher
    ):
        return {"command": str(launcher), "args": ["--mcp"]}
    if os.name == "nt":
        raise PermissionError("Suite CLI missing. Repair required.")
    return {
        "command": sys.executable,
        "args": ["-sP", "-B", str(ROOT / "suite.py"), "--mcp"],
    }


def omp_config(folder, cpu):
    provider = {
        "api": "openai-completions",
        "apiKey": "SUITE_OMP_KEY",
        "authHeader": True,
        "baseUrl": f"http://127.0.0.1:{cpu.port}/v1",
        "models": [
            {
                "id": model,
                "name": model,
                "contextWindow": 4096,
                "maxTokens": 256,
                "reasoning": False,
                "input": ["text"],
                "cost": {"input": 0, "output": 0, "cacheRead": 0, "cacheWrite": 0},
            }
            for model in ("granite-1b", "qwen2.5-0.5b")
        ],
    }
    seed(folder / "models.yml", {"providers": {"suite": provider}})
    seed(
        folder / "mcp.json",
        {"mcpServers": {"ai-suite": mcp_entry()}},
    )


class Companions(ExitStack):
    def __init__(self, runtime, profiles=None):
        super().__init__()
        self.base = runtime / "apps"
        self.profiles = profiles or self.base / "profiles"
        self.bin = paths(self.base, os.name == "nt")
        self.jobs = {}

    def profile(self, name):
        if name not in self.bin:
            raise PermissionError("Unknown companion")
        home = self.profiles / name
        if home.is_symlink() or home.resolve() != home.absolute():
            raise PermissionError("Unsafe companion profile")
        home.mkdir(parents=True, exist_ok=True)
        env = dict(
            os.environ,
            HOME=str(home),
            XDG_CONFIG_HOME=str(home / ".config"),
            XDG_CACHE_HOME=str(home / "cache"),
            XDG_DATA_HOME=str(home / ".local/share"),
            DOCKER_CONFIG=str(home / ".docker"),
            BROWSER=os.devnull,
            UNSLOTH_STUDIO_HOME=str(self.base / "unsloth"),
            APPDIR=str(self.bin[name].parent),
            LIBGL_ALWAYS_SOFTWARE="1",
            WEBKIT_DISABLE_DMABUF_RENDERER="1",
            PATH=str(self.base / "bin") + os.pathsep + os.environ["PATH"],
        )
        if os.name == "nt":
            env.update(
                USERPROFILE=str(home),
                APPDATA=str(home / "AppData/Roaming"),
                LOCALAPPDATA=str(home / "AppData/Local"),
            )
        from suite_v3 import private_environment

        env = private_environment(env)
        if name in ("omp", "omp-studio"):
            seed(
                home / ".omp/agent/mcp.json",
                {"mcpServers": {"ai-suite": mcp_entry()}},
            )
        if name in ("unsloth", "comfy"):
            from suite_transport import python_worker_environment

            env = python_worker_environment(env)
        return home, env

    def spawn(self, name, cmd, env, cwd):
        from suite_v3 import companion

        companion(cmd[0], python=name == "comfy")
        log = self.base / "logs" / (name + "-suite.log")
        log.parent.mkdir(exist_ok=True)
        with log.open("wb") as f:
            child = subprocess.Popen(
                cmd,
                env=env,
                cwd=cwd,
                stdout=f,
                stderr=subprocess.STDOUT,
                stdin=subprocess.DEVNULL,
                start_new_session=os.name != "nt",
            )
        self.jobs[name] = child
        self.callback(stop, child)

    def alive(self):
        for name, child in self.jobs.items():
            if child.poll() is not None:
                raise RuntimeError(
                    f"{name} exited ({child.returncode}). See apps/logs/{name}-suite.log"
                )

    def start(self):
        cmds = {
            "comfy": [
                self.base / "ComfyUI/main.py",
                "--cpu",
                "--listen",
                "127.0.0.1",
                "--port",
                "8188",
                "--disable-auto-launch",
                "--disable-all-custom-nodes",
                "--offline",
            ],
            "unsloth": ["studio", "-H", "127.0.0.1", "-p", "8888"],
            "kiwix": [
                "-i",
                "127.0.0.1",
                "-p",
                "8191",
                "-b",
                self.base / "demo/Sample.zim",
            ],
        }
        for name in cmds:
            port = PORTS[name]
            with socket.socket() as sock:
                if os.name != "nt":
                    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
                sock.bind(("127.0.0.1", port))
        for name, args in cmds.items():
            home, env = self.profile(name)
            self.spawn(name, [self.bin[name], *args], env, home)
        pending = set(cmds)
        deadline = time.monotonic() + 150
        while pending:
            self.alive()
            for name in list(pending):
                try:
                    if verify(name):
                        pending.remove(name)
                except (OSError, http.client.HTTPException):
                    pass
            if time.monotonic() > deadline:
                raise TimeoutError(sorted(pending))
            time.sleep(0.3)

    def desktop(self, cpu, temp):
        for name in GUI:
            home, env = self.profile(name)
            config = Path(
                env.get("APPDATA") if os.name == "nt" else env["XDG_CONFIG_HOME"]
            )
            cmd = [self.bin[name]]
            if name == "obsidian":
                seed(
                    config / "obsidian/obsidian.json",
                    {
                        "vaults": {
                            "a15e1ab000000001": {
                                "path": os.environ["OBSIDIAN_VAULT"],
                                "ts": 1798410000000,
                                "open": True,
                            }
                        },
                        "disableAutoUpdate": True,
                    },
                )
            if name in ("obsidian", "omp-studio"):
                cmd.append("--disable-gpu")
            if name == "omp-studio":
                folder = temp / "omp-session"
                omp_config(folder, cpu)
                env.update(PI_CODING_AGENT_DIR=str(folder), SUITE_OMP_KEY=cpu.key)
            if name == "lu" and sys.platform == "linux":
                env["XDG_DATA_HOME"] = str(temp / "lu-session")
                lu_profile(temp / "lu-session", cpu)
            if name == "lu":
                seed(
                    config / "locally-uncensored/config.json",
                    {
                        "comfyui_port": 8188,
                        "comfyui_autostart": False,
                        "comfyui_path": str(self.base / "ComfyUI"),
                    },
                )
            if name in ("readest", "kiwix-desktop"):
                cmd.append(
                    self.base
                    / "demo"
                    / ("Sample.epub" if name == "readest" else "Sample.zim")
                )
            if (
                name == "kiri"
                and (self.base / "bin/kiri-window-local").is_file()
                and sys.platform == "linux"
            ):
                cmd = [self.base / "bin/kiri-window-local"]
            self.spawn(name, cmd, env, home)

    def test_omp_chat(self, cpu):
        home, env = self.profile("omp")
        model = "granite-1b"
        omp_config(home / ".omp/agent", cpu)
        env.update(SUITE_OMP_KEY=cpu.key)
        prompt = "What is the capital of France? Reply with one word."
        proc = subprocess.run(
            [
                self.bin["omp"],
                "--offline",
                "--no-tools",
                "--no-session",
                "--no-title",
                "--no-skills",
                "--no-context-files",
                "--no-rules",
                "--thinking=off",
                "--system-prompt=Answer with one word.",
                "--model=suite/" + model,
                "-p",
                prompt,
            ],
            env=env,
            cwd=home,
            capture_output=True,
            timeout=85,
        )
        if proc.returncode or b"paris" not in proc.stdout.lower():
            raise RuntimeError("OMP did not answer via the local Granite server")

    def check(self, desktop, cpu):
        self.alive()
        sample_image()
        home, env = self.profile("omp")
        proc = subprocess.run(
            [self.bin["omp"], "render-system"],
            env=env,
            cwd=home,
            capture_output=True,
            timeout=45,
            check=True,
        )
        found = re.search(rb"MCP server ai-suite: (\d+) tools", proc.stdout)
        if not found or int(found[1]) < 99:
            raise RuntimeError("OMP did not discover the Suite MCP tools")
        result = {
            "omp_mcp_tools": int(found[1]),
            "comfy_png": "64x64",
            "unsloth": "chat-only",
            "kiwix": "CopperMoon",
        }
        self.test_omp_chat(cpu)
        result["omp_granite_via_router"] = "Paris"
        if desktop and sys.platform == "linux":
            for _ in range(45):
                self.alive()
                tree = subprocess.check_output(
                    ["xwininfo", "-root", "-tree"], timeout=5
                ).decode(errors="replace")
                windows = [
                    line
                    for line in tree.splitlines()
                    if re.search(r"\b\d{3,4}x\d{3,4}\+", line)
                ]
                missing = [
                    title
                    for title in (
                        "Obsidian",
                        "OMP Studio",
                        '"LU"',
                        '"Kiri"',
                        "Readest",
                        "Kiwix",
                    )
                    if not any(title in line for line in windows)
                ]
                if (
                    not missing
                    and sum("Sample archive" in line for line in windows) >= 3
                ):
                    break
                time.sleep(1)
            else:
                raise RuntimeError(
                    f"Missing desktop windows {missing} or sample documents"
                )
            result["windows"] = list(GUI)
            _, env = self.profile("kiri")
            probe = subprocess.run(
                [self.bin["kiri"], "engine", "status", "--json"],
                env=env,
                capture_output=True,
                timeout=8,
            )
            result["kiri_engine"] = json.loads(probe.stdout)["state"]
            if not (probe.returncode == 1 and result["kiri_engine"] == "not_running"):
                probe.check_returncode()
            log = (self.base / "logs/lu-suite.log").read_text(errors="replace")
            if "Already running on port 8188" not in log:
                raise RuntimeError("LU did not confirm the shared ComfyUI instance")
            result["lu_comfy"] = 8188
        self.alive()
        for name in PORTS:
            if name in self.jobs and not verify(name):
                raise RuntimeError(name)
        return result


# GPU imports run in the selected worker, never in a CPU helper or the UI.
_COMFY_PROBE = r"""
import sys,json,platform,importlib.metadata as md,importlib.util as util,os
jit=getattr(sys,"_jit",None)
row=dict(platform=sys.platform,python=platform.python_version(),gil=getattr(sys,"_is_gil_enabled",lambda:True)(),jitAvailable=bool(jit and jit.is_available()),jitEnabled=bool(jit and jit.is_enabled()),active=None)
for name in ("torch","torchvision","torchaudio","comfy-kitchen","xformers","triton-windows" if sys.platform=="win32" else "triton"):
    try: row[name]=md.version(name)
    except md.PackageNotFoundError: row[name]=None
row["vapoursynth"]=util.find_spec("vapoursynth") is not None
try:
    import torch
    row["cuda"]=torch.version.cuda
    row["script"]=callable(getattr(torch.jit,"script",None))
    row["nvidia"]=torch.cuda.is_available() and bool(torch.version.cuda)
    if row["nvidia"] and row["comfy-kitchen"]:
        import triton
        row["tritonImport"]=triton.__version__
        import comfy_kitchen
        row["kitchenImport"]=True
        backend=comfy_kitchen.list_backends().get("triton",{})
        row["available"]=backend.get("available",False)
        row["disabledInProbe"]=backend.get("disabled")
except Exception as exc:
    row["probeError"]=type(exc).__name__
print(json.dumps(row))
"""


def comfy_options(script, status, env):
    # CPU companions never call this. Disable wins over every auto selection.
    choice = env.get("SUITE_COMFY_TRITON", "auto").casefold()
    try:
        options = (script.parent / "comfy/cli_args.py").read_text("utf8")
    except OSError:
        return []
    if choice in ("0", "off", "false", "disabled"):
        return (
            ["--disable-triton-backend"]
            if "--disable-triton-backend" in options
            else []
        )
    dist = "triton-windows" if status.get("platform") == "win32" else "triton"
    if (
        "--enable-triton-backend" in options
        and status.get(dist)
        and status.get("tritonImport")
        and status.get("kitchenImport")
        and status.get("nvidia")
        and status.get("gil")
        and status.get("available") is True
    ):
        return ["--enable-triton-backend"]
    return []


def comfy_launch(argv, env):
    from suite_transport import python_worker_environment

    clean = python_worker_environment(env)
    status: dict[str, object]
    if len(argv) < 2 or not str(argv[1]).lower().endswith(".py"):
        return argv, clean
    python, script = map(Path, argv[:2])
    from suite_v3 import companion

    companion(python, python=True)
    clean["PYTORCH_NVML_BASED_CUDA_CHECK"] = "1"
    clean["PYTHONNOUSERSITE"] = "1"
    try:
        reply = subprocess.run(
            [str(python), "-sP", "-B", "-c", _COMFY_PROBE],
            cwd=script.parent,
            env=clean,
            capture_output=True,
            text=True,
            timeout=35,
            check=True,
        )
        status = json.loads(reply.stdout.splitlines()[-1])
        if not isinstance(status, dict):
            raise ValueError("Invalid worker probe")
    except (OSError, ValueError, IndexError, subprocess.SubprocessError) as exc:
        status = {"probeError": type(exc).__name__}
    if status.get("script") is False:
        status["extensionWarning"] = (
            "torch.jit.script unavailable; check dependent nodes only"
        )
    if str(status.get("python", "")).startswith("3.14."):
        status["bridgeWarning"] = (
            "HECer declares Python <3.14; check selected bridge separately"
        )
    if status.get("gil") is False:
        raise RuntimeError("Select a GIL-enabled ComfyUI interpreter")
    bridge = clean.get("SUITE_HECER_PYTHON") or clean.get("DLSS5_PYTHON")
    if bridge:
        companion(bridge, python=True)
        if not Path(bridge).is_absolute() or not Path(bridge).is_file():
            raise ValueError("Invalid HECer Python override")
        clean["DLSS5_PYTHON"] = bridge
    elif status.get("vapoursynth"):
        clean["DLSS5_PYTHON"] = str(python)
    status["bridge"] = (
        "selected"
        if clean.get("DLSS5_PYTHON") == str(python)
        else "separate"
        if bridge
        else "plugin configuration"
    )
    flags = (
        []
        if "--disable-triton-backend" in argv or "--cpu" in argv
        else comfy_options(script, status, clean)
    )
    status["requested"] = flags
    if (
        clean.get("SUITE_RUNTIME_TRACE") == "1"
        or status.get("bridgeWarning")
        or status.get("extensionWarning")
    ):
        if sys.stderr:
            print(json.dumps(status), file=sys.stderr)
    return [*argv, *flags], clean


def require_nodes(workflow, available, script=None):
    required = {row["class_type"] for row in workflow.values()}
    missing = required - set(available)
    if missing:
        message = "Unavailable ComfyUI nodes: " + ", ".join(sorted(missing))
        if (
            any("sam3" in n.lower() or "rmbg" in n.lower() for n in missing)
            and script is not True
        ):
            message += (
                ". Check the affected extension for torch.jit.script compatibility"
            )
        raise RuntimeError(message)


def compute_profile(kind):
    """Read installed package metadata only, without loading GPU drivers."""
    import importlib.metadata as metadata

    if kind not in {"ai", "training"}:
        raise ValueError("Choose ai or training")
    packages = ["torch", "torchvision", "torchaudio"]
    packages.extend(["unsloth", "unsloth-zoo"])
    triton = "triton-windows" if os.name == "nt" else "triton"
    versions = {}
    for name in [*packages, triton]:
        try:
            versions[name] = metadata.version(name)
        except metadata.PackageNotFoundError:
            versions[name] = None
    torch = versions["torch"] or ""
    if kind == "training":
        ready = (
            torch == "2.14.1+cu132"
            and versions["unsloth"] == "2026.12.17"
            and versions["unsloth-zoo"] == "2026.12.14"
        )
    else:
        ready = (
            all(
                ".dev" in (versions[n] or "") and "+cu135" in versions[n]
                for n in packages[:3]
            )
            and torch == "2.17.0.dev20261228+cu135"
            and versions["unsloth"] == "2024.8"
            and versions["unsloth-zoo"] is None
        )
    from suite_v3 import report

    discovery = report()
    if (
        kind == "ai"
        and discovery["sharedSetupV3"]["verified"]
        and sys._suite_v3_verified[1] == "ai"
    ):
        ready = torch == "2.17.0.dev20261228+cu135"
    return {
        **discovery,
        "profile": kind,
        "packages": versions,
        "matches": ready,
        "deviceTested": False,
    }
