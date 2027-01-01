"""Jarvis popup and automation worker binding for the AI Suite.

English is the source language for code, identifiers, UI source strings, AI
instructions, MCP, CLI and API. Translations live in suite-i18n.json.

What this module adds on top of suite-core.py
---------------------------------------------
suite-core.py already registers the 12 manual automation categories, their
bots, queue, ETA, console, changelog and notification badge, but it never
executes work itself ("the actual worker picks the bot up from the
registry"). This module is that missing binding, plus the Jarvis popup:

* Worker registry: every automation category is bound to a concrete worker
  spec (allowlisted script candidates under the stack folder, device,
  inputs, outputs, timeout). Categories without a real worker script yet
  are explicitly marked ``planned`` instead of pretending to run.
* Worker protocol: claim -> heartbeat/progress -> complete/fail, reported
  through suite-core console/changelog/bot state when suite-core is
  importable, otherwise through local JSONL mirrors under the stack folder.
* Jarvis popup: a status snapshot (active jobs, queue, ETA, GPU lock,
  badge), a small German/English intent parser (status, ETA, start, stop,
  tool recommendation) and a dark card-style HTML fragment for the popup.
  Jarvis runs on iGPU/CPU (BotPsy router + Qwen3.5-2B-Vision-Heretic) and
  escalates to Qwen4 through the orchestrator only when needed.

Hard rules, enforced in code
----------------------------
* Manual-only: starting, dispatching and stopping always need an explicit
  confirmation. Jarvis never cancels or starts a job by itself; a cancel
  or start sentence only becomes an action with ``confirm=True``.
* Dry-run by default: ``run_worker`` only plans unless ``dry_run=False``
  is passed explicitly together with ``confirm=True``.
* GPU lock: while gpu-lock.json is active, NVIDIA workers are blocked and
  stay queued; CPU/iGPU workers are unaffected. Nothing here loads a
  model, calls a GPU endpoint or restarts a program on import or on read.
* Allowlist only: a worker may only run a Python script that exists under
  the stack folder and is listed in its spec. No shell, no downloads, no
  deletions, no paid content.
* Obsidian QwenArchiv is mandatory for the Suite; worker results name the
  Obsidian note they belong in, they never write outside the stack folder
  from this module.
"""

import argparse
import html
import importlib.util
import json
import os
import re
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

from suite_guard import read_gpu_lock

STACK = Path(os.environ.get("SUITE_STACK_DIR") or Path(__file__).resolve().parent)
GPU_LOCK_PATH = STACK / "gpu-lock.json"
WORKER_STATE_PATH = STACK / "automation-workers.json"
WORKER_CONSOLE_PATH = STACK / "automation-worker-console.jsonl"

JARVIS = {
    "id": "jarvis",
    "name": "Jarvis",
    "role": "Always-on popup assistant in the AI Suite main hub",
    "device": "igpu/cpu",
    "models": ["botpsy-0.8b", "qwen35-2b-vision-heretic"],
    "escalation": "orchestrator auto on http://127.0.0.1:8091/v1 -> Qwen4-35B-A3B IQ2_S",
    "llama_router": "http://127.0.0.1:8080/v1",
    "auto_cancel": False,
    "auto_start": False,
    "confirm_required_for": ["start_category", "stop_category", "queue_dispatch"],
    "obsidian_mandatory": True,
    "obsidian_note": r"Knowledge\Apps\Jarvis-System-2026-12-22.md",
}

