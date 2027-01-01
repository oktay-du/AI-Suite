import sys

from suite_transport import public_open

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import concurrent.futures
import json
import os
import pathlib
import re
import shutil
import time
import urllib.parse
import urllib.request

NEW = []  # No personal model subscriptions are shipped.
ROOT = pathlib.Path(r"C:\AI\models\comfyui")
STATE = pathlib.Path(r"C:\AI\qwen4-stack\model-maintenance-state.json")
VAULT = pathlib.Path(
    str(__import__("pathlib").Path.home()) + "\\Obsidian\\QwenArchiv\\Knowledge\\Models"
)
TOKEN = pathlib.Path(r"C:\AI\qwen4-stack\civitai-token.txt").read_text().strip()
state = json.loads(STATE.read_text()) if STATE.exists() else {}
now = time.time()
# Local metadata determines the installed version.
local = {}
for p in ROOT.rglob("*.metadata.json"):
    try:
        d = json.loads(p.read_text(encoding="utf-8", errors="ignore"))
        mid = str(d.get("civitai_model_id") or "")
        if mid.isdigit():
            local[mid] = {"version": d.get("civitai_version_id"), "file": str(p)[:-14]}
    except:
        pass
files_by_name = {}
for p in ROOT.rglob("*"):
    if p.is_file() and not p.name.endswith((".metadata.json", ".part")):
        files_by_name.setdefault(p.name.lower(), []).append(p)
ids = sorted(set(NEW) | {int(x) for x in local})
todo = [
    i
    for i in ids
    if now - state.get(str(i), {}).get("checked", 0) > 7 * 86400 or str(i) not in local
]
print(f"Total IDs={len(ids)} fresh cache={len(ids) - len(todo)} pending={len(todo)}")


def get(mid):
    req = urllib.request.Request(
        f"https://civitai.red/api/v1/models/{mid}",
        headers={"User-Agent": "Mozilla/5.0", "Authorization": "Bearer " + TOKEN},
    )
    return mid, json.load(public_open(req, timeout=60))


def dl(url, dest):
    if urllib.parse.urlsplit(url).hostname not in {"civitai.com", "civitai.red"}:
        raise ValueError("Unexpected model host")
    req = urllib.request.Request(
        url, headers={"User-Agent": "Mozilla/5.0", "Authorization": "Bearer " + TOKEN}
    )
    part = dest.with_name(dest.name + ".part")
    with public_open(req, timeout=180) as r, open(part, "wb") as out:
        shutil.copyfileobj(r, out, 1024 * 1024)
    assert part.stat().st_size > 1000 and part.open("rb").read(1) != b"<", (
        "HTML instead of a file"
    )
    os.replace(part, dest)


FOLD = {
    "Checkpoint": "diffusion_models",
    "LORA": "loras",
    "LoCon": "loras",
    "TextualInversion": "embeddings",
    "Controlnet": "controlnet",
    "Upscaler": "upscale_models",
    "VAE": "vae",
    "Workflows": "workflows",
}
results = {}
with concurrent.futures.ThreadPoolExecutor(max_workers=8) as ex:
    for fut in concurrent.futures.as_completed([ex.submit(get, i) for i in todo]):
        try:
            mid, d = fut.result()
            results[mid] = d
        except Exception as e:
            print("API ERROR", e)
