"""Image model catalog. Read headers and sidecars only, never deserialize weights."""

import json
import re
from pathlib import Path

TURBO = "chatrlabs-omni-turbo-v0.2-4step-fp32.safetensors"
BANDING = "moss_image_sft_banding_fix_L37-41_bf16.safetensors"
MUSCALER = "4xMuScaler_RealPLKSR.safetensors"
BASES = {
    "krea2-turbo": ("Krea2", "moodyAmateurMixKrea2_4RawStudioShot_int4.safetensors"),
    "moss-turbo": ("MOSS", "Jib_Mix_Moss_V4_E_00001-int8_convrot.safetensors"),
    "krea2-muse": (
        "Krea2",
        "Muse By Stable Yogi Krea2 V4.0 Extended CIV NVFP4 C86.safetensors",
    ),
    "krea2-krome": ("Krea2", "KromeRealism-v3-nvfp4.safetensors"),
    "krea2-redmix": ("Krea2", "Krea2RedMix3.0-ComfyUI-nvfp4.safetensors"),
    "krea2-18": ("Krea2", "Krea2Turbo18plusv4-NVFP4.safetensors"),
    "krea2-18-q2": ("Krea2", "Krea2Turbo18plusv4-q2_k.gguf"),
    "lustify-q2k": ("Krea2", "lustify-v10-krea-turbo-Q2_K.gguf"),
    "moss-juggernaut": ("MOSS", "juggernaut_moss_turbo_v1_nvfp4.safetensors"),
    "moss-gonza": ("MOSS", "gonzaLomoMoss_v20_flex_int8_convrot.safetensors"),
    "moss-yogi": (
        "MOSS",
        "Realism By Stable Yogi Moss V2.5 Extended INT8-ConvRot C97.safetensors",
    ),
    "moss-rawlight": ("MOSS", "rawlight_moss_v2.0_int4.safetensors"),
    "moss-dirty": ("MOSS", "Dirty-MossV3-CONVROT8.safetensors"),
    "moss-fantasy": ("MOSS", "MOSS_Porn Fantasy_v1_int8_convrot.safetensors"),
    "moss-v0": ("MOSS", "moss_v0_nsfw_fp8.safetensors"),
    "moss-sft": ("MOSS", "moss_image_sft_int4_convrot.safetensors"),
    "moss-snofs-sft": ("MOSS", "snofsMossV1_1a_SFT_int8_convrot.safetensors"),
    "qwen-image-2.1": ("Qwen 2.1", "qwen-image-2.1-step90000-NVFP4-comfy.safetensors"),
    "qwen-2.1-omni": ("Qwen 2.1", "qwen-image-2.1-step90000-NVFP4-comfy.safetensors"),
    "noctq-v4": ("Qwen 2.1", "NoctQ_V4_int8_convrot.safetensors"),
    "flux3-klein": ("Flux3", "flux3_image_klein_sd_int8_convrot.safetensors"),
    "sdxl-mop": ("SDXL", "mopMixtureOfPerverts_instaV10DMD.safetensors"),
    "sdxl-xxxray": ("SDXL", "xxxray.safetensors"),
    "sdxl-dirty": ("SDXL", "DirtyRealism-Uncensored-DMD.safetensors"),
    "z-image-turbo": ("ZImage", "z-image-turbo-Q8_0.gguf"),
    "flux1-xplus": ("Flux1", "XPlus_MIX_3_Dark_Q4_K_S.gguf"),
    "sd15": ("SD1.5", "v1-5-pruned-emaonly-fp16.safetensors"),
}
# Parameters from suite-core, lora-bench and the per-checkpoint Muse notes.
CUSTOM = {
    "sdxl-xxxray": (24, 4.2, "dpmpp_2m_sde", "karras"),
    "lustify-q2k": (8, 1, "euler_ancestral", "beta"),
    "sdxl-dirty": (4, 1, "lcm", "karras"),
    "sdxl-mop": (6, 1, "lcm", "karras"),
    "noctq-v4": (25, 3, "euler", "simple"),
    "qwen-image-2.1": (35, 4, "euler", "simple"),
    "qwen-2.1-omni": (4, 1, "euler", "simple"),
    "flux3-klein": (16, 1, "euler", "simple"),
    "moss-sft": (50, 3, "euler", "simple"),
    "moss-snofs-sft": (50, 3, "euler", "simple"),
    "sd15": (20, 7, "euler", "normal"),
    "flux1-xplus": (20, 1, "euler", "simple"),
    "z-image-turbo": (8, 1, "euler", "simple"),
}
PRIVATE = {
    "sdxl-xxxray",
    "krea2-18",
    "krea2-18-q2",
    "lustify-q2k",
    "moss-fantasy",
    "moss-v0",
    "sdxl-mop",
}
# Restrict optional passes to compatible, configured image families.
REFINE = {"Krea2", "MOSS", "SDXL", "Qwen 2.1"}
ALIASES = [
    ("krea2", "Krea2"),
    ("moss", "MOSS"),
    ("sdxl", "SDXL"),
    ("stablediffusionxl", "SDXL"),
    ("minimaxh3", "MiniMax H3"),
    ("zimage", "ZImage"),
    ("qwen21", "Qwen 2.1"),
    ("qwenimage2", "Qwen 2"),
    ("qwen2", "Qwen 2"),
    ("qwen", "Qwen"),
    ("flux1", "Flux1"),
    ("flux2", "Flux2"),
    ("chroma", "Chroma"),
    ("wan", "Wan"),
    ("ltx", "LTX"),
    ("stablediffusionv1", "SD1.5"),
]


