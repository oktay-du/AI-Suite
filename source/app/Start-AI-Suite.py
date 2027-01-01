"""Manual launcher only. The offline installer never imports or runs this file."""

import argparse
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SUITE = ROOT / "AI-Suite-WebUI.py"
API = ROOT / "qwen4-stack" / "suite-api.py"


def api_port(value):
    value = int(value)
    if not 1024 <= value <= 65535 or value in {
        7860,
        7861,
        7862,
        8080,
        8082,
        8083,
        8091,
        8188,
        8191,
        8888,
        11434,
    }:
        raise argparse.ArgumentTypeError("Select a separate non-reserved API port")
    return value


def main():
    sys.path.insert(0, str(ROOT / "qwen4-stack"))
    from suite_transport import python_worker_environment, report_runtime
    from suite_v3 import worker_command

    report_runtime("launcher")
    parser = argparse.ArgumentParser()
    parser.add_argument("--webui", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument(
        "--desktop", action="store_true", help="Open the local Matrix interface"
    )
    parser.add_argument("--api", action="store_true")
    parser.add_argument("--api-port", type=api_port)
    parser.add_argument(
        "--check", action="store_true", help="Read-only file check, no services"
    )
    args = parser.parse_args()
    if args.api != (args.api_port is not None):
        parser.error(
            "Use --api together with --api-port. Port 7861 belongs to the original UI."
        )
    python = Path(sys.executable)
    if not python.is_absolute() or not all(p.is_file() for p in [python, SUITE, API]):
        parser.error("Check SUITE_PYTHON and Suite installation")
    if args.api and not os.environ.get("SUITE_API_TOKEN", "").strip():
        parser.error("SUITE_API_TOKEN required for optional API")
    if args.check:
        print("Suite launcher files present. No services started.")
        return 0
    api = None
    try:
        if args.api:
            command = worker_command(API)
            api = subprocess.Popen(
                [
                    *command,
                    "--host",
                    "127.0.0.1",
                    "--port",
                    str(args.api_port),
                ],
                env=python_worker_environment(os.environ),
            )
        if args.desktop:
            import suite_matrix

            return suite_matrix.desktop()
        if args.webui:
            import runpy

            import suite_matrix

            ui = runpy.run_path(str(SUITE))["build_ui"].__globals__
            build = ui["build_ui"]

            def build_once():
                ui["build_ui"] = build
                return suite_matrix.desktop_ui(ui)

            ui["build_ui"] = build_once
            if "/* Suite Matrix */" not in ui["CSS"]:
                ui["CSS"] += suite_matrix.STYLE
            sys.argv = [str(SUITE)]
            return ui["main"]()
        return subprocess.run(
            [*worker_command(Path(__file__).resolve()), "--webui"],
            check=False,
            env=python_worker_environment(os.environ),
        ).returncode
    finally:
        if api and api.poll() is None:
            api.terminate()
            api.wait(timeout=10)


if __name__ == "__main__":
    sys.exit(main())
