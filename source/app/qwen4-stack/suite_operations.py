"""Local action adapters. Only the operator supplies paths and enables control."""

import hashlib
import importlib.util
import json
import math
import os
import re
import runpy
import secrets
import subprocess
import sys
from pathlib import Path

import suite_apps as apps
import suite_training as training
from suite_transport import python_worker_environment
from suite_v3 import companion, private_environment, worker_command

HERE = Path(__file__).resolve().parent
RUNTIME = HERE.parents[1] / "AI-Suite-runtime"
PROGRAMS = {
    "omp-studio": "omp-studio",
    "locally-uncensored": "lu",
    "comfyui": "comfy",
    "unsloth-studio": "unsloth",
}
TOOLS = {
    "archive.search": "archive_search",
    "image.chain.run": "run_chain",
    "report.daily": "daily_report",
    "lora.classify": "classify_loras",
    "character.train": "train_character",
    "unsloth.api.verify": "verify_unsloth_api",
    "program.start": "program_start",
    "program.stop": "program_stop",
}
SCRIPTS = {
    "archive_search": "archive-search.py",
    "daily_report": "suite_daily_report.py",
    "classify_loras": "suite_lora_classifier.py",
}
PROTECTED = {
    "character.train",
    "program.start",
    "program.stop",
    "unsloth.api.verify",
    "image.chain.run",
}


REQUIREMENTS = {
    "chat.ask": ["local gateway on 8091"],
    "comfy.free": ["idle ComfyUI on 8188", "SUITE_LOCAL_CONTROL for HTTP"],
    "report.daily": ["optional local audit log"],
    "lora.classify": ["local LoRA directory"],
    "archive.search": ["indexed vault", "NumPy", "local gateway on 8091"],
    "unsloth.api.verify": ["Unsloth health endpoint on 8888"],
    "program.start": ["SUITE_LOCAL_CONTROL", "approved installed application"],
    "program.stop": ["SUITE_LOCAL_CONTROL", "live Suite ownership record"],
    "image.chain.run": [
        "SUITE_LOCAL_CONTROL",
        "ComfyUI on 8188",
        "approved preset and GPU budget for custom workflows",
    ],
    "character.train": [
        "SUITE_LOCAL_CONTROL",
        "local Unsloth SDXL or LU Z-Image trainer (or pinned adapter)",
        "dataset",
        "GPU budget",
    ],
}


def child_environment():
    return {
        k: v
        for k, v in private_environment(os.environ).items()
        if k.upper()
        not in {
            "SUITE_API_TOKEN",
            "SUITE_GATEWAY_TOKEN",
            "SUITE_UNSLOTH_TOKEN",
            "SUITE_OMP_KEY",
            "SUITE_LOCAL_CONTROL",
            "SUITE_MANAGED_ID",
        }
    }


def interpreter():
    override = os.environ.get("SUITE_ARCHIVE_PYTHON")
    dedicated = (
        HERE
        / ".venv-archive"
        / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    )
    if sys.platform == "win32":
        # Never probe an override on a network share or an unapproved venv.
        if override and Path(override) != Path(sys.executable):
            if Path(override).drive.startswith(chr(92) * 2):
                raise PermissionError("ROLE_DENIED")
            worker_command(HERE / "archive-search.py", override)
            return Path(override)
        if importlib.util.find_spec("numpy") is None:
            import runpy

            return runpy.run_path(str(HERE.parent / "scripts/role_guard.py"))[
                "authorize"
            ]("ai")[0]
        return Path(sys.executable)
    if override:
        return Path(override)
    if importlib.util.find_spec("numpy") is not None:
        return Path(sys.executable)
    return dedicated


def availability(tool, base=HERE):
    if tool in SCRIPTS:
        script = base / SCRIPTS[tool]
        if script.is_symlink() or not script.is_file():
            return "unsupported_missing_script"
    if tool == "archive_search":
        try:
            python = interpreter()
        except PermissionError:
            return "unavailable_runtime"
        if (
            not python.is_absolute()
            or not python.is_file()
            or not os.access(python, os.X_OK)
        ):
            return "unavailable_runtime"
    if (
        tool in {"program_start", "program_stop", "train_character", "run_chain"}
        and importlib.util.find_spec("psutil") is None
    ):
        return "unavailable_runtime"
    return "registered"