# One worker spec per suite-core automation category. ``scripts`` are
# allowlisted candidates relative to the stack folder; the first existing
# one wins. ``status`` is "bound" when a real script is expected to exist
# on user's PC and "planned" when the worker still has to be written.
WORKER_SPECS = [
    {
        "category": "feedback",
        "device": "nvidia",
        "status": "planned",
        "scripts": ["feedback-learning.py", "unified-image-pipeline.py"],
        "args": ["--feedback-learning", "--seed", "42"],
        "inputs": ["image-feedback.jsonl", "final and stage images"],
        "outputs": ["prompt-strategy notes", "chain rule updates"],
        "timeout_minutes": 90,
        "obsidian_note": r"Knowledge\Apps\AI-Suite-Integrations-2026-12-22.md",
    },
    {
        "category": "experiments",
        "device": "nvidia",
        "status": "bound",
        "scripts": ["lora-bench.py", "unified-image-pipeline.py"],
        "args": ["--seed", "42"],
        "inputs": ["image presets", "tag packages", "seed 42"],
        "outputs": ["example images", "preset scores"],
        "timeout_minutes": 240,
        "obsidian_note": r"Knowledge\Apps\Preset-System-2026-12-22.md",
    },
    {
        "category": "examples",
        "device": "nvidia",
        "status": "planned",
        "scripts": ["preset-examples.py", "unified-image-pipeline.py"],
        "args": ["--preset-examples", "--seed", "42"],
        "inputs": ["idle_example_queue", "seed 42"],
        "outputs": ["preset example images", "gallery updates"],
        "timeout_minutes": 120,
        "obsidian_note": r"Knowledge\Apps\AI-Suite-Integrations-2026-12-22.md",
    },
    {
        "category": "lora",
        "device": "nvidia",
        "status": "bound",
        "scripts": ["lora-bench.py"],
        "args": ["--seed", "42"],
        "inputs": ["tag catalog", "module catalog", "Obsidian publisher notes"],
        "outputs": ["interaction graph", "promoted chain presets"],
        "timeout_minutes": 360,
        "obsidian_note": r"Knowledge\Models\Interactions",
    },
    {
        "category": "bench",
        "device": "nvidia",
        "status": "bound",
        "scripts": ["lora-bench.py", "image-bench-v3.py"],
        "args": ["--seed", "42"],
        "inputs": ["core image models", "manufacturer dials", "seed 42"],
        "outputs": ["bench table", "comparison images"],
        "timeout_minutes": 240,
        "obsidian_note": r"Knowledge\Apps\Preset-System-2026-12-22.md",
    },
    {
        "category": "video",
        "device": "nvidia",
        "status": "planned",
        "scripts": ["video-bench.py"],
        "args": ["--seed", "42"],
        "inputs": ["video models", "start images", "seed 42"],
        "outputs": ["example clips", "video chain notes"],
        "timeout_minutes": 240,
        "obsidian_note": r"Knowledge\Apps\AI-Suite-Integrations-2026-12-22.md",
    },
    {
        "category": "vault",
        "device": "cpu",
        "status": "bound",
        "scripts": ["model-knowledge.py"],
        "args": [],
        "inputs": [r"C:\AI\models", "ComfyUI model folders"],
        "outputs": [r"QwenArchiv\Knowledge\Models", "OK/PENDING inventory"],
        "timeout_minutes": 90,
        "obsidian_note": r"Knowledge\Models",
    },
    {
        "category": "archive",
        "device": "cpu",
        "status": "bound",
        "scripts": ["import-documents.py", "archive-search.py"],
        "args": ["--incremental"],
        "inputs": [r"C:\AI\archiv", "new source files"],
        "outputs": ["updated hybrid index", "import changelog"],
        "timeout_minutes": 90,
        "obsidian_note": r"Knowledge\Apps\AI-Suite-Self-Maintenance-2026-12-22.md",
    },
    {
        "category": "downloads",
        "device": "cpu",
        "status": "bound",
        "scripts": ["model-maintenance.py", "verify-installed.py"],
        "args": [],
        "inputs": ["download queue", "manufacturer pages"],
        "outputs": ["installed model files", "inventory with GB"],
        "timeout_minutes": 180,
        "obsidian_note": r"Knowledge\Apps\AI-Suite-Portable-Installer-2026-12-22.md",
    },
    {
        "category": "selfconfig",
        "device": "cpu",
        "status": "planned",
        "scripts": ["suite-self-maintenance-2026-12-22.py"],
        "args": ["--self-config"],
        "inputs": ["Civitai/HF/GitHub URL"],
        "outputs": ["Obsidian note", "Suite registration", "bench queue entry"],
        "timeout_minutes": 60,
        "obsidian_note": r"Knowledge\Apps\AI-Suite-Self-Maintenance-2026-12-22.md",
    },
    {
        "category": "maintenance",
        "device": "cpu",
        "status": "bound",
        "scripts": ["health.py"],
        "args": [],
        "inputs": ["program-registry.json", "suite-actions.json"],
        "outputs": ["diagnostics report", "parity results"],
        "timeout_minutes": 45,
        "obsidian_note": r"Knowledge\Apps\AI-Suite-Manager-2026-12-22.md",
    },
    {
        "category": "report",
        "device": "cpu",
        "status": "bound",
        "scripts": ["suite_daily_report.py"],
        "args": [],
        "inputs": ["health.py report", "automation changelogs"],
        "outputs": ["daily report text", "notification badge"],
        "timeout_minutes": 30,
        "obsidian_note": r"Knowledge\Apps\Jarvis-System-2026-12-22.md",
    },
]
WORKER_BY_CATEGORY = {spec["category"]: spec for spec in WORKER_SPECS}