def family(label):
    key = re.sub("[^a-z0-9]", "", str(label).lower())
    return next((f for stem, f in ALIASES if key.startswith(stem)), "")


def header(path):
    with path.open("rb") as handle:
        n = int.from_bytes(handle.read(8), "little")
        if not 2 < n < 80_000_000:
            raise ValueError("invalid header size")
        obj = json.loads(handle.read(n))
    meta = obj.pop("__metadata__", {})
    if max(t["data_offsets"][1] for t in obj.values()) + 8 + n != path.stat().st_size:
        raise ValueError("file size mismatch")
    return obj, meta


def adapter(path, hints, excluded):
    row = {
        "file": path.name,
        "family": "Unresolved",
        "source": "",
        "reason": "",
        "tags": [],
        "trigger": [],
        "strength": 0.65,
        "stage": 1,
        "role": "LoRA",
    }
    try:
        data, meta = header(path)
        sidecar = Path(str(path) + ".metadata.json")
        if not sidecar.is_file():
            sidecar = path.with_suffix(".metadata.json")
        side = json.loads(sidecar.read_text("utf-8-sig")) if sidecar.exists() else {}
        hint = hints.get(path.name, {})
        arch = meta.get("modelspec.architecture") or meta.get(
            "ss_base_model_version", ""
        )
        a = family(arch) or family(meta.get("ss_base_model_version"))
        b = family(side.get("base_model"))
        row.update(
            source=arch or side.get("base_model", ""),
            tags=hint.get("tags", []),
            strength=hint.get("strength", 0.65),
            stage=hint.get("stage", 1),
            title=side.get("model_name") or path.stem,
            evidence=hint.get("evidence", 0.5),
        )
        trigger = side.get("trigger_words") or []
        row["trigger"] = [
            v.strip()
            for v in (trigger if isinstance(trigger, list) else str(trigger).split(","))
            if isinstance(v, str) and v.strip()
        ]
        if str(side.get("base_model", "")).lower().startswith("pony"):
            row["reason"] = "Pony training. No matching Pony profile registered"
        if str(side.get("civitai_model_id")) in {str(x) for x in excluded}:
            row["reason"] = "Excluded by local model ID policy"
        if a and b and a != b and {a, b} != {"Qwen 2", "Qwen 2.1"}:
            row["reason"] = "Header conflicts with model card"
        fam = b or a
        if path.name == TURBO:
            fam = "Qwen 2.1"
            row.update(role="Required accelerator", strength=1, source="image-bench-v4")
        if path.name == BANDING:
            fam = "MOSS"
            row.update(
                role="SFT banding fix", strength=1, source="SFT difference weights"
            )
        if (
            fam
            and fam.startswith("Qwen")
            or path.name
            in ("Q2.1_id_lora.safetensors", "Q2.1_Quality_lora.safetensors")
        ):
            widths = {
                t["shape"][-1]
                for k, t in data.items()
                if "attn.to_k.lora" in k and ("down" in k or "_A" in k)
            }
            if widths == {4096} and (
                fam == "Qwen 2.1" or "2.1" in path.name or "2-1" in path.name
            ):
                fam = "Qwen 2.1"
                row["source"] += " · 4096"
            elif fam == "Qwen 2.1" and widths and widths != {4096}:
                row["reason"] = "Wrong projection width"
        if (
            not fam
            and meta.get("ss_sd_model_name") == "v1-5-pruned-emaonly.ckpt"
            and any(
                "attn2_to_k.lora_down" in k and t["shape"][-1] == 768
                for k, t in data.items()
            )
        ):
            fam = "SD1.5"
            row.update(source=meta["ss_sd_model_name"] + " · 768", role="LoCon")
        if (
            not fam
            and any("blocks.0.attn.out_proj.lora" in k for k in data)
            and "minimax" in path.name.lower()
        ):
            fam = "MiniMax H3"
        if (
            not fam
            and "lora_unet_double_blocks_0_img_attn_proj.alpha" in data
            and any("double_blocks_18_" in k for k in data)
        ):
            fam = "Flux1"
            row["source"] = "19 double blocks"
        if not any(re.search(r"lora[._]|lokr_|hada_|\.diff$", k, re.I) for k in data):
            row["reason"] = "No supported adapter keys"
        if not fam:
            row["reason"] = "Family not verified"
        if hint and hint["family"] != fam:
            row["correction"] = hint["family"] + " → " + str(fam)
        row["family"] = fam or "Unresolved"
        if re.search("detail|enhanc|lighting|skin|realism|photoreal", path.name, re.I):
            row["role"] = "Enhancer"
        if "inpainting" in path.name.lower():
            row["role"] = "Inpaint only"
    except Exception as exc:
        row["reason"] = f"Header check failed ({type(exc).__name__})"
    return row


