"""Summarize today's UTC audit entries locally, without returning their contents."""

import json
from datetime import UTC, datetime
from pathlib import Path


def report(path, day=None):
    day = day or datetime.now(UTC).date()
    counts = dict(ok=0, blocked=0, error=0, other=0)
    result = {
        "date_utc": day.isoformat(),
        "counts": counts,
        "malformed": 0,
        "audit_present": False,
    }
    if path.is_symlink():
        raise PermissionError("Linked audit log refused")
    if not path.exists():
        return result
    result["audit_present"] = True
    with path.open("rb") as source:
        while line := source.readline(65536):
            if len(line) == 65536:
                while not line.endswith(b"\n") and (line := source.readline(65536)):
                    pass
                result["malformed"] += 1
                continue
            try:
                event = json.loads(line)
                stamp = datetime.fromisoformat(event["timestamp"])
                if stamp.tzinfo is None:
                    raise ValueError
                if stamp.astimezone(UTC).date() == day:
                    status = event["status"]
                    counts[status if status in counts else "other"] += 1
            except (TypeError, ValueError, KeyError, OverflowError, RecursionError):
                result["malformed"] += 1
    return result


if __name__ == "__main__":
    print(json.dumps(report(Path(__file__).with_name("suite-audit.jsonl"))))