def identifier(value):
    if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,63}", value) or re.fullmatch(
        r"(?i:con|prn|aux|nul|com[0-9]|lpt[0-9])", value
    ):
        raise ValueError("Expected a short local identifier")
    return value


def directory(key):
    root = Path(os.environ.get(key, ""))
    if (
        not root.is_absolute()
        or root.is_symlink()
        or not root.is_dir()
        or root.resolve() != root
    ):
        raise PermissionError(f"Configure a local absolute {key} directory")
    return root


def regular(path):
    if path.is_symlink() or not path.is_file() or path.resolve() != path:
        raise PermissionError("Expected a local regular file")
    return path


def search(query):
    if (
        not isinstance(query, str)
        or not query.strip()
        or chr(0) in query
        or len(query) > 4096
    ):
        raise ValueError("Query too long")
    index = Path(
        os.environ.get(
            "SUITE_ARCHIVE_INDEX",
            str(Path(__file__).resolve().parents[1] / "archiv/index"),
        )
    )
    if (
        not index.is_absolute()
        or str(index).startswith(("//", chr(92) * 2))
        or ".." in index.parts
        or any(
            p.is_symlink() or getattr(p, "is_junction", lambda: False)()
            for p in (*reversed(index.parents), index)
        )
        or index.resolve() != index
    ):
        raise PermissionError("Local archive index required")
    if not all(
        regular(index / item).stat().st_nlink == 1
        for item in ("files.json", "vectors.npy", "chunks.jsonl")
    ):
        raise PermissionError(
            "Local archive index missing. Configure SUITE_ARCHIVE_INDEX."
        )
    script = regular(HERE / "archive-search.py")
    result = subprocess.run(
        [
            *worker_command(script, interpreter(), ("-sP", "-X", "utf8")),
            "--stdin",
        ],
        env=python_worker_environment(child_environment()),
        input=query,
        capture_output=True,
        encoding="utf8",
        timeout=650,
        check=False,
    )
    if result.returncode:
        raise RuntimeError(
            "Archive search failed. Check the index, NumPy and local gateway."
        )
    return result.stdout


def verify():
    data = apps.request("unsloth", "/api/health")
    if (
        not isinstance(data, dict)
        or data.get("status") != "healthy"
        or not str(data.get("service", "")).casefold().startswith("unsloth")
        or type(data.get("chat_only")) is not bool
    ):
        raise PermissionError("Unrecognized Unsloth health response")
    result = {
        "healthy": True,
        "chat_only": data["chat_only"],
        "training_verified": False,
        "detecting": bool(data.get("hardware_detecting")),
        "diffusion_api": False,
    }
    if (
        os.environ.get("SUITE_UNSLOTH_TOKEN")
        and not result["detecting"]
        and not result["chat_only"]
    ):
        info = training.studio("/info")
        result["diffusion_api"] = bool(info.get("outputs_root")) and isinstance(
            info.get("families"), list
        )
    return result


def chain(preset):
    identifier(preset)
    if preset == "color-check":
        workflow = {
            "1": {
                "class_type": "EmptyImage",
                "inputs": {
                    "width": 64,
                    "height": 64,
                    "batch_size": 1,
                    "color": 0x2468AC,
                },
            },
            "2": {"class_type": "PreviewImage", "inputs": {"images": ["1", 0]}},
        }
    else:
        path = regular(directory("SUITE_CHAIN_DIR") / (preset + ".json"))
        if path.stat().st_size > 1024 * 1024:
            raise ValueError("Workflow too large")
        workflow = json.loads(path.read_bytes())
        if (
            not isinstance(workflow, dict)
            or not workflow
            or not all(
                isinstance(node, dict)
                and isinstance(node.get("inputs"), dict)
                and isinstance(node.get("class_type"), str)
                for node in workflow.values()
            )
        ):
            raise ValueError("Expected a ComfyUI API workflow")
    if preset != "color-check":
        from urllib.parse import quote

        for node in sorted({row["class_type"] for row in workflow.values()}):
            if not isinstance(node, str) or not node or node in (".", ".."):
                raise ValueError("Invalid node")
            found = apps.request("comfy", "/object_info/" + quote(node, safe=""))
            apps.require_nodes({"node": {"class_type": node}}, found)
    response = apps.request("comfy", "/prompt", {"prompt": workflow})
    if (
        not isinstance(response, dict)
        or response.get("node_errors")
        or not isinstance(response.get("prompt_id"), str)
        or not response["prompt_id"]
    ):
        raise RuntimeError("Workflow was not accepted")
    return {"state": "queued", "job_id": response["prompt_id"]}