TOOL_RECOMMENDATIONS = [
    (
        r"\b(code|coding|coden|programmieren|workspace|debug|refactor)\b",
        "OMP Studio",
        "Coding and workspaces open in OMP Studio, a part of the AI Suite.",
    ),
    (
        r"\b(bild|image|foto|character|tag|comfy)\b",
        "AI Suite Medien Studio / ComfyUI",
        "Image generation stays in the Suite media studio with ComfyUI, MOSS B2 and Krea2.",
    ),
    (
        r"\b(video|animation|film)\b",
        "AI Suite Medien Studio / Video",
        "Video and animation use Wan, FramePack, Yue2 and ArtCraft FilmCraft/AniCraft.",
    ),
    (
        r"\b(3d|blender|textur|texture|material|modell)\b",
        "AI Suite Medien Studio / 3D",
        "3D models and textures use Blender 5.3 with MPFB plus ArtCraft TextureCraft/MaterialCraft/SolidCraft.",
    ),
    (
        r"\b(audio|stimme|voice|musik|hörbuch)\b",
        "AI Suite Medien Studio / Audio",
        "Audio and voice cloning use ArtCraft SoundCraft and the TTS stack.",
    ),
    (
        r"\b(dokument|pdf|buch|word|tabelle|slides|mail|notiz)\b",
        "AI Suite media studio / documents",
        "Documents use ArtCraft WordCraft, DeckCraft, GridCraft, NoteCraft, MailCraft and PdfCraft.",
    ),
    (
        r"\b(train|training|lora trainieren|character trainieren)\b",
        "Unsloth Studio",
        "LoRA and character training run in Unsloth Studio, manual start, GPU lock respected.",
    ),
    (
        r"\b(update|wartung|konfigurieren|installieren|migration)\b",
        "System Assistent",
        "Tool configuration, updates, maintenance and migration belong to the System Assistant.",
    ),
]


def _now():
    return datetime.now(UTC).isoformat()


def gpu_lock():
    return read_gpu_lock(GPU_LOCK_PATH)


def load_suite_core():
    """Import suite-core.py if present; return None instead of failing.

    Search order: next to this file, program-tree/ below it, then the
    stack folder. Importing suite-core only defines data and functions;
    it starts no program and calls no GPU endpoint.
    """
    here = Path(__file__).resolve().parent
    for candidate in (
        here / "suite-core.py",
        here / "program-tree" / "suite-core.py",
        STACK / "suite-core.py",
    ):
        if candidate.is_file():
            spec = importlib.util.spec_from_file_location("suite_core", candidate)
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            return module
    return None


def _append_jsonl(path, row):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(row, ensure_ascii=False) + "\n")


