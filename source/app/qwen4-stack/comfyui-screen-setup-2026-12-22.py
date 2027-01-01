"""Set up user's ComfyUI screen layout (2026-12-22).

Goal: a calm, readable canvas instead of open panels everywhere --
classic nodes (Nodes 2.0 / VueNodes off, custom packs like the DLSS
bridge behave better there), top menu, selection toolbox on, tidy
20 px snap grid, spline links, and a ready-made DLSS 5 Runtime Status
workflow so the status check is one click instead of node hunting.

What it does, without press-enter pauses:

1. Finds the frontend settings file(s): ``ComfyUI/user/default/
   comfy.settings.json`` first, then any ``user/*/comfy.settings.json``.
2. Backs every settings file up first (timestamped ``.bak-...`` copy,
   never overwritten, nothing deleted) and preserves every existing
   key it does not explicitly set.
3. Applies only verified frontend setting ids:
   ``Comfy.VueNodes.Enabled=false`` (Nodes 2.0 aus),
   ``Comfy.UseNewMenu="Top"``, ``Comfy.Canvas.SelectionToolbox=true``,
   ``Comfy.SnapToGrid.GridSize=20``, ``Comfy.LinkRenderMode=2``
   (spline; ``--link linear|straight`` for 1/0).
   Panel/sidebar keys already present in the file are inventoried and
   reported, not guessed at -- open/closed panel state is frontend
   session state, so the script prints the exact panel checklist
   instead of inventing setting ids.
4. Discovers the real DLSS status node class name by scanning
   ``custom_nodes/ComfyUI-DLSS5`` for ``NODE_CLASS_MAPPINGS`` /
   ``NODE_DISPLAY_NAME_MAPPINGS`` entries mentioning DLSS + status,
   then writes a small workflow template
   ``user/default/workflows/DLSS-5-Status-2026-12-22.json``
   (existing file is backed up, never silently overwritten).
5. Verifies by re-reading the settings and the workflow JSON.

Important: close ComfyUI before the real run. The running frontend
saves settings as they change and would overwrite this edit; the
script checks ``http://127.0.0.1:8188`` and refuses while it answers
unless ``--force`` is given. Restart ComfyUI afterwards.

Dry-run is the default and changes nothing. Real execution needs
``--run --confirm``. Seed stays 42; nothing is deleted.
``--restore <backup-file>`` copies a settings backup back (the
current file is backed up first as well).
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import sys
import tempfile
from datetime import datetime
from pathlib import Path

from suite_transport import local_open

SEED = 42
COMFY = Path(
    str(__import__("pathlib").Path.home()) + "\\ComfyUI-Installs\\Default\\ComfyUI"
)
STACK = Path(r"C:\AI\qwen4-stack")
GPU_LOCK = STACK / "gpu-lock.json"
ENDPOINT = "http://127.0.0.1:8188"
WORKFLOW_NAME = "DLSS-5-Status-2026-12-22.json"
DLSS_DIR = COMFY / "custom_nodes" / "ComfyUI-DLSS5"

LINK_MODES = {"straight": 0, "linear": 1, "spline": 2, "hidden": 3}


# Verified frontend setting ids only (docs.comfy.org / frontend QA).
def desired_settings(link: str = "spline", grid: int = 20) -> dict:
    return {
        "Comfy.VueNodes.Enabled": False,  # Nodes 2.0 disabled
        "Comfy.UseNewMenu": "Top",
        "Comfy.Canvas.SelectionToolbox": True,
        "Comfy.SnapToGrid.GridSize": int(grid),
        "Comfy.LinkRenderMode": LINK_MODES[link],
    }


PANEL_CHECKLIST = [
    "Left sidebar: keep the icon rail, close the wide Nodes panel "
    "(click the Nodes icon again) -- canvas gets the space.",
    "Right side: close Workflow Overview (properties toggle, top "
    "right) unless a node is selected; open it only to edit.",
    "Bottom panel / Console: closed during generation, open only "
    "for logs (bottom-left icons).",
    "Dismiss the 'Node Pack Issues Detected' dialog with the X; "
    "the 3 failed packs (impact-pack, impact-subpack, "
    "lora-manager) are a separate fix, not a layout problem.",
    "Zoom: fit view after opening a workflow (canvas controls, "
    "bottom right), minimap only for large graphs.",
]

PANEL_KEY_RE = re.compile(r"sidebar|panel|bottom|properties", re.I)


def gpu_locked(lock_path: Path = GPU_LOCK) -> bool:
    try:
        data = json.loads(lock_path.read_text(encoding="utf-8"))
    except Exception:
        return False
    return bool(data.get("active") or data.get("locked"))


def comfy_running(endpoint: str = ENDPOINT, timeout: float = 2.0) -> bool:
    try:
        with local_open(endpoint + "/system_stats", timeout=timeout) as resp:
            return resp.status == 200
    except Exception:
        return False


def find_settings_files(comfy: Path = COMFY) -> list[Path]:
    user = comfy / "user"
    found: list[Path] = []
    primary = user / "default" / "comfy.settings.json"
    if primary.exists():
        found.append(primary)
    if user.exists():
        for path in sorted(user.glob("*/comfy.settings.json")):
            if path not in found:
                found.append(path)
    return found


def load_settings(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}
    except Exception as exc:  # corrupt JSON: report, never clobber
        raise ValueError(f"{path}: unreadable settings JSON: {exc}") from exc
    if not isinstance(data, dict):
        raise ValueError(f"{path}: settings JSON is not an object")
    return data


def backup_file(path: Path, stamp: str | None = None) -> Path | None:
    if not path.exists():
        return None
    stamp = stamp or datetime.now().strftime("%Y-%m-%d-%H%M%S")
    backup = path.with_name(path.name + f".bak-{stamp}")
    counter = 1
    while backup.exists():
        backup = path.with_name(path.name + f".bak-{stamp}-{counter}")
        counter += 1
    shutil.copy2(path, backup)
    return backup


def apply_settings(settings: dict, desired: dict) -> tuple[dict, dict]:
    """Return (new_settings, changes); unknown keys are preserved."""
    new = dict(settings)
    changes = {}
    for key, value in desired.items():
        old = new.get(key, "<absent>")
        if old != value:
            changes[key] = {"from": old, "to": value}
        new[key] = value
    return new, changes


def panel_keys(settings: dict) -> dict:
    return {k: v for k, v in sorted(settings.items()) if PANEL_KEY_RE.search(k)}


def write_json_atomic(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp-screen-setup")
    tmp.write_text(
        json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    tmp.replace(path)


# ---------------------------------------------------------------- DLSS node
def discover_dlss_status_node(dlss_dir: Path = DLSS_DIR) -> dict:
    """Find the status node class name in the installed HECer pack."""
    candidates: list[str] = []
    display: dict[str, str] = {}
    if dlss_dir.exists():
        for py in sorted(dlss_dir.rglob("*.py")):
            if "runtime" in py.parts:
                continue
            try:
                text = py.read_text(encoding="utf-8", errors="ignore")
            except Exception:
                continue
            for key, label in re.findall(
                r"""["']([^"']+)["']\s*:\s*["']([^"']*[Dd][Ll][Ss][Ss]"""
                r"""[^"']*)["']""",
                text,
            ):
                display[key] = label
            for key in re.findall(
                r"""["']([A-Za-z0-9_]*[Dd][Ll][Ss][Ss][A-Za-z0-9_]*)["']"""
                r"""\s*:""",
                text,
            ):
                if key not in candidates:
                    candidates.append(key)
    # Prefer a display label that literally says Runtime Status.
    for key, label in display.items():
        if "status" in label.lower():
            return {
                "node_type": key,
                "display": label,
                "source": "display-name mapping in installed pack",
            }
    for key in candidates:
        if "status" in key.lower():
            return {
                "node_type": key,
                "display": display.get(key),
                "source": "class mapping key in installed pack",
            }
    return {
        "node_type": None,
        "display": None,
        "candidates": candidates[:20],
        "source": "not found; workflow template skipped, "
        "add the node once by hand (Experimental DLSS "
        "Bridge > setup > DLSS 5 Runtime Status)",
    }


