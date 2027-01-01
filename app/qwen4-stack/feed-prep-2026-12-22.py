#!/usr/bin/env python3
"""Feed follow-up preparation for user's local stack.

Default mode is dry-run: it only prints commands and checks local paths.
No GPU work is started. Downloads require an explicit flag.
"""

import argparse
import json
import pathlib
import shutil
import subprocess
import sys
import urllib.request
import zipfile

from suite_transport import public_open

ROOT = pathlib.Path(r"C:\AI\qwen4-stack")
COMFY = pathlib.Path(
    str(__import__("pathlib").Path.home()) + "\\ComfyUI-Installs\\Default\\ComfyUI"
)
COMFY_PY = COMFY / ".venv" / "Scripts" / "python.exe"
LLAMA = pathlib.Path(r"C:\AI\llama.cpp-cuda-vulkan\llama-server.exe")
LLAMA_BENCH = pathlib.Path(r"C:\AI\llama.cpp-cuda-vulkan\llama-bench.exe")
MODELS_INI = pathlib.Path(r"C:\AI\models\llm\qwen4-35b-a3b\models.ini")
MODELS_LU_INI = pathlib.Path(r"C:\AI\models\llm\qwen4-35b-a3b\models-lu.ini")
TOKEN_FILE = ROOT / "civitai-token.txt"

