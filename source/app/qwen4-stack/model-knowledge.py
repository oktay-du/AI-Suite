import html
import json
import pathlib
import re
import time
import urllib.parse
import urllib.request

from suite_transport import public_open

MODELS = pathlib.Path(r"C:\AI\models")
ROOTS = [
    MODELS,
    pathlib.Path(
        str(__import__("pathlib").Path.home()) + "\\ComfyUI-Installs\\Default\\ComfyUI"
    ),
    pathlib.Path(r"C:\AI\qwen4-stack"),
    pathlib.Path(r"C:\AI\omniparser"),
    pathlib.Path(r"C:\AI\triposr"),
    pathlib.Path(r"C:\AI\colpali"),
    pathlib.Path(r"C:\AI\moss-tts-nano"),
]
VAULT = pathlib.Path(
    str(__import__("pathlib").Path.home()) + "\\Obsidian\\QwenArchiv\\Knowledge\\Models"
)
VAULT.mkdir(parents=True, exist_ok=True)


def get(url):
    req = urllib.request.Request(
        url, headers={"User-Agent": "Mozilla/5.0", "Accept": "application/json"}
    )
    return json.load(public_open(req, timeout=30))


def clean(s):
    s = re.sub("<[^>]+>", " ", html.unescape(s or ""))
    return re.sub(r"\s+", " ", s).strip()


def slug(s):
    return re.sub(r"[^A-Za-z0-9._-]+", "-", s).strip("-")[:100]


def dials(text):
    out = {}
    for k, pat in [
        ("steps", r"(\d+)\s*(?:steps|step)"),
        ("cfg", r"(?:CFG|cfg|guidance)[^0-9]{0,12}(\d+(?:\.\d+)?)"),
        ("strength", r"(?:strength|weight)[^0-9]{0,12}(\d+(?:\.\d+)?)"),
        (
            "sampler",
            r"(euler_ancestral|euler|dpmpp_2m_sde|dpmpp_2m|dpmpp_sde|lcm|er_sde)",
        ),
        (
            "scheduler",
            r"(sgm_uniform|beta57|beta|simple|normal|karras|exponential|ddim_uniform)",
        ),
    ]:
        m = re.search(pat, text, re.I)
        if m:
            out[k] = m.group(1)
    return out


files = []
for root in ROOTS:
    if root.exists():
        files += [
            p
            for p in root.rglob("*")
            if p.suffix.lower()
            in (
                ".safetensors",
                ".gguf",
                ".onnx",
                ".pt",
                ".pth",
                ".bin",
                ".ckpt",
                ".engine",
                ".tflite",
            )
            and p.is_file()
            and not any(
                x in p.parts
                for x in (".venv", "site-packages", "node_modules", "__pycache__")
            )
        ]