def _report(core, category, kind, text, data=None):
    """Report a worker event via suite-core, else to the local mirror."""
    if core is not None:
        try:
            core.automation_console_log(
                kind, text, category=category, interface="system", data=data or {}
            )
            return "suite-core"
        except Exception:
            pass
    _append_jsonl(
        WORKER_CONSOLE_PATH,
        {
            "timestamp": _now(),
            "category": category,
            "kind": kind,
            "text": text,
            "data": data or {},
        },
    )
    return "local-mirror"


def worker_registry(stack=None):
    """All worker specs with resolved script path and readiness."""
    root = Path(stack) if stack else STACK
    lock_active = bool(gpu_lock().get("active"))
    rows = []
    for spec in WORKER_SPECS:
        resolved = next(
            (root / name for name in spec["scripts"] if (root / name).is_file()), None
        )
        blocked = lock_active and spec["device"] == "nvidia"
        rows.append(
            {
                **spec,
                "script": str(resolved) if resolved else None,
                "script_found": resolved is not None,
                "ready": resolved is not None and not blocked,
                "blocked_reason": "GPU lock active; NVIDIA worker stays queued."
                if blocked
                else "",
                "manual_start_only": True,
                "dry_run_default": True,
            }
        )
    return {
        "stack": str(root),
        "gpu_lock_active": lock_active,
        "workers": rows,
        "count": len(rows),
        "bound": sum(1 for r in rows if r["status"] == "bound"),
        "planned": sum(1 for r in rows if r["status"] == "planned"),
    }


def _spec_or_raise(category):
    key = str(category or "").strip().lower()
    if key not in WORKER_BY_CATEGORY:
        raise ValueError(
            f"Unknown automation category: {category!r}. Known: "
            + ", ".join(sorted(WORKER_BY_CATEGORY))
        )
    return WORKER_BY_CATEGORY[key]


def plan_worker(category, stack=None):
    """Dry-run plan for one category; executes and writes nothing."""
    spec = _spec_or_raise(category)
    row = next(
        r
        for r in worker_registry(stack)["workers"]
        if r["category"] == spec["category"]
    )
    command = ([sys.executable, row["script"]] + spec["args"]) if row["script"] else []
    return {
        "category": spec["category"],
        "device": spec["device"],
        "status": spec["status"],
        "script": row["script"],
        "command": command,
        "ready": row["ready"],
        "blocked_reason": row["blocked_reason"],
        "timeout_minutes": spec["timeout_minutes"],
        "inputs": spec["inputs"],
        "outputs": spec["outputs"],
        "obsidian_note": spec["obsidian_note"],
        "next_step": (
            "Manual start with confirm=true, then run_worker(dry_run=False)."
            if row["ready"]
            else "Worker script missing or GPU lock active; stays queued, nothing starts."
        ),
    }