def train(args, check):
    backend = args.get("backend", "unsloth")
    if backend not in {"unsloth", "locally_uncensored"}:
        raise ValueError("Unsupported trainer")
    name = identifier(args["name"])
    files = args["images"]
    if not 10 <= len(files) <= 512 or len({s.casefold() for s in files}) != len(files):
        raise ValueError("Select 10 to 512 distinct images")
    root = directory("SUITE_TRAINING_DIR")
    folder = root / name
    if not folder.is_dir() or folder.resolve() != folder:
        raise PermissionError("Unknown training dataset")
    for image in files:
        stem, _, suffix = image.rpartition(".")
        identifier(stem)
        if (
            suffix.lower() not in {"png", "jpg", "jpeg", "webp", "bmp"}
            or not regular(folder / image).stat().st_size
        ):
            raise ValueError("Invalid training image")
    key = "SUITE_" + backend.upper() + "_TRAINER"
    target = folder / "adapter.safetensors"
    if target.exists() or target.is_symlink():
        raise PermissionError("Training output already exists")
    if not os.environ.get(key):
        inspect = runpy.run_path(str(HERE / "suite_lora_classifier.py"))["family"]
        training.native(
            backend, folder, files, target, child_environment(), verify, check, inspect
        )
        return {
            "state": "completed",
            "backend": backend,
            "family": inspect(regular(target)),
            "images": len(files),
        }

    companion(Path(os.environ[key]))
    executable = regular(Path(os.environ[key]))
    if (
        not executable.is_absolute()
        or not os.access(executable, os.X_OK)
        or (os.name == "nt" and executable.suffix.lower() != ".exe")
    ):
        raise PermissionError("Configure a trusted trainer executable")
    with executable.open("rb") as fp:
        if hashlib.file_digest(fp, "sha256").hexdigest() != os.environ.get(
            key + "_SHA256"
        ):
            raise PermissionError("Trainer checksum mismatch")
    if backend == "unsloth" and verify()["chat_only"]:
        raise PermissionError("Chat-only Unsloth cannot train")
    target = folder / "adapter.safetensors"
    if target.exists() or target.is_symlink():
        raise PermissionError("Training output already exists")
    job = dict(backend=backend, name=name, images=files, output=target.name)
    result = subprocess.run(
        [str(executable)],
        cwd=folder,
        env=child_environment(),
        input=json.dumps(job),
        encoding="utf8",
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        check=False,
    )
    if result.returncode or not target.exists():
        raise RuntimeError("Trainer did not produce an adapter")
    family = runpy.run_path(str(HERE / "suite_lora_classifier.py"))["family"](
        regular(target)
    )
    if family == "not_lora":
        raise RuntimeError("Trainer output lacks LoRA tensors")
    return {
        "state": "completed",
        "backend": backend,
        "family": family,
        "images": len(files),
    }


def command(program):
    base = RUNTIME / "apps"
    name = PROGRAMS[program]
    binary = Path(
        os.environ.get("SUITE_PROGRAM_" + name.upper().replace("-", "_"))
        or apps.paths(base, os.name == "nt")[name]
    )
    companion(binary, python=name == "comfy")
    if (
        not binary.is_absolute()
        or not binary.is_file()
        or not os.access(binary, os.X_OK)
        or (os.name == "nt" and binary.suffix.lower() != ".exe")
    ):
        raise PermissionError("Program not installed at the approved location")
    if name == "unsloth":
        return [str(binary), "studio", "-H", "127.0.0.1", "-p", "8888"]
    if name == "comfy":
        script = Path(os.environ.get("SUITE_COMFY_MAIN") or base / "ComfyUI/main.py")
        if not script.is_absolute() or str(script).startswith(("//", chr(92) * 2)):
            raise PermissionError("Invalid local script")
        return [
            str(binary),
            str(regular(script)),
            "--listen",
            "127.0.0.1",
            "--port",
            "8188",
        ]
    return [str(binary)]