PRESETS = {
    "comfyui_batch_prompt_encoding": {
        "enabled_for_batch": True,
        "comfyui_flags": ["--cache-classic", "--disable-pinned-memory"],
        "optional_flags_to_bench": ["--reserve-vram", "2"],
        "method": [
            "Encode pass: one API request with only the text-encoder nodes for every prompt, each ending in a preview/output node so ComfyUI executes it.",
            "Image passes: one request per image with byte-identical encoder node inputs, so --cache-classic returns cached conditioning.",
            "Keep inert copies of the next encoder nodes in every image request; classic cache otherwise drops conditionings not present in the latest request.",
            "Bench same seed 42, same prompts: normal queue vs batch-encode; record encoder load, model load, sampling, total, VRAM, RAM, paging.",
        ],
        "source": "https://civitai.com/articles/41606/how-i-run-perfection-h3i-21-gb-on-a-16-gb-amd-card-at-34-s-per-image",
    },
    "amafloat": {
        "comfyui_drop_in": False,
        "use": "archive/storage compression or AmaFloat runtime only; restoring .amaf gives ordinary BF16 and no ComfyUI VRAM saving",
        "flux2_klein_repo": "AmaLS367/FLUX.2-klein-4B-AmaFloat",
        "install": "pip install amafloat",
        "restore_example": "amafloat decompress transformer\\model.amaf restored\\transformer\\model.safetensors",
        "source": "https://huggingface.co/AmaLS367/FLUX.2-klein-4B-AmaFloat",
    },
    "omp_thinking_cap": {
        "config_file": (
            str(__import__("pathlib").Path.home()) + "\\.omp\\agent\\config.yml"
        ),
        "setting": "task.capEffortAtParent: false",
        "reason": "OMP 19.8.6 caps subagents at parent thinking level; 19.8.7 adds opt-out. False preserves configured xhigh workers under a low parent.",
        "source": "https://agentpi.app/changelog/oh-my-pi",
    },
    "dicompute_cpu_vs_vulkan1": {
        "models": [
            "botpsy-0.8b",
            "qwen35-2b-vision-heretic",
            "qwen35-4b-abl",
            "qwen3-embedding",
            "qwen3-reranker",
        ],
        "variants": ["CPU: -ngl 0", "Vulkan1: --device Vulkan1 -ngl 99"],
        "measure": [
            "load time",
            "prompt tok/s",
            "decode tok/s",
            "TTFT",
            "RAM",
            "shared GPU memory",
            "parallel while Qwen4 busy",
            "correctness",
        ],
        "note": "DiCompute measured UHD 630 at about half CPU speed; user's Intel Xe must be measured, not assumed.",
        "source": "https://dicompute.ai/docs/provider/agent-release-notes/v01022-2026-12-20",
    },
    "open_skydive_reflex": {
        "repo": "zachreichert2000/Open-Skydive-Reflex-4B-v5.0-GGUF",
        "license": "Apache-2.0",
        "recommended": "Q4_K_M + BF16 mmproj",
        "provider_claim": "Q4_K_M 3.58 GiB disk / 6.41 GiB peak VRAM at 8K on RTX PRO 6000; verify on RTX 4060 Laptop",
        "target_dir": r"C:\AI\models\vision\Open-Skydive-Reflex-4B-v5.0-GGUF",
        "source": "https://huggingface.co/zachreichert2000/Open-Skydive-Reflex-4B-v5.0-GGUF",
    },
    "speculation_presets": {
        "code": {
            "engine": "llama.cpp MTP now; Seppia/DFlash2 candidate",
            "spec_draft_n_max": 3,
            "temp": 0.2,
        },
        "security_tool_use": {
            "engine": "llama.cpp MTP",
            "spec_draft_n_max": 2,
            "temp": 0.3,
        },
        "german_prose": {
            "engine": "llama.cpp MTP small or no speculation",
            "spec_draft_n_max": 1,
            "temp": 0.6,
        },
        "chat_de_en_tr": {
            "engine": "llama.cpp MTP current",
            "spec_draft_n_max": 2,
            "temp": 0.6,
        },
        "vision": {
            "engine": "qwen4-vision MTP current",
            "spec_draft_n_max": 2,
            "temp": 0.6,
        },
        "rule": "Orchestrator classifies task; switching preset that needs model reload only at session/task boundary, never mid-answer. Bench acceptance and tok/s separately per task and model.",
        "seppia_note": "Seppia supports sm_89 RTX 40 but benchmarks target 24 GiB; BUSL-1.1 free under $1M. Do not replace llama.cpp before 8 GB bench.",
        "source": "https://github.com/sfumato-ai/seppia",
    },
    "moe_cache_fit_bench": {
        "models": [
            "qwen4-35b-a3b-iq2s",
            "qwen4-vision",
            "every other MoE GGUF in router INIs",
        ],
        "variants": [
            "current: -cmoe --moe-cache-mib 2560 -b 2048 -ub 1024 ctx 65536 spec-draft-n-max 2",
            "fit: --moe-cache-fit (keep ctx/spec/lora/mmproj explicit)",
            "fit-margin: --moe-cache-fit -fitt 512",
            "fit-ubatch: --moe-cache-fit -b 2048 -ub 2048",
            "cpu-share sweep after fit: --moe-cache-cpu-share 0.1 / 0.25 / 0.4",
        ],
        "tasks": [
            "code",
            "German prose",
            "Turkish",
            "security/tool use",
            "long prompt",
            "vision for qwen4-vision",
        ],
        "measure": [
            "load/unload",
            "TTFT",
            "prompt tok/s",
            "decode tok/s",
            "acceptance",
            "VRAM free/used",
            "RAM free/used",
            "correctness",
        ],
        "warning": "Given arguments are kept by --moe-cache-fit; remove moe-cache-mib/ubatch/load-mode/threads in fit variants or they will not be picked. -ot/-cmoe override is kept.",
        "source": "https://github.com/ggml-org/llama.cpp/blob/master/docs/moe-cache.md",
    },
    "moss_b2_loader": {
        "civitai_model": 3090050,
        "version": 3526870,
        "files": [
            {
                "file_id": 3446864,
                "name": "Qwen3.5-2B-Uncensored-MOSS-TE-int-quality.safetensors",
                "dest": r"C:\AI\models\comfyui\text_encoders\Qwen3.5-2B-Uncensored-MOSS-TE-int-quality.safetensors",
            },
            {
                "file_id": 3447752,
                "name": "ComfyUI-MOSS-Qwen35-2B-v1.2.zip",
                "dest": r"C:\AI\qwen4-stack\ComfyUI-MOSS-Qwen35-2B-v1.2.zip",
            },
        ],
        "node": "Load MOSS Qwen3.5-2B Text Encoder (B2 Bridge)",
        "clip_name": "Qwen3.5-2B-Uncensored-MOSS-TE-int-quality.safetensors",
        "bridge_name": "embedded (встроен в файл)",
        "source": "https://civitai.com/models/3090050/moss-image-qwen35-2b-uncensored-text-encoder-comfyui-b2-bridge-loader-8gb-vram",
    },
    "lustify_size_explanation": {
        "manufacturer": "Turbo Q4 GGUF, listed 8.31 GB; GGUF Q4_0-style packing, no correction LoRA, no INT8 edge blocks",
        "ours_mixed_8_58gb": "INT8 blocks 0/1/26/27 + INT8 txtfusion + INT4 middle + BF16 sensitive tensors + scales/metadata + correction LoRA rank 64",
        "ours_under8": "INT8 only attention of blocks 0/27 + INT4 elsewhere incl. txtfusion/MLP + BF16 sensitive + correction LoRA rank 32",
        "compression": "ZIP/AmaFloat shrink disk/archive; ComfyUI VRAM only shrinks with runtime-supported quantization/compressed runtime, not after restoring Safetensors",
    },
}