upd = new = fail = 0
for mid, d in sorted(results.items()):
    versions = d.get("modelVersions") or []
    v = versions[0] if versions else {}
    base = str(v.get("baseModel") or "")
    src = VAULT / "_sources" / str(mid)
    src.mkdir(parents=True, exist_ok=True)
    (src / "api.json").write_text(
        json.dumps(d, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    desc = re.sub("<[^>]+>", " ", d.get("description") or "")
    (
        VAULT / f"{mid}-{re.sub(r'[^A-Za-z0-9_-]+', '-', d.get('name') or str(mid))}.md"
    ).write_text(
        f"---\ncivitai_id: {mid}\nversion: {v.get('id')}\ntype: {d.get('type')}\nbase: {base}\ntrigger: {v.get('trainedWords')}\nsource: https://civitai.red/models/{mid}\n---\n# {d.get('name')}\n\n{desc[:8000]}\n",
        encoding="utf-8",
    )
    installed = local.get(str(mid), {}).get("version")
    if not installed:
        for ver in versions:
            for f in ver.get("files") or []:
                for lp in files_by_name.get((f.get("name") or "").lower(), []):
                    exp = int((f.get("sizeKB") or 0) * 1024)
                    if not exp or abs(lp.stat().st_size - exp) <= max(
                        1048576, exp // 100
                    ):
                        installed = ver.get("id")
                        local[str(mid)] = {"version": installed, "file": str(lp)}
                        print(
                            "MATCH local",
                            mid,
                            d.get("name"),
                            lp.name,
                            "Version",
                            installed,
                        )
                        break
                if installed:
                    break
            if installed:
                break
    is_new = str(mid) not in local
    is_upd = installed and v.get("id") and int(installed) != int(v["id"])
    state[str(mid)] = {
        "checked": now,
        "latest_version": v.get("id"),
        "installed_version": installed,
        "name": d.get("name"),
    }
    if not is_new and not is_upd:
        continue
    if any(x in base.lower() for x in ("pony", "illustrious")):
        print("SKIP Base", mid, d.get("name"), base)
        continue
    # Optional files across all versions
    cand = []
    for ver in versions:
        for f in ver.get("files") or []:
            n = (f.get("name") or "").lower()
            if n.endswith((".safetensors", ".gguf", ".onnx", ".pt")) and not any(
                x in n for x in ("vae", "encoder", "clip")
            ):
                cand.append((ver, f))
    pref = [
        "nvfp4",
        "int4",
        "int8_convrot",
        "int8-convrot",
        "fp8",
        "mxfp8",
        "q5_k",
        "q4_k",
        "int8",
    ]
    chosen = None
    for t in pref:
        chosen = next(
            (
                (ver, f)
                for ver, f in cand
                if t in (f.get("name") or "").lower()
                and (d.get("type") != "Checkpoint" or (f.get("sizeKB") or 0) / 1e6 <= 8)
            ),
            None,
        )
        if chosen:
            break
    if not chosen and cand:
        cand2 = [
            x
            for x in cand
            if d.get("type") != "Checkpoint" or (x[1].get("sizeKB") or 0) / 1e6 <= 8
        ]
        if cand2:
            chosen = min(cand2, key=lambda x: x[1].get("sizeKB") or 9e18)
    if not chosen:
        print(
            "PENDING no matching quantization up to 8 GB",
            mid,
            d.get("name"),
            [
                (f.get("name"), round((f.get("sizeKB") or 0) / 1e6, 2))
                for _, f in cand[:8]
            ],
        )
        continue
    ver, f = chosen
    folder = ROOT / FOLD.get(d.get("type"), "other")
    folder.mkdir(parents=True, exist_ok=True)
    dest = folder / f["name"]
    print(
        ("UPDATE" if is_upd else "NEU"),
        mid,
        d.get("name"),
        installed,
        "->",
        ver.get("id"),
        f["name"],
        round((f.get("sizeKB") or 0) / 1e6, 2),
        "GB",
    )
    try:
        if not (
            dest.exists()
            and dest.stat().st_size > 1000
            and dest.open("rb").read(1) != b"<"
        ):
            dl(f["downloadUrl"], dest)
        dest.with_suffix(dest.suffix + ".metadata.json").write_text(
            json.dumps(
                {
                    "civitai_model_id": mid,
                    "civitai_version_id": ver.get("id"),
                    "model_name": d.get("name"),
                    "base_model": ver.get("baseModel"),
                    "type": d.get("type"),
                    "trigger_words": ver.get("trainedWords"),
                },
                ensure_ascii=False,
                indent=2,
            ),
            encoding="utf-8",
        )
        state[str(mid)]["installed_version"] = ver.get("id")
        upd += 1 if is_upd else 0
        new += 1 if is_new else 0
    except Exception as e:
        print("ERROR", mid, e)
        fail += 1
    STATE.write_text(json.dumps(state, indent=2), encoding="utf-8")
STATE.write_text(json.dumps(state, indent=2), encoding="utf-8")
print(
    f"Done new={new} updates={upd} error={fail} cache={len(state)} next check in 7 days"
)