class Catalog:
    def __init__(self, ui):
        self.ui = ui
        self.root = ui._MODEL_ROOTS[0]
        core = ui.MODULES["suite-core"]
        hints = {m["file"]: m for m in core.MODULE_CATALOG}
        self.rows = {
            p.name: adapter(p, hints, ui.PAID_CIVITAI_EXCLUDED)
            for p in sorted((self.root / "loras").glob("*.safetensors"))
        }
        template = dict(ui._IMAGE_PROFILES)
        self.models = {}
        self.missing = {}
        templates = {
            "MOSS": "moss-turbo",
            "Krea2": "krea2-turbo",
            "SDXL": "sdxl-mop",
            "Flux3": "flux3-klein",
            "Qwen 2.1": "qwen-image-2.1",
            "SD1.5": "sdxl-mop",
        }
        for key, (fam, file) in BASES.items():
            cfg = dict(template.get(templates.get(fam), {}))
            if fam in ("Flux1", "ZImage"):
                cfg.update(
                    clip_type="flux" if fam == "Flux1" else "lumina2",
                    encoder="clip_l.safetensors"
                    if fam == "Flux1"
                    else "qwen3-4b-heretic_fp8_e4m3fn.safetensors",
                    vae="ae.safetensors",
                    latent="EmptyLatentImage",
                    eta8=100,
                )
                if fam == "Flux1":
                    cfg["encoder2"] = "t5xxl_fp8_e4m3fn.safetensors"
            if key == "krea2-turbo":
                cfg["trigger"] = "MoodyStudioPhotography"
            elif "trigger" in cfg:
                del cfg["trigger"]
            cfg["checkpoint" if "checkpoint" in cfg else "unet"] = file
            steps, scale, sampler, scheduler = CUSTOM.get(key, (8, 1, "euler", "beta"))
            cfg.update(
                family=fam, steps=steps, cfg=scale, sampler=sampler, scheduler=scheduler
            )
            pairs = (
                [("checkpoints", file)]
                if "checkpoint" in cfg
                else [
                    ("unet" if fam == "ZImage" else "diffusion_models", file),
                    ("text_encoders", cfg["encoder"]),
                    ("vae", cfg["vae"]),
                ]
            )
            if cfg.get("encoder2"):
                pairs.append(("text_encoders", cfg["encoder2"]))
            if key == "qwen-2.1-omni":
                pairs.append(("loras", TURBO))
            absent = ui._missing_files(pairs)
            if absent:
                self.missing[key] = absent
                continue
            self.models[key] = cfg
        ui._IMAGE_PROFILES.clear()
        ui._IMAGE_PROFILES.update(self.models)

    def names(self, adult=True):
        return [k for k in self.models if adult or k not in PRIVATE]

    def allowed(self, base, mode="generate"):
        if base not in self.models:
            return []
        return [
            k
            for k, v in self.rows.items()
            if not v["reason"]
            and v["family"] == self.models[base]["family"]
            and (k != TURBO or base == "qwen-2.1-omni")
            and (k != BANDING or base == "moss-sft")
            and (v["role"] != "Inpaint only" or mode == "inpaint")
        ]

    def validate(self, base, raw, mode="generate"):
        if base not in self.models:
            raise ValueError("Choose an installed base model")
        result = []
        allowed = set(self.allowed(base, mode))
        if base == "qwen-2.1-omni":
            result.append((TURBO, 1.0))
        for name, strength in self.ui._parse_loras(raw):
            if name not in allowed:
                raise ValueError(f"{name} is not verified for {base} / {mode}.")
            if name not in {k for k, _ in result}:
                result.append((name, strength))
        return result

    def report(self):
        return {
            "profiles": self.models,
            "missing": self.missing,
            "adapters": [
                {**row, "compatible": [b for b in self.models if f in self.allowed(b)]}
                for f, row in self.rows.items()
            ],
        }