def run_worker(category, confirm=False, dry_run=True, stack=None, core=None):
    """Run one bound worker, manual and dry-run by default.

    Without ``confirm=True`` and ``dry_run=False`` this only returns the
    plan. A real run executes the allowlisted script without a shell,
    respects the GPU lock for NVIDIA workers, captures a short output
    tail and reports start/done/failed to console and changelog.
    """
    plan = plan_worker(category, stack)
    if dry_run is not False or confirm is not True:
        return {
            "executed": False,
            "reason": "dry-run or missing confirmation",
            "plan": plan,
        }
    if not plan["ready"]:
        return {
            "executed": False,
            "reason": plan["blocked_reason"] or "worker script not found",
            "plan": plan,
        }
    from suite_transport import python_worker_environment
    from suite_v3 import private_environment, worker_command

    script = Path(plan["script"])
    if (
        script.parent != Path(__file__).resolve().parent
        or script.resolve() != script
        or script.is_symlink()
    ):
        raise PermissionError("Unexpected worker origin")
    command = [*worker_command(script), *plan["command"][2:]]
    core = core if core is not None else load_suite_core()
    _report(core, category, "start", f"Worker started manually: {script.name}")
    try:
        proc = subprocess.run(
            command,
            env=python_worker_environment(private_environment(os.environ)),
            cwd=str(STACK),
            shell=False,
            capture_output=True,
            text=True,
            timeout=plan["timeout_minutes"] * 60,
        )
        tail = (proc.stdout or "")[-2000:]
        ok = proc.returncode == 0
        _report(
            core,
            category,
            "done" if ok else "error",
            f"Worker finished with exit code {proc.returncode}.",
            {"exit_code": proc.returncode},
        )
        if core is not None:
            try:
                core.automation_changelog_log(
                    category,
                    "Worker run finished" if ok else "Worker run failed",
                    f"Exit code {proc.returncode}; Obsidian: {plan['obsidian_note']}",
                    kind="update",
                    interface="system",
                )
                core.automation_bot_update(
                    category,
                    status="done" if ok else "failed",
                    progress_percent=100 if ok else None,
                )
            except Exception:
                pass
        return {
            "executed": True,
            "ok": ok,
            "exit_code": proc.returncode,
            "stdout_tail": tail,
            "plan": plan,
        }
    except subprocess.TimeoutExpired:
        _report(
            core,
            category,
            "error",
            f"Worker timed out after {plan['timeout_minutes']} minutes.",
        )
        return {"executed": True, "ok": False, "error": "timeout", "plan": plan}


def worker_heartbeat(
    category, progress_percent=None, eta_remaining_minutes=None, text="", core=None
):
    """Heartbeat/progress from a running worker into console and bot state."""
    _spec_or_raise(category)
    core = core if core is not None else load_suite_core()
    data = {
        "progress_percent": progress_percent,
        "eta_remaining_minutes": eta_remaining_minutes,
    }
    via = _report(
        core, category, "progress", text or f"Worker heartbeat for {category}.", data
    )
    if core is not None:
        try:
            core.automation_bot_update(
                category,
                status="running",
                progress_percent=progress_percent,
                eta_remaining_minutes=eta_remaining_minutes,
            )
        except Exception:
            pass
    return {"category": category, "reported_via": via, **data}


def jarvis_snapshot(core=None):
    """Status snapshot for the Jarvis popup; reads only, starts nothing."""
    core = core if core is not None else load_suite_core()
    snapshot = {
        "jarvis": JARVIS,
        "timestamp": _now(),
        "gpu_lock": gpu_lock(),
        "workers": worker_registry(),
        "bots": [],
        "queue": [],
        "badge": None,
        "eta": None,
    }
    if core is not None:
        for key, func in (
            ("bots", "automation_bots_read"),
            ("queue", "automation_queue_read"),
            ("badge", "automation_notification_badge"),
            ("eta", "automation_eta"),
        ):
            try:
                snapshot[key] = getattr(core, func)()
            except Exception as exc:  # snapshot stays useful without core state
                snapshot[key] = {"error": str(exc)}
    running = (
        [
            b
            for b in snapshot["bots"]
            if isinstance(b, dict) and b.get("status") == "running"
        ]
        if isinstance(snapshot["bots"], list)
        else []
    )
    snapshot["running_jobs"] = running
    snapshot["summary"] = (
        f"{len(running)} job(s) running, GPU lock "
        f"{'active' if snapshot['gpu_lock'].get('active') else 'inactive'}, "
        f"{snapshot['workers']['bound']} bound / {snapshot['workers']['planned']} planned workers."
    )
    return snapshot


def recommend_tool(text):
    lowered = str(text or "").lower()
    for pattern, tool, reason in TOOL_RECOMMENDATIONS:
        if re.search(pattern, lowered):
            return {"tool": tool, "reason": reason}
    return {
        "tool": "AI Suite Manager",
        "reason": "No specific tool matched; Jarvis routes through BotPsy and the small chat first.",
    }