files = list(dict.fromkeys(files))
print(len(files), "Model files")
index = []
MANUAL = {
    "mopMixtureOfPerverts_instaV10DMD.safetensors": 1854124,
    "NoctQ_V4_int8_convrot.safetensors": 2958896,
    "Chroma1-HD-fp8mixed.safetensors": 1956762,
    "FLUX2_KLEIN_UNLOCKED_V2.safetensors": 2063193,
    "Krea2_TextFusion_Refusal_Reduction.safetensors": 3008549,
    "FramePackI2V_HY_fp8_e4m3fn.safetensors": 1486078,
}
for p in files:
    meta = {}
    mp = p.with_name(p.name + ".metadata.json")
    if not mp.exists():
        mp = p.with_suffix(".metadata.json")
    if mp.exists():
        try:
            meta = json.loads(mp.read_text(encoding="utf-8", errors="ignore"))
        except:
            pass
    c = meta.get("civitai") or {}
    mid = (
        MANUAL.get(p.name)
        or c.get("modelId")
        or c.get("id")
        or meta.get("civitai_model_id")
        or meta.get("model_id")
    )
    vid = c.get("modelVersionId") or meta.get("civitai_version_id")
    civ = None
    source = ""
    # ID can refer to a model or a version.
    for url in ([f"https://civitai.com/api/v1/models/{mid}"] if mid else []) + (
        [
            f"https://civitai.com/api/v1/model-versions/{mid}",
            f"https://civitai.com/api/v1/model-versions/{vid}",
        ]
        if vid or mid
        else []
    ):
        try:
            d = get(url)
            if "modelVersions" in d:
                civ = d
                mid = d["id"]
            elif d.get("modelId"):
                civ = get(f"https://civitai.com/api/v1/models/{d['modelId']}")
                mid = d["modelId"]
                vid = d["id"]
            if civ:
                source = f"https://civitai.red/models/{mid}" + (
                    f"?modelVersionId={vid}" if vid else ""
                )
                break
        except Exception:
            pass
    # Try the filename, stem and first two or three words.
    if not civ:
        core = re.sub(
            r"(?i)(fp8|fp16|bf16|int8|int4|convrot|gguf|q\d+(_k)?(_m|_s|_xl)?|v\d+(\.\d+)?|final|pruned|ema)",
            " ",
            p.stem,
        )
        words = [w for w in re.split(r"[^A-Za-z0-9]+", core) if len(w) > 2]
        queries = [
            " ".join(words),
            " ".join(words[:3]),
            " ".join(words[:2]),
            words[0] if words else p.stem,
        ]
        for q in dict.fromkeys(queries):
            if len(q) < 3:
                continue
            try:
                d = get(
                    "https://civitai.com/api/v1/models?limit=20&query="
                    + urllib.parse.quote(q)
                )
                for m in d.get("items") or []:
                    for v in m.get("modelVersions") or []:
                        if any(
                            (f.get("name") or "").lower() == p.name.lower()
                            or set(
                                re.split(r"[^a-z0-9]+", (f.get("name") or "").lower())
                            )
                            & set(words)
                            >= 2
                            for f in v.get("files") or []
                        ):
                            civ = m
                            mid = m["id"]
                            vid = v["id"]
                            source = (
                                f"https://civitai.red/models/{mid}?modelVersionId={vid}"
                            )
                            break
                    if civ:
                        break
            except Exception:
                pass
            if civ:
                break
            time.sleep(0.15)
    # Hugging Face search
    hf = []
    hf_exact = None
    hf_readme = ""
    try:
        allterms = [
            t
            for t in re.split(r"[^A-Za-z0-9]+", p.parent.name + " " + p.stem)
            if len(t) > 2
        ]
        quant = [
            t.lower()
            for t in allterms
            if t.lower() in ("fp8", "fp16", "bf16", "int8", "int4", "convrot", "gguf")
            or re.match(r"q\d", t.lower())
        ]
        terms = [
            t for t in allterms if t.lower() not in quant + ["model", "safetensors"]
        ]
        hf = []
        for qq in [
            " ".join(terms[:4]),
            " ".join(terms[:3]),
            " ".join(terms[:2]),
            terms[0] if terms else p.stem,
        ]:
            hf += get(
                "https://huggingface.co/api/models?search="
                + urllib.parse.quote(qq)
                + "&limit=20"
            )
        hf = list({x["id"]: x for x in hf}.values())
        for cand in hf:
            try:
                full = get("https://huggingface.co/api/models/" + cand["id"])
                score = max(
                    [
                        len(
                            set(
                                re.split(
                                    r"[^a-z0-9]+", (x.get("rfilename") or "").lower()
                                )
                            )
                            & set(t.lower() for t in terms)
                        )
                        + 0.5
                        * len(
                            set(
                                re.split(
                                    r"[^a-z0-9]+", (x.get("rfilename") or "").lower()
                                )
                            )
                            & set(quant)
                        )
                        for x in full.get("siblings") or []
                    ]
                    + [0]
                )
                if score >= 2 or any(
                    (x.get("rfilename") or "").lower().endswith(p.name.lower())
                    for x in full.get("siblings") or []
                ):
                    hf_exact = cand["id"]
                    break
            except Exception:
                pass
        if hf_exact:
            req = urllib.request.Request(
                f"https://huggingface.co/{hf_exact}/raw/main/README.md",
                headers={"User-Agent": "Mozilla/5.0"},
            )
            hf_readme = public_open(req, timeout=30).read().decode("utf-8", "ignore")
    except Exception:
        pass
    gh = []
    try:
        q = urllib.parse.quote(" ".join(re.split(r"[^A-Za-z0-9]+", p.stem)[:3]))
        gh = (
            get(f"https://api.github.com/search/repositories?q={q}&per_page=5").get(
                "items"
            )
            or []
        )
    except Exception:
        pass
    desc = clean((civ or {}).get("description")) or hf_readme[:8000]
    versions = (civ or {}).get("modelVersions") or []
    trig = []
    images = []
    base = ""
    for v in versions:
        trig += v.get("trainedWords") or []
        base = base or v.get("baseModel") or ""
        desc += " " + clean(v.get("description"))
        for im in v.get("images") or []:
            if im.get("url"):
                images.append(im["url"])
    d = dials(desc)
    name = (civ or {}).get("name") or meta.get("model_name") or p.stem
    rel = str(p)
    fm = {
        "name": name,
        "file": p.name,
        "path": str(p),
        "relative": rel,
        "size_gb": round(p.stat().st_size / 1e9, 3),
        "base_model": base or meta.get("base_model", ""),
        "type": (civ or {}).get("type", ""),
        "trigger": sorted(set(trig)),
        "dials": d,
        "source": source,
        "civitai_id": mid,
        "civitai_version": vid,
        "huggingface_candidates": [x.get("id") for x in hf],
        "huggingface_exact": hf_exact,
        "github_candidates": [x.get("full_name") for x in gh],
    }
    lines = ["---", "model_knowledge: true"]
    for k, v in fm.items():
        lines.append(f"{k}: {json.dumps(v, ensure_ascii=False)}")
    lines += [
        "---",
        "",
        f"# {name}",
        "",
        "## File",
        f"- Pfad: `{p}`",
        f"- Size: {fm['size_gb']} GB",
        f"- Base: {fm['base_model']}",
        f"- Trigger: {', '.join(fm['trigger']) or '-'}",
        f"- Dials: `{json.dumps(d)}`",
        f"- Source: {source or 'not found'}",
        "",
        "## Publisher details",
        desc or "No description found.",
        "",
        "## Versions",
    ]
    for v in versions:
        lines.append(
            f"- **{v.get('name')}** Base {v.get('baseModel')} Trigger {v.get('trainedWords')} files {', '.join(f.get('name', '') for f in v.get('files') or [])}"
        )
    lines += ["", "## Sample images"] + [f"![example]({u})" for u in images[:10]]
    lines += (
        ["", "## HuggingFace Kandidaten"]
        + [f"- https://huggingface.co/{x.get('id')}" for x in hf]
        + ["", "## GitHub candidates"]
        + [f"- {x.get('html_url')} {x.get('description') or ''}" for x in gh]
    )
    lines += [
        "",
        "## Chain rules",
        "- Only combine models using the same base architecture.",
        "- Use the base encoder and VAE. Adjust LoRA strength with the controls.",
        "- Load the base adapter before style and detail adapters.",
        "- If artifacts appear, reduce strength and check the encoder, VAE and sampler.",
    ]
    out = VAULT / (slug(p.stem) + ".md")
    out.write_text("\n".join(lines), encoding="utf-8")
    if civ and mid:
        srcdir = VAULT / "_sources" / str(mid)
        srcdir.mkdir(parents=True, exist_ok=True)
        (srcdir / "api.json").write_text(
            json.dumps(civ, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        for label, url in [
            ("page.html", source),
            ("api-model.json", f"https://civitai.com/api/v1/models/{mid}"),
        ]:
            try:
                req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
                data = public_open(req, timeout=30).read()
                (srcdir / label).write_bytes(data)
            except Exception as e:
                (srcdir / (label + ".error.txt")).write_text(str(e), encoding="utf-8")
    index.append((name, rel, source, out.name))
    print("OK" if civ else "PENDING", p.name, source)
idx = [
    "# Model Knowledge Index",
    "",
    f"{len(index)} Models, {sum(1 for x in index if x[2])} with Civitai source",
    "",
]
for name, rel, source, fn in sorted(index):
    idx.append(f"- [[{fn[:-3]}|{name}]] `{rel}` {source}")
(VAULT / "_Index.md").write_text("\n".join(idx), encoding="utf-8")
print("Vault", VAULT)

# Workflows
wfdir = VAULT / "Workflows"
wfdir.mkdir(exist_ok=True)
widx = []
for root in ROOTS:
    if not root.exists():
        continue
    for p in root.rglob("*.json"):
        if any(x in p.parts for x in (".venv", "site-packages", "node_modules")):
            continue
        try:
            d = json.loads(p.read_text(encoding="utf-8", errors="ignore"))
        except:
            continue
        nodes = (
            d.get("nodes")
            if isinstance(d, dict) and isinstance(d.get("nodes"), list)
            else None
        )
        if not nodes and not (
            isinstance(d, dict)
            and any(isinstance(v, dict) and "class_type" in v for v in d.values())
        ):
            continue
        types = []
        models = []
        dials_w = []
        if nodes:
            for n in nodes:
                types.append(n.get("type", ""))
                vals = n.get("widgets_values") or []
                for v in vals:
                    if isinstance(v, str) and v.lower().endswith(
                        (
                            ".safetensors",
                            ".gguf",
                            ".onnx",
                            ".pt",
                            ".pth",
                            ".bin",
                            ".ckpt",
                        )
                    ):
                        models.append(v)
                    if isinstance(v, (int, float)):
                        dials_w.append(v)
        else:
            for v in d.values():
                if isinstance(v, dict):
                    types.append(v.get("class_type", ""))
                    for x in (v.get("inputs") or {}).values():
                        if isinstance(x, str) and x.lower().endswith(
                            (
                                ".safetensors",
                                ".gguf",
                                ".onnx",
                                ".pt",
                                ".pth",
                                ".bin",
                                ".ckpt",
                            )
                        ):
                            models.append(x)
        name = slug(p.stem) + ".md"
        out = wfdir / name
        lines = (
            [
                "---",
                "workflow: true",
                f"path: {json.dumps(str(p))}",
                f"models: {json.dumps(sorted(set(models)))}",
                f"nodes: {json.dumps(sorted(set(types)))}",
                "---",
                "",
                f"# {p.stem}",
                "",
                "## File",
                str(p),
                "",
                "## Models",
            ]
            + [f"- [[{slug(pathlib.Path(m).stem)}]] `{m}`" for m in sorted(set(models))]
            + ["", "## Nodes"]
            + [f"- {t}" for t in sorted(set(types))]
            + [
                "",
                "## Original JSON",
                "```json",
                json.dumps(d, ensure_ascii=False)[:20000],
                "```",
            ]
        )
        out.write_text("\n".join(lines), encoding="utf-8")
        widx.append((p.stem, str(p), name))
        print("WORKFLOW", p)
(wfdir / "_Index.md").write_text(
    "# Workflows\n\n"
    + "\n".join(f"- [[{n[:-3]}|{t}]] `{p}`" for t, p, n in sorted(widx)),
    encoding="utf-8",
)
print(len(widx), "Workflows", wfdir)
