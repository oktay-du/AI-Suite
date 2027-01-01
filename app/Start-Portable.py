"""Explicit cross-platform CPU profile. Never runs the Windows production launcher."""

import argparse
import hashlib
import json
import os
import runpy
import signal
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
STACK = ROOT / "qwen4-stack"
sys.path.insert(0, str(STACK))
from suite_apps import Companions
from suite_cpu import CHATS, CpuRuntime, index_vault, lookup

DEMO = {
    "Weather.md": "The weather station on the north shore measures rain and wind. Its internal project name is CopperMoon.",
    "ReadingRoom.md": "The library opens at nine on weekdays. The reading room has desks.",
    "Garden.md": "Tomatoes, beans and lettuce grow in the school garden. Tuesday is watering day.",
}


def configure_archive(root, vault):
    if vault is None:
        vault = root / "Sample archive"
        notes = vault / "Knowledge" / "Apps"
        notes.mkdir(parents=True, exist_ok=True)
        for name, text in DEMO.items():
            target = notes / name
            if not target.exists():
                target.write_text(text, encoding="utf8")
    vault = vault.resolve(strict=True)
    if not vault.is_dir():
        raise ValueError("Vault must be a folder")
    key = hashlib.sha256(str(vault).encode()).hexdigest()[:16]
    os.environ["OBSIDIAN_VAULT"] = str(vault)
    os.environ["SUITE_ARCHIVE_INDEX"] = str(root / "indexes" / key)


def smoke(ui, cpu):
    result = {"chat": {}}
    for model in CHATS:
        history, _, status, report = ui["jarvis_chat_v2"](
            "What is the capital of France? Answer with one word.",
            [],
            model,
            "Auto",
            0,
            cpu=cpu,
        )
        if (
            not history
            or "paris" not in history[-1]["content"].lower()
            or report.get("model") != model
        ):
            raise AssertionError(status)
        result["chat"][model] = history[-1]["content"]
    text, meta = lookup(
        cpu, "What is the project name of the weather station on the north shore?"
    )
    if (
        "CopperMoon" not in text
        or meta["sources"][0] != "Weather.md"
        or "Reranker" not in meta["method"]
    ):
        raise AssertionError(meta)
    result["archive"] = meta
    print(json.dumps(result, ensure_ascii=False, indent=2))


def terminate(signum, frame):
    # Unwind the process contexts even when stopped by a supervisor.
    raise SystemExit(128 + signum)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--runtime", type=Path, default=ROOT.parent / "AI-Suite-runtime"
    )
    parser.add_argument(
        "--vault",
        type=Path,
        help="Explicitly index a QwenArchiv folder instead of example notes",
    )
    parser.add_argument("--port", type=int, default=7862)
    parser.add_argument(
        "--smoke",
        action="store_true",
        help="Run real inference on temporary demo data and exit",
    )
    parser.add_argument(
        "--browser-test", action="store_true", help="Also verify chat in Chromium"
    )
    parser.add_argument(
        "--apps",
        action="store_true",
        help="Run ComfyUI, Unsloth Studio and Kiwix with the Suite",
    )
    parser.add_argument(
        "--desktop", action="store_true", help="Also open the six companion windows"
    )
    args = parser.parse_args()
    signal.signal(signal.SIGTERM, terminate)
    if args.desktop:
        args.apps = True
        if args.vault:
            parser.error("Desktop integration uses the built-in demo archive")
        if sys.platform == "linux" and not os.environ.get("DISPLAY"):
            parser.error(
                "An X display is needed. On the cloud use apps/bin/suite-desktop."
            )
    check = args.smoke or args.browser_test
    if check and args.vault:
        parser.error("Smoke tests only use a temporary example archive")
    os.environ.update(GRADIO_ANALYTICS_ENABLED="False", HF_HUB_OFFLINE="1")
    runtime = args.runtime.resolve(strict=True)
    with tempfile.TemporaryDirectory(dir=runtime) as temp:
        configure_archive(Path(temp) if check else runtime, args.vault)
        ui = runpy.run_path(str(ROOT / "AI-Suite-WebUI.py"))
        with (
            Companions(
                runtime, Path(temp) / "profiles" if check else None
            ) as companions,
            CpuRuntime(runtime).running() as cpu,
        ):
            if args.apps:
                companions.start()
                cpu.apps = True
                if args.desktop:
                    companions.desktop(cpu, Path(temp))
            index_vault(cpu)
            if check:
                smoke(ui, cpu)
                if args.browser_test:
                    from check_ui import check_portable

                    check_portable(ui["build_ui"](cpu))
                if args.apps:
                    results = companions.check(args.desktop, cpu)
                    results["browser"] = args.browser_test
                    results["models"] = list(cpu.workers)
                    report = json.dumps(results, indent=2)
                    (runtime / "apps" / "logs" / "last-passed.json").write_text(
                        report + "\n", encoding="utf8"
                    )
                    print(report)
                return
            demo = ui["build_ui"](cpu)
            demo.queue().launch(
                server_name="127.0.0.1",
                server_port=args.port,
                share=False,
                inbrowser=False,
                css=ui["suite_matrix"].STYLE,
                theme=ui["gr"].themes.Base(primary_hue="indigo"),
            )


if __name__ == "__main__":
    from suite_transport import report_runtime

    report_runtime("portable")
    main()