def build_dlss_workflow(node_type: str) -> dict:
    return {
        "id": "dlss-5-status-2026-12-22",
        "revision": 0,
        "last_node_id": 2,
        "last_link_id": 0,
        "nodes": [
            {
                "id": 1,
                "type": node_type,
                "pos": [120, 120],
                "size": [640, 420],
                "flags": {},
                "order": 0,
                "mode": 0,
                "inputs": [],
                "outputs": [{"name": "STRING", "type": "STRING", "links": None}],
                "properties": {"Node name for S&R": node_type},
                "widgets_values": [],
            },
            {
                "id": 2,
                "type": "Note",
                "pos": [120, 580],
                "size": [640, 140],
                "flags": {},
                "order": 1,
                "mode": 0,
                "inputs": [],
                "outputs": [],
                "properties": {},
                "widgets_values": [
                    "DLSS 5 Runtime Status (HECer bridge). Press Run; "
                    "Python / VapourSynth / NumPy / SR / NR plugin "
                    "probes must read PASS. Seed 42 stays the "
                    "generation default everywhere else."
                ],
                "color": "#432",
                "bgcolor": "#653",
            },
        ],
        "links": [],
        "groups": [],
        "config": {},
        "extra": {
            "ds": {"scale": 1.0, "offset": [0, 0]},
            "seed": SEED,
            "created_by": "comfyui-screen-setup-2026-12-22.py",
        },
        "version": 0.4,
    }