def request_close(child, program):
    if os.name != "nt":
        child.terminate()
        return
    if program in {"comfyui", "unsloth-studio"}:
        import signal

        child.send_signal(signal.CTRL_BREAK_EVENT)
        return
    import ctypes
    from ctypes import wintypes

    user = ctypes.windll.user32
    windows = []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def collect(hwnd, unused):
        pid = wintypes.DWORD()
        user.GetWindowThreadProcessId(wintypes.HWND(hwnd), ctypes.byref(pid))
        if pid.value == child.pid and user.IsWindowVisible(wintypes.HWND(hwnd)):
            windows.append(hwnd)
        return True

    user.EnumWindows(collect, 0)
    if not windows or not child.is_running():
        raise PermissionError(
            "No owned desktop window. Close the application manually."
        )
    for hwnd in windows:
        pid = wintypes.DWORD()
        user.GetWindowThreadProcessId(wintypes.HWND(hwnd), ctypes.byref(pid))
        if pid.value == child.pid and child.is_running():
            user.PostMessageW(wintypes.HWND(hwnd), 0x0010, 0, 0)


def program_action(program, start):
    import psutil

    if program not in PROGRAMS:
        raise PermissionError("Unsupported program ID")
    state = RUNTIME / "managed"
    state.mkdir(parents=True, mode=0o700, exist_ok=True)
    if (
        state.is_symlink()
        or state.resolve() != state
        or (
            os.name != "nt"
            and (state.stat().st_uid != os.getuid() or state.stat().st_mode & 0o077)
        )
    ):
        raise PermissionError("Unsafe process state directory")
    record = state / (program + ".json")
    if record.is_symlink():
        raise PermissionError("Unsafe ownership record")
    if record.exists():
        info = json.loads(record.read_bytes())
        try:
            child = psutil.Process(info["pid"])
        except psutil.NoSuchProcess:
            record.unlink()
        else:
            if start:
                raise PermissionError("Already managed or stale PID. No second start.")
            if (
                not info.get("marker")
                or child.create_time() != info["born"]
                or child.exe() != info["exe"]
                or child.cmdline() != info["argv"]
                or child.environ().get("SUITE_MANAGED_ID") != info["marker"]
                or not child.is_running()
            ):
                raise PermissionError("Process ownership changed")
            request_close(child, program)
            try:
                child.wait(timeout=10)
            except psutil.TimeoutExpired as exc:
                raise PermissionError(
                    "Still running. Check the application for unsaved work."
                ) from exc
            record.unlink()
            return {"state": "stopped", "program_id": program}
    if not start:
        raise PermissionError("No owned process to stop")
    argv = command(program)
    launch_env = child_environment()
    if program == "comfyui":
        argv, launch_env = apps.comfy_launch(argv, launch_env)
    elif program == "unsloth-studio":
        launch_env = python_worker_environment(launch_env)
    marker = secrets.token_hex(24)
    with record.open("x", encoding="utf8") as output:
        try:
            proc = psutil.Popen(
                argv,
                cwd=str(Path(argv[0]).parent),
                env=dict(launch_env, SUITE_MANAGED_ID=marker),
                creationflags=subprocess.CREATE_NEW_PROCESS_GROUP
                if os.name == "nt"
                else 0,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=os.name != "nt",
            )
            info = dict(
                pid=proc.pid,
                born=proc.create_time(),
                exe=proc.exe(),
                argv=proc.cmdline(),
                marker=marker,
            )
            if proc.poll() is not None:
                raise RuntimeError("Program exited during startup")
            json.dump(info, output)
            output.flush()
        except Exception:
            output.close()
            record.unlink(missing_ok=True)
            raise
    return {"state": "started", "program_id": program, "pid": proc.pid}


