"""AI Suite is the central manager. OMP Studio is only one part of the suite."""

import json
import pathlib

CONFIG = pathlib.Path(r"C:\AI\qwen4-stack\suite-manager-2026-12-22.json")


def load():
    return json.loads(CONFIG.read_text(encoding="utf-8"))


if __name__ == "__main__":
    print(json.dumps(load(), indent=2, ensure_ascii=False))