# ------------------------------------------------------------------- actions
def plan(comfy: Path = COMFY, link: str = "spline", grid: int = 20) -> dict:
    files = find_settings_files(comfy)
    desired = desired_settings(link, grid)
    per_file = []
    for path in files:
        try:
            settings = load_settings(path)
            _, changes = apply_settings(settings, desired)
            per_file.append(
                {
                    "path": str(path),
                    "keys": len(settings),
                    "changes": changes,
                    "panel_keys": panel_keys(settings),
                }
            )
        except ValueError as exc:
            per_file.append({"path": str(path), "error": str(exc)})
    return {
        "seed": SEED,
        "gpu_locked": gpu_locked(),
        "comfy_running": comfy_running(),
        "settings_files": per_file,
        "desired": desired,
        "dlss_node": discover_dlss_status_node(
            comfy / "custom_nodes" / "ComfyUI-DLSS5"
        ),
        "workflow_target": str(
            comfy / "user" / "default" / "workflows" / WORKFLOW_NAME
        ),
        "panel_checklist": PANEL_CHECKLIST,
    }


def execute(
    comfy: Path = COMFY, link: str = "spline", grid: int = 20, force: bool = False
) -> dict:
    if comfy_running() and not force:
        return {
            "ok": False,
            "blocked": "ComfyUI is running; the frontend would "
            "overwrite the settings edit. Close ComfyUI "
            "first, or rerun with --force.",
        }
    desired = desired_settings(link, grid)
    stamp = datetime.now().strftime("%Y-%m-%d-%H%M%S")
    results = []
    files = find_settings_files(comfy)
    if not files:  # fresh install: create the primary file
        files = [comfy / "user" / "default" / "comfy.settings.json"]
    for path in files:
        settings = load_settings(path)
        backup = backup_file(path, stamp)
        new, changes = apply_settings(settings, desired)
        write_json_atomic(path, new)
        verify = load_settings(path)
        ok = all(verify.get(k) == v for k, v in desired.items())
        results.append(
            {
                "path": str(path),
                "backup": str(backup) if backup else None,
                "changes": changes,
                "verified": ok,
            }
        )
    node = discover_dlss_status_node(comfy / "custom_nodes" / "ComfyUI-DLSS5")
    workflow = {"written": None, "backup": None, "node": node}
    if node.get("node_type"):
        target = comfy / "user" / "default" / "workflows" / WORKFLOW_NAME
        backup = backup_file(target, stamp)
        write_json_atomic(target, build_dlss_workflow(node["node_type"]))
        reparsed = json.loads(target.read_text(encoding="utf-8"))
        workflow.update(
            {
                "written": str(target),
                "backup": str(backup) if backup else None,
                "verified": reparsed["nodes"][0]["type"] == node["node_type"],
            }
        )
    ok = all(r["verified"] for r in results) and (
        workflow["written"] is None or workflow.get("verified")
    )
    return {
        "ok": bool(ok),
        "seed": SEED,
        "settings": results,
        "workflow": workflow,
        "panel_checklist": PANEL_CHECKLIST,
        "next": "Restart ComfyUI, open Workflows > " + WORKFLOW_NAME + ", press Run.",
    }


def restore(backup: Path, comfy: Path = COMFY) -> dict:
    if not backup.exists():
        return {"ok": False, "error": f"backup not found: {backup}"}
    data = load_settings(backup)  # validates JSON object
    target = comfy / "user" / "default" / "comfy.settings.json"
    safety = backup_file(target)
    write_json_atomic(target, data)
    return {
        "ok": load_settings(target) == data,
        "restored_from": str(backup),
        "target": str(target),
        "previous_backed_up_to": str(safety) if safety else None,
    }


