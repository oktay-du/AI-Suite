"""Read both Suite GPU lock formats. An absent file uses the caller's policy."""

import json
from pathlib import Path


def read_gpu_lock(path, *, missing_active=False):
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    except FileNotFoundError:
        return {"active": missing_active, "reason": "GPU lock file missing"}
    except (OSError, ValueError):
        data = None
    if isinstance(data, dict):
        flags = [data[k] for k in ("active", "locked") if k in data]
        if flags and all(isinstance(v, bool) for v in flags):
            return {**data, "active": any(flags)}
    return {"active": True, "reason": "Invalid or unreadable GPU lock file."}


def runtime_settings(data):
    """Read legacy routing values without rewriting the operator's settings."""
    if not isinstance(data, dict):
        return data
    schema = data.get("schema", 0)
    if type(schema) is not int or schema != 0:
        return data
    result = data.copy()
    # Explicit current fields take priority after an in-app edit. Nested
    # objects can contain arbitrary operator data. Never merge them wholesale.
    for section, old, key in (
        ("qwen4", "idle_seconds", "qwen4_idle_seconds"),
        ("routing", "mode_switch_policy", "mode_switch_policy"),
        ("routing", "dynamic_devices", "dynamic_devices"),
    ):
        group = data.get(section)
        if key in data or not isinstance(group, dict) or old not in group:
            continue
        value = group[old]
        if key == "qwen4_idle_seconds" and (type(value) is not int or value <= 0):
            raise ValueError("Invalid legacy Qwen4 idle timeout")
        if key == "mode_switch_policy" and value not in ("manual", "automatic"):
            raise ValueError("Invalid legacy routing policy")
        if key == "dynamic_devices" and type(value) is not bool:
            raise ValueError("Invalid legacy device policy")
        result[key] = value
    return result
