"""Run the self-tests of modules referenced by the active UI, without launching it."""

import ast
import contextlib
import io
import json
import re
import sys
from pathlib import Path

from test_suite_interfaces import load

BASE = Path(__file__).resolve().parent


def passed(result):
    if isinstance(result, dict):
        if "ok" in result:
            return result["ok"] is True
        return result.get("total", 0) > 0 and result.get("passed") == result["total"]
    if isinstance(result, bool):
        return result
    if isinstance(result, int):
        return result == 0
    return isinstance(result, str) and bool(
        re.fullmatch(r"self-test (\d+)/\1 passed", result)
    )


def main():
    tree = ast.parse((BASE.parent / "AI-Suite-WebUI.py").read_bytes())
    names = next(
        ast.literal_eval(n.value)
        for n in tree.body
        if isinstance(n, ast.Assign)
        and getattr(n.targets[0], "id", "") == "MODULE_FILES"
    )
    results = {}
    for name in names:
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                module = load(Path(name).stem)
                if not hasattr(module, "self_test"):
                    results[name] = "import only"
                else:
                    result = module.self_test()
                    results[name] = "passed" if passed(result) else "failed"
        except (Exception, SystemExit) as exc:
            results[name] = type(exc).__name__
    failed = {k: v for k, v in results.items() if v not in ("passed", "import only")}
    print(
        json.dumps(
            {
                "ok": not failed,
                "modules": len(results),
                "passed": list(results.values()).count("passed"),
                "failed": failed,
            },
            indent=2,
        )
    )
    return bool(failed)


if __name__ == "__main__":
    sys.exit(main())