# ----------------------------------------------------------------- self-test
def self_test() -> int:
    checks = []

    def check(name: str, cond: bool) -> None:
        checks.append((name, bool(cond)))
        print(("PASS " if cond else "FAIL ") + name)

    desired = desired_settings()
    check("nodes2 off", desired["Comfy.VueNodes.Enabled"] is False)
    check("grid 20", desired["Comfy.SnapToGrid.GridSize"] == 20)
    check("link spline=2", desired["Comfy.LinkRenderMode"] == 2)
    check("link linear=1", desired_settings("linear")["Comfy.LinkRenderMode"] == 1)
    check("seed 42", SEED == 42)

    with tempfile.TemporaryDirectory() as tmp:
        comfy = Path(tmp) / "ComfyUI"
        settings_path = comfy / "user" / "default" / "comfy.settings.json"
        settings_path.parent.mkdir(parents=True)
        original = {
            "Comfy.VueNodes.Enabled": True,
            "My.Custom.Key": {"keep": [1, 2]},
            "Comfy.Sidebar.Location": "left",
        }
        settings_path.write_text(json.dumps(original), encoding="utf-8")
        dlss = comfy / "custom_nodes" / "ComfyUI-DLSS5"
        dlss.mkdir(parents=True)
        (dlss / "nodes.py").write_text(
            'NODE_CLASS_MAPPINGS = {"DLSS5RuntimeStatus": object}\n'
            "NODE_DISPLAY_NAME_MAPPINGS = "
            '{"DLSS5RuntimeStatus": "DLSS 5 Runtime Status"}\n',
            encoding="utf-8",
        )

        found = find_settings_files(comfy)
        check("settings found", found == [settings_path])
        node = discover_dlss_status_node(dlss)
        check("dlss node discovered", node["node_type"] == "DLSS5RuntimeStatus")
        check(
            "panel keys inventoried",
            panel_keys(original) == {"Comfy.Sidebar.Location": "left"},
        )

        before = settings_path.read_text(encoding="utf-8")
        p = plan(comfy)
        check(
            "dry plan changes nothing",
            settings_path.read_text(encoding="utf-8") == before,
        )
        check(
            "plan shows vue change",
            p["settings_files"][0]["changes"]["Comfy.VueNodes.Enabled"]["to"] is False,
        )

        result = execute(comfy, force=True)
        check("execute ok", result["ok"])
        after = load_settings(settings_path)
        check("unknown key preserved", after["My.Custom.Key"] == {"keep": [1, 2]})
        check("vue off written", after["Comfy.VueNodes.Enabled"] is False)
        backups = list(settings_path.parent.glob("*.bak-*"))
        check("settings backup created", len(backups) == 1)
        check(
            "backup holds original",
            json.loads(backups[0].read_text(encoding="utf-8")) == original,
        )
        wf = Path(result["workflow"]["written"])
        check(
            "workflow written+verified", wf.exists() and result["workflow"]["verified"]
        )
        check(
            "workflow node type",
            json.loads(wf.read_text(encoding="utf-8"))["nodes"][0]["type"]
            == "DLSS5RuntimeStatus",
        )

        again = execute(comfy, force=True)
        check(
            "second run ok + workflow backed up",
            again["ok"] and again["workflow"]["backup"] is not None,
        )
        restored = restore(backups[0], comfy)
        check("restore ok", restored["ok"] and load_settings(settings_path) == original)
        check(
            "restore kept safety backup", restored["previous_backed_up_to"] is not None
        )

    missing = discover_dlss_status_node(Path("/nonexistent-dlss"))
    check("missing pack reported, not guessed", missing["node_type"] is None)
    bad = Path(tempfile.mkdtemp()) / "comfy.settings.json"
    bad.write_text("{broken", encoding="utf-8")
    try:
        load_settings(bad)
        check("corrupt settings refused", False)
    except ValueError:
        check("corrupt settings refused", True)

    passed = sum(1 for _, ok in checks if ok)
    print(f"self-test {passed}/{len(checks)} passed")
    return 0 if passed == len(checks) else 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="ComfyUI screen setup: settings backup, Nodes 2.0 "
        "off, grid/link, DLSS status workflow (seed 42)."
    )
    parser.add_argument("--run", action="store_true", help="execute (needs --confirm)")
    parser.add_argument("--confirm", action="store_true")
    parser.add_argument(
        "--force", action="store_true", help="run even while ComfyUI answers on 8188"
    )
    parser.add_argument("--link", choices=sorted(LINK_MODES), default="spline")
    parser.add_argument("--grid", type=int, default=20)
    parser.add_argument("--comfy", type=Path, default=COMFY)
    parser.add_argument(
        "--restore",
        type=Path,
        default=None,
        help="restore a comfy.settings.json backup",
    )
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args(argv)

    if args.self_test:
        return self_test()
    if args.restore:
        if not (args.run and args.confirm):
            print(
                json.dumps(
                    {"dry_run": True, "would_restore": str(args.restore)}, indent=2
                )
            )
            return 0
        print(
            json.dumps(restore(args.restore, args.comfy), indent=2, ensure_ascii=False)
        )
        return 0
    if not args.run:
        print(
            json.dumps(
                {"dry_run": True, **plan(args.comfy, args.link, args.grid)},
                indent=2,
                ensure_ascii=False,
            )
        )
        print("Dry-run only. Close ComfyUI, then rerun with --run --confirm.")
        return 0
    if not args.confirm:
        print("--run needs --confirm; nothing changed.", file=sys.stderr)
        return 2
    result = execute(args.comfy, args.link, args.grid, args.force)
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0 if result.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
