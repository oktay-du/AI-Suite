"""Static security checks for the local AI Suite."""

import json
from pathlib import Path

BASE = Path(__file__).resolve().parent


def main():
    api = (BASE / "suite-api.py").read_text(encoding="utf-8")
    core = (BASE / "suite-core.py").read_text(encoding="utf-8")
    settings = json.loads((BASE / "suite-settings.json").read_text(encoding="utf-8"))
    checks = {
        "api_localhost_only": "Refusing to bind" in api and "127.0.0.1" in api,
        "api_required_token": "SUITE_API_TOKEN" in api
        and "Bearer" in api
        and "not token.strip()" in api
        and "hmac.compare_digest" in api,
        "api_body_limit": "1_000_000" in api,
        "audit_no_content": settings.get("audit_include_content") is False,
        "settings_source_language_immutable": "IMMUTABLE_SETTINGS" in core,
        "preset_path_restricted": "must stay inside the qwen4-stack folder" in core,
        "gpu_lock_guard": "require_gpu_unlocked" in core,
        "program_control_plan_only": "plan only; program control" in core,
        "self_config_plan_only": "plan only; download" in core,
    }
    print(json.dumps({"ok": all(checks.values()), "checks": checks}, indent=2))
    if not all(checks.values()):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