def jarvis_intent(text, confirm=False, core=None):
    """Parse one Jarvis sentence into a safe, explicit action proposal.

    Status and ETA questions are answered from the snapshot. Start and
    stop sentences are only proposals unless ``confirm=True``; Jarvis
    never starts or cancels anything by itself.
    """
    lowered = str(text or "").lower()
    category = next((name for name in WORKER_BY_CATEGORY if name in lowered), None)
    if re.search(
        r"\b(status|läuft|laeuft|running|fertig|eta|wie lange|dauert)\b", lowered
    ):
        snap = jarvis_snapshot(core)
        return {
            "intent": "status",
            "answer": snap["summary"],
            "running_jobs": snap["running_jobs"],
            "eta": snap["eta"],
            "gpu_lock_active": bool(snap["gpu_lock"].get("active")),
        }
    if re.search(
        r"\b(abbruch|abbrechen|abbrech\w*|brich\b.*\bab\b|stopp|stop|cancel|beenden)\b",
        lowered,
    ):
        if not category:
            return {
                "intent": "stop",
                "executed": False,
                "answer": "Which category should stop? Jarvis cancels nothing without a named job and confirmation.",
            }
        if not confirm:
            return {
                "intent": "stop",
                "category": category,
                "executed": False,
                "answer": f"Stop of '{category}' prepared; confirm to execute. Nothing was cancelled.",
            }
        core = core if core is not None else load_suite_core()
        if core is None:
            return {
                "intent": "stop",
                "category": category,
                "executed": False,
                "answer": "suite-core.py not found; stop not executed.",
            }
        result = core.automation_stop_category(category, confirm=True, interface="ui")
        return {
            "intent": "stop",
            "category": category,
            "executed": True,
            "result": result,
        }
    if re.search(r"\b(start|starte|starten|los|run)\b", lowered):
        if not category:
            return {
                "intent": "start",
                "executed": False,
                "answer": "Which category should start? Known: "
                + ", ".join(sorted(WORKER_BY_CATEGORY)),
            }
        plan = plan_worker(category)
        if not confirm:
            return {
                "intent": "start",
                "category": category,
                "executed": False,
                "answer": f"Start of '{category}' prepared; confirm to execute. Nothing was started.",
                "plan": plan,
            }
        return {
            "intent": "start",
            "category": category,
            **run_worker(category, confirm=True, dry_run=False, core=core),
        }
    return {
        "intent": "chat",
        "recommendation": recommend_tool(text),
        "routing": "BotPsy router + Qwen3.5-2B-Vision-Heretic on iGPU; "
        "escalate to Qwen4 via orchestrator auto only when needed.",
    }


def jarvis_popup_html(snapshot=None):
    """Dark card-style HTML fragment for the always-on Jarvis popup."""
    snap = snapshot or jarvis_snapshot()
    esc = html.escape
    cards = [
        (
            "Jarvis",
            "BotPsy and Qwen3.5 Vision on iGPU/CPU for status, ETA and cancellation",
            "cyan",
        ),
        (
            "Status",
            snap["summary"],
            "green" if not snap["gpu_lock"].get("active") else "orange",
        ),
        (
            "Worker",
            f"{snap['workers']['bound']} bound, {snap['workers']['planned']} planned, "
            "Manual start, dry run by default",
            "purple",
        ),
        ("Obsidian", "QwenArchiv for long-term memory and archiving", "purple"),
    ]
    for job in snap["running_jobs"][:4]:
        cards.append(
            (
                str(job.get("category", "Job")),
                f"running, ETA {job.get('eta_remaining_minutes', '?')} minutes",
                "pink",
            )
        )
    body = "".join(
        f'<div class="c {cls}"><b>{esc(title)}</b><span>{esc(text)}</span></div>'
        for title, text, cls in cards
    )
    return (
        "<style>*{box-sizing:border-box}.jarvis{font-family:system-ui;background:#171717;"
        "color:#fff;padding:14px;border-radius:16px;text-align:center}"
        ".jarvis .r{display:flex;flex-wrap:wrap;gap:8px;justify-content:center}"
        ".jarvis .c{background:#26313d;border:1px solid #3a4655;border-radius:12px;"
        "padding:10px;min-width:150px;flex:1 1 150px;max-width:250px}"
        ".jarvis .c b{display:block}.jarvis .c span{color:#9aa7b4;font-size:12px}"
        ".jarvis .cyan{border-color:#00b7eb}.jarvis .orange{border-color:#ff9500}"
        ".jarvis .green{border-color:#7ed321}.jarvis .purple{border-color:#bf5af2}"
        ".jarvis .pink{border-color:#ff375f}</style>"
        f'<div class="jarvis"><h3>Jarvis</h3><div class="r">{body}</div></div>'
    )