def download_civitai(file_id: int, dest: pathlib.Path) -> None:
    token = TOKEN_FILE.read_text(encoding="utf-8").strip()
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists() and dest.stat().st_size > 0:
        print(f"skip existing {dest} ({dest.stat().st_size} bytes)")
        return
    part = dest.with_suffix(dest.suffix + ".part")
    print(f"download {dest.name} -> {dest}")
    last = None
    for host in ("civitai.red", "civitai.com"):
        url = f"https://{host}/api/download/models/3526870?fileId={file_id}"
        req = urllib.request.Request(
            url,
            headers={
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/131.0 Safari/537.36",
                "Accept": "*/*",
                "Authorization": "Bearer " + token,
            },
        )
        try:
            with public_open(req, timeout=120) as r, open(part, "wb") as f:
                shutil.copyfileobj(r, f, length=1024 * 1024)
            break
        except Exception as e:
            last = e
            print(f"{host} failed: {type(e).__name__} {getattr(e, 'code', '')}")
    else:
        raise SystemExit(f"download failed both hosts: {last}")
    part.replace(dest)
    print(f"done {dest} ({dest.stat().st_size} bytes)")


def install_moss_zip() -> None:
    zpath = ROOT / "ComfyUI-MOSS-Qwen35-2B-v1.2.zip"
    if not zpath.exists():
        print(f"missing {zpath}; run --download-moss first")
        return
    with zipfile.ZipFile(zpath) as zf:
        names = zf.namelist()
        print("zip entries:", names)
        zf.extractall(COMFY / "custom_nodes")
    print(
        f"extracted to {COMFY / 'custom_nodes'}; restart ComfyUI only when GPU lock/quantization allows"
    )


def hf_download(repo: str, local_dir: pathlib.Path, patterns: list[str]) -> None:
    local_dir.mkdir(parents=True, exist_ok=True)
    cmd = [
        sys.executable,
        "-m",
        "huggingface_hub.cli.hf",
        "download",
        repo,
        "--local-dir",
        str(local_dir),
    ]
    for pattern in patterns:
        cmd += ["--include", pattern]
    print("run:", " ".join(cmd))
    subprocess.run(cmd, check=True)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--download-moss", action="store_true")
    ap.add_argument("--install-moss", action="store_true")
    ap.add_argument("--download-skydive", action="store_true")
    ap.add_argument("--download-amafloat-flux2", action="store_true")
    ap.add_argument("--write-presets", action="store_true")
    args = ap.parse_args()

    print(json.dumps(PRESETS, indent=2, ensure_ascii=False))
    print("\nLocal checks (no GPU start):")
    for p in [COMFY_PY, LLAMA, LLAMA_BENCH, MODELS_INI, MODELS_LU_INI, TOKEN_FILE]:
        print(p, "exists" if p.exists() else "MISSING")
    print(
        "hf CLI:",
        shutil.which("hf") or "not on PATH; use python -m huggingface_hub.cli.hf",
    )

    if args.write_presets:
        out = ROOT / "feed-presets-2026-12-22.json"
        out.write_text(
            json.dumps(PRESETS, indent=2, ensure_ascii=False), encoding="utf-8"
        )
        print("wrote", out)
    if args.download_moss:
        for item in PRESETS["moss_b2_loader"]["files"]:
            download_civitai(item["file_id"], pathlib.Path(item["dest"]))
    if args.install_moss:
        install_moss_zip()
    if args.download_skydive:
        hf_download(
            "zachreichert2000/Open-Skydive-Reflex-4B-v5.0-GGUF",
            pathlib.Path(r"C:\AI\models\vision\Open-Skydive-Reflex-4B-v5.0-GGUF"),
            ["*Q4_K_M*.gguf", "*mmproj*.gguf", "README.md", "config*.json"],
        )
    if args.download_amafloat_flux2:
        hf_download(
            "AmaLS367/FLUX.2-klein-4B-AmaFloat",
            pathlib.Path(r"C:\AI\models\archive\FLUX.2-klein-4B-AmaFloat"),
            ["*"],
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
