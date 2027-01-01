"""Run the Suite contract from either Windows or Linux, without importing Gradio."""

import contextlib
import importlib.util
import runpy
import sys
from pathlib import Path

STACK = Path(__file__).resolve().parent / "qwen4-stack"
sys.path.insert(0, str(STACK))
from suite_commands import Commands as Commands
from suite_commands import main


def service():
    spec = importlib.util.spec_from_file_location("suite_mcp", STACK / "suite-mcp.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def launch():
    from suite_transport import report_runtime

    if sys.argv[1:] == ["--system"]:
        import json

        from suite_v3 import report

        print(json.dumps(report()))
        return 0
    report_runtime("cli")
    if sys.argv[1:] in (["--compute-profile", "ai"], ["--compute-profile", "training"]):
        import json

        from suite_apps import compute_profile

        status = compute_profile(sys.argv[2])
        print(json.dumps(status))
        return 0 if status["matches"] else 1
    if sys.argv[1:] == ["--neuralsplice-check"]:
        import json

        from suite_neuralsplice import local_capabilities

        result = local_capabilities()
        print(json.dumps(result))
        return 0 if result["ok"] else 1
    if "--cpu" not in sys.argv[1:]:
        return main(service())
    sys.argv.remove("--cpu")
    from suite_cpu import CpuRuntime, index_vault

    setup = runpy.run_path(str(STACK.parent / "Start-Portable.py"))
    root = STACK.parent.parent / "AI-Suite-runtime"
    setup["configure_archive"](root, None)
    with CpuRuntime(root).running() as cpu:
        with contextlib.redirect_stdout(sys.stderr):
            index_vault(cpu)
        return main(service(), cpu)


if __name__ == "__main__":
    sys.exit(launch())