def self_test():
    """Static checks; no GPU, no subprocess worker, no file writes."""
    checks = []
    assert len(WORKER_SPECS) == 12, "12 automation categories expected"
    checks.append("12 worker specs")
    assert {s["device"] for s in WORKER_SPECS} <= {"cpu", "igpu", "nvidia"}
    checks.append("devices valid")
    plan = plan_worker("bench", stack="/nonexistent-stack")
    assert plan["ready"] is False and plan["command"] == []
    checks.append("missing script stays queued")
    result = run_worker(
        "bench", confirm=False, dry_run=True, stack="/nonexistent-stack"
    )
    assert result["executed"] is False
    checks.append("dry-run executes nothing")
    stop = jarvis_intent("brich bench ab", confirm=False)
    assert stop["intent"] == "stop" and stop["executed"] is False
    checks.append("Jarvis never cancels without confirmation")
    start = jarvis_intent("starte bench", confirm=False)
    assert start["intent"] == "start" and start["executed"] is False
    checks.append("Jarvis never starts without confirmation")
    assert recommend_tool("ich will coden")["tool"] == "OMP Studio"
    assert "Blender 5.3" in recommend_tool("3d modell textur")["reason"]
    checks.append("tool recommendations")
    fragment = jarvis_popup_html(
        {
            "summary": "<script>x</script>",
            "gpu_lock": {"active": False},
            "workers": {"bound": 8, "planned": 4},
            "running_jobs": [],
        }
    )
    assert "<script>" not in fragment and "&lt;script&gt;" in fragment
    checks.append("popup HTML escapes text")
    return {"ok": True, "checks": checks, "count": len(checks)}


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Jarvis popup and automation worker binding"
    )
    parser.add_argument(
        "command",
        choices=[
            "status",
            "workers",
            "plan",
            "popup-html",
            "jarvis",
            "run",
            "self-test",
        ],
    )
    parser.add_argument("text", nargs="?", default="")
    parser.add_argument(
        "--confirm",
        action="store_true",
        help="explicit confirmation for start/stop/run",
    )
    parser.add_argument(
        "--execute",
        action="store_true",
        help="actually run the worker instead of the dry-run plan",
    )
    args = parser.parse_args(argv)
    if args.command == "status":
        print(json.dumps(jarvis_snapshot(), ensure_ascii=False, indent=2, default=str))
    elif args.command == "workers":
        print(json.dumps(worker_registry(), ensure_ascii=False, indent=2))
    elif args.command == "plan":
        print(json.dumps(plan_worker(args.text), ensure_ascii=False, indent=2))
    elif args.command == "popup-html":
        print(jarvis_popup_html())
    elif args.command == "jarvis":
        print(
            json.dumps(
                jarvis_intent(args.text, confirm=args.confirm),
                ensure_ascii=False,
                indent=2,
                default=str,
            )
        )
    elif args.command == "run":
        print(
            json.dumps(
                run_worker(args.text, confirm=args.confirm, dry_run=not args.execute),
                ensure_ascii=False,
                indent=2,
                default=str,
            )
        )
    elif args.command == "self-test":
        print(json.dumps(self_test(), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
