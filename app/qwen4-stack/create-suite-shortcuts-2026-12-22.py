#!/usr/bin/env python3
"""Create AI Suite start and stop shortcuts in the Desktop AI Modes folder."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PYTHON = sys.executable
SHORTCUTS = [
    {
        "name": "Start AI Suite.lnk",
        "script": str(ROOT / "qwen4-stack/start-new-suite-7860-2026-12-22.py"),
        "description": "Start the new AI Suite on port 7860",
    },
    {
        "name": "Start original AI Suite.lnk",
        "script": str(ROOT / "qwen4-stack/start-original-suite-7861-2026-12-22.py"),
        "description": "Start the original Local AI Suite on port 7861",
    },
    {
        "name": "Start both suites.lnk",
        "script": str(ROOT / "qwen4-stack/start-both-suites-2026-12-22.py"),
        "description": "Start both AI Suites on ports 7860 and 7861",
    },
    {
        "name": "Close new AI Suite.lnk",
        "script": str(ROOT / "qwen4-stack/stop-new-suite-7860-2026-12-22.py"),
        "description": "Stop the new AI Suite on port 7860",
    },
    {
        "name": "Close original AI Suite.lnk",
        "script": str(ROOT / "qwen4-stack/stop-original-suite-7861-2026-12-22.py"),
        "description": "Stop the original Local AI Suite on port 7861",
    },
    {
        "name": "Close both AI Suites.lnk",
        "script": str(ROOT / "qwen4-stack/stop-both-suites-2026-12-22.py"),
        "description": "Stop both AI Suites on ports 7860 and 7861",
    },
]


def ps_quote(value: str) -> str:
    return "'" + value.replace("'", "''") + "'"


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Create AI Suite shortcuts in Desktop\\AI Modes."
    )
    parser.add_argument(
        "--check", action="store_true", help="Only list the shortcuts; create nothing."
    )
    args = parser.parse_args()

    if args.check:
        print(
            json.dumps(
                {"folder": "Desktop\\AI Modes", "shortcuts": SHORTCUTS}, indent=2
            )
        )
        return 0

    lines = [
        "$ErrorActionPreference = 'Stop'",
        "$desktop = [Environment]::GetFolderPath('Desktop')",
        "$folder = Join-Path $desktop 'AI Modes'",
        "New-Item -ItemType Directory -Path $folder -Force | Out-Null",
        "$shell = New-Object -ComObject WScript.Shell",
        "$created = @()",
    ]
    for item in SHORTCUTS:
        lines.extend(
            [
                f"$path = Join-Path $folder {ps_quote(item['name'])}",
                "$shortcut = $shell.CreateShortcut($path)",
                f"$shortcut.TargetPath = {ps_quote(PYTHON)}",
                f"$shortcut.Arguments = {ps_quote(chr(34) + item['script'] + chr(34))}",
                "$shortcut.WorkingDirectory = 'C:\\AI'",
                f"$shortcut.IconLocation = {ps_quote(PYTHON + ',0')}",
                f"$shortcut.Description = {ps_quote(item['description'])}",
                "$shortcut.Save()",
                "$created += $path",
            ]
        )
    lines.append("$created | ConvertTo-Json")

    completed = subprocess.run(
        [
            "powershell.exe",
            "-NoProfile",
            "-ExecutionPolicy",
            "Bypass",
            "-Command",
            "\n".join(lines),
        ],
        capture_output=True,
        text=True,
        check=False,
    )

    if completed.returncode != 0:
        print(
            json.dumps(
                {
                    "ok": False,
                    "error": (completed.stderr or completed.stdout).strip(),
                },
                indent=2,
            )
        )
        return 1

    created = []
    output = completed.stdout.strip()
    if output:
        try:
            parsed = json.loads(output)
            created = parsed if isinstance(parsed, list) else [parsed]
        except json.JSONDecodeError:
            created = [line.strip() for line in output.splitlines() if line.strip()]

    print(
        json.dumps(
            {
                "ok": True,
                "folder": "Desktop\\AI Modes",
                "created": created,
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