def run(core, key, args, interface):
    from suite_commands import validate

    if interface not in {"api", "mcp", "cli", "ui"}:
        raise PermissionError("Unsupported control interface")
    validate(core.describe_action(key), args)
    core.require_gpu_unlocked(key)
    status = availability(TOOLS[key])
    if status != "registered":
        raise PermissionError(status)
    if key == "report.daily":
        return runpy.run_path(str(HERE / "suite_daily_report.py"))["report"](
            core.AUDIT_PATH
        )
    if key == "lora.classify":
        return runpy.run_path(str(HERE / "suite_lora_classifier.py"))["classify"]()
    if key == "archive.search":
        return search(args["query"])
    if args.get("confirm") is not True:
        raise PermissionError("Confirmation required")
    if key == "unsloth.api.verify":
        return verify()
    if os.environ.get("SUITE_LOCAL_CONTROL") != "1":
        raise PermissionError("Local operator must enable SUITE_LOCAL_CONTROL")
    import suite_modes as modes

    try:
        with modes.serial(timeout=0):
            core.require_gpu_unlocked(key)
            modes.guard()
            if key.startswith("program."):
                program = args["program_id"]
                if not core._find_program(
                    core.load_registry().get("tree", {}), program
                ):
                    raise PermissionError("Program missing from local registry")
                return program_action(program, key == "program.start")

            def check():
                core.require_gpu_unlocked(key)
                modes.guard()

            cpu = key == "character.train" and training.direct_cpu(args)
            if not cpu and (
                key == "character.train" or args["preset"] != "color-check"
            ):
                option = (
                    "SUITE_TRAINING_GIB"
                    if key == "character.train"
                    else "SUITE_CHAIN_GIB"
                )
                try:
                    minimum = float(os.environ[option])
                    free = modes.free_cuda()
                except (
                    KeyError,
                    ValueError,
                    OSError,
                    subprocess.SubprocessError,
                ) as exc:
                    raise PermissionError(
                        f"Cannot confirm GPU budget for {option}"
                    ) from exc
                if (
                    not math.isfinite(minimum)
                    or minimum <= 0
                    or not math.isfinite(free)
                    or free < minimum
                ):
                    raise PermissionError(
                        f"Missing or insufficient GPU budget for {option}"
                    )
            return (
                train(args, check)
                if key == "character.train"
                else chain(args["preset"])
            )
    except modes.Busy as exc:
        raise PermissionError(
            "A competing job or GPU lock prevents this action"
        ) from exc


def ui_call(key, program, query, preset, backend, name, files, confirmed, host):
    if host not in {"127.0.0.1", "::1"} or key not in TOOLS:
        raise PermissionError("Local action required")
    from suite import Commands, service

    args = {}
    if key.startswith("program."):
        args["program_id"] = program
    elif key == "archive.search":
        args["query"] = query
    elif key == "image.chain.run":
        args["preset"] = preset
    elif key == "character.train":
        args.update(
            backend=backend,
            name=name,
            images=[s.strip() for s in files.splitlines() if s.strip()],
        )
    if key in PROTECTED:
        args["confirm"] = confirmed is True
    return Commands(service()).execute(key, args, "ui")


def panel():
    import gradio as gr

    with gr.Accordion("Local actions", open=False):
        action = gr.Dropdown(list(TOOLS), value="report.daily", label="Action ID")
        program = gr.Dropdown(
            list(PROGRAMS), value="omp-studio", label="Program ID", visible=False
        )
        query = gr.Textbox(label="Archive query", visible=False)
        preset = gr.Textbox(label="Workflow ID", value="color-check", visible=False)
        backend = gr.Dropdown(
            ["unsloth", "locally_uncensored"],
            value="unsloth",
            label="Training backend",
            visible=False,
        )
        name = gr.Textbox(label="Dataset ID", visible=False)
        files = gr.Textbox(label="Image names, one per line", lines=5, visible=False)
        confirm = gr.Checkbox(label="Confirm this action", visible=False)
        execute = gr.Button("Run local action")
        output = gr.JSON(label="Action result")

        def select(key):
            training = key == "character.train"
            return [
                *[
                    gr.update(visible=show)
                    for show in (
                        key.startswith("program."),
                        key == "archive.search",
                        key == "image.chain.run",
                        training,
                        training,
                        training,
                    )
                ],
                gr.update(visible=key in PROTECTED, value=False),
                None,
            ]

        fields = [program, query, preset, backend, name, files]
        action.change(
            select, action, [*fields, confirm, output], api_visibility="private"
        )
        for field in fields:
            field.input(lambda: False, None, confirm, api_visibility="private")

        def submit(key, p, q, w, b, n, f, c, request: gr.Request):
            try:
                return ui_call(key, p, q, w, b, n, f, c, request.client.host), False
            except (PermissionError, AttributeError):
                return {"status": "blocked"}, False

        execute.click(
            submit,
            [action, *fields, confirm],
            [output, confirm],
            api_visibility="private",
            concurrency_limit=1,
        )
