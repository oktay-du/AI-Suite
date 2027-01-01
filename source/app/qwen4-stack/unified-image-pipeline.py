"""Unified AI Suite image generation + enhancement + feedback learning pipeline.

One program flow, in this exact order:

  1. AI prompt builder   tags/character/body/location/lighting -> ordered prompt
  2. native generation   ComfyUI, seed 42, 1024x1536
  3. anatomy/hand fix    diffusion fix/inpaint, same size
  4. MuScaler            1024x1536 -> 1536x2304
  5. tile refine         diffusion tile denoise, same size
  6. Blueforcer DLSS5    1.5x -> 2304x3456
  7. downsample 1        -> 1536x2304
  8. UpscaleImage 2x     Ultra HD Deep RRDB -> 3072x4608
  9. downsample 2        -> 2048x3072
 10. HECer DLSS          depth-guided 2x -> 4096x6144
 11. downsample 3        -> 2048x3072
 12. RePixel             fine-detail 1x + face restoration + compression repair
 13. final feedback      good/bad + text -> learning bundle

Pipeline bench: every valid ablation combination of the optional stages is
generated (see generate_ablation_combinations), always with seed 42, the same
prompt and the same base config, so combinations differ only in which stages
run. Each combination carries its stage list with propagated resolutions, an
ETA estimate, a scoring slot and a learning-bundle slot. This module only
plans, scores and bundles; it never runs a GPU job itself. Execution happens
through the Suite/ComfyUI bridge and only while the GPU lock is free.
"""

from __future__ import annotations

import argparse
import hashlib
import itertools
import json
import shutil
import statistics
import subprocess
import sys
import time
import zipfile
from dataclasses import asdict, dataclass, field
from pathlib import Path

STACK = Path(r"C:\AI\qwen4-stack")
COMFY = Path(str(Path.home()) + "\\ComfyUI-Installs\\Default\\ComfyUI")
CUSTOM_NODES = COMFY / "custom_nodes"
GPU_LOCK = STACK / "gpu-lock.json"
RUN_ROOT = STACK / "image-runs"
BENCH_ROOT = STACK / "image-benches"
PRESET_STORE = STACK / "image-presets-versioned.json"
FEEDBACK_LOG = STACK / "image-feedback.jsonl"
REPOS = {
    "ComfyUI-DLSS5-Enhancer": "https://github.com/Blueforcer/ComfyUI-DLSS5-Enhancer.git",
    "ComfyUI-DLSS5": "https://github.com/HECer/ComfyUI-DLSS5.git",
    "re-pixel": "https://github.com/juansebsol/re-pixel",
}

SEED = 42
NATIVE_SIZE = (1024, 1536)


# --------------------------------------------------------------------------- #
# Stage catalogue
# --------------------------------------------------------------------------- #
@dataclass
class Stage:
    name: str
    input_size: str
    output_size: str
    tool: str
    config: dict = field(default_factory=dict)
    image: str = ""
    seconds: float | None = None
    notes: str = ""
    enabled: bool = True
    eta_seconds: float = 0.0


# Optional ablation toggles, in pipeline order. The three downsamples are not
# toggles of their own: each is coupled to the upscale before it (an upscale
# without its downsample would change the final resolution and break
# comparability), so toggling the upscale toggles its downsample with it.
# RePixel face restoration / denoise only exist inside the RePixel stage.
OPTIONAL_TOGGLES = [
    ("anatomy_hand_fix", "A"),
    ("muscaler", "M"),
    ("tile_refine", "T"),
    ("blueforcer_dlss5_1_5x", "B"),
    ("upscaleimage_ultra_hd_2x", "U"),
    ("hecer_dlss_depth_2x", "H"),
    ("repixel_fine_detail_1x", "R"),
    ("repixel_face_restoration", "F"),
    ("repixel_denoise", "D"),
]
TOGGLE_NAMES = [name for name, _ in OPTIONAL_TOGGLES]
TOGGLE_CODES = dict(OPTIONAL_TOGGLES)
DEPENDENT_TOGGLES = {  # toggle -> toggle that must also be on
    "repixel_face_restoration": "repixel_fine_detail_1x",
    "repixel_denoise": "repixel_fine_detail_1x",
}

STAGE_TOOLS = {
    "ai_prompt_builder": "local AI prompt builder before generation (small iGPU chat, no CUDA)",
    "native_generation": "ComfyUI KSampler, base/LoRA chain from preset, seed 42",
    "anatomy_hand_fix": "diffusion fix/inpaint on detected anatomy/hand regions",
    "muscaler": "4xMuScaler_RealPLKSR, effective 1.5x to 1536x2304",
    "tile_refine": "diffusion tile denoise 0.20-0.25, anchor+delta prompt",
    "blueforcer_dlss5_1_5x": "Blueforcer ComfyUI-DLSS5-Enhancer, DLSS Quality 1.5x",
    "downsample_1": "gamma-correct Lanczos3/mipmap back to pre-Blueforcer size",
    "upscaleimage_ultra_hd_2x": "UpscaleImage Ultra HD Deep RRDB 2x, local",
    "downsample_2": "gamma-correct Lanczos3/mipmap to 4/3 of pre-UpscaleImage size",
    "hecer_dlss_depth_2x": "HECer ComfyUI-DLSS5, depth-guided DLSS 2x",
    "downsample_3": "gamma-correct Lanczos3/mipmap back to pre-HECer size",
    "repixel_fine_detail_1x": "RePixel (repixel-cli) fine-detail 1x, same resolution",
    "final_feedback": "good/bad + text + learning bundle",
}

STAGE_DEFAULT_CONFIG = {
    "ai_prompt_builder": {
        "word_budget_short": 90,
        "word_budget_full": 170,
        "llm_rewrite": "grammar only, must-keep tags preserved",
    },
    "native_generation": {
        "seed": SEED,
        "steps": "from base preset",
        "cfg": "from base preset",
        "sampler": "from base preset",
        "scheduler": "from base preset",
    },
    "anatomy_hand_fix": {
        "denoise": 0.35,
        "regions": ["hands", "anatomy"],
        "seed": SEED,
    },
    "muscaler": {"model": "4xMuScaler_RealPLKSR", "effective_scale": 1.5},
    "tile_refine": {"denoise": 0.22, "tile": 1024, "overlap": 128, "seed": SEED},
    "blueforcer_dlss5_1_5x": {"scale": 1.5, "mode": "Quality"},
    "downsample_1": {"filter": "Lanczos3", "gamma_correct": True},
    "upscaleimage_ultra_hd_2x": {"scale": 2.0, "model": "Ultra HD Deep RRDB"},
    "downsample_2": {
        "filter": "Lanczos3",
        "gamma_correct": True,
        "target_ratio_of_input_stage": 4 / 3,
    },
    "hecer_dlss_depth_2x": {"scale": 2.0, "depth_guided": True},
    "downsample_3": {"filter": "Lanczos3", "gamma_correct": True},
    "repixel_fine_detail_1x": {
        "scale": 1.0,
        "mode": "fine-detail",
        "face_restoration": True,
        "denoise": "off",
        "compression_repair": 50,
        "face_strength": 80,
        "creativity": 4,
        "sharpen": 0,
    },
    "final_feedback": {"rating": "good|bad", "learning_bundle": True},
}

# Planning estimates only, seconds per stage on the RTX 4060 Laptop. Generation
# depends on the base (measured 2026-12-22: MOSS ~16-24 s, Moody ~30 s, other
# Krea ~58-60 s, SDXL mop/DirtyRealism ~10 s), so it is overridable per bench
# via config["generation_eta_seconds"] / config["eta_seconds"][stage]. Real
# stage timings recorded during a bench recalibrate these (calibrate_eta).
DEFAULT_ETA_SECONDS = {
    "ai_prompt_builder": 2.0,
    "native_generation": 35.0,
    "anatomy_hand_fix": 20.0,
    "muscaler": 5.0,
    "tile_refine": 25.0,
    "blueforcer_dlss5_1_5x": 8.0,
    "downsample_1": 1.0,
    "upscaleimage_ultra_hd_2x": 15.0,
    "downsample_2": 1.0,
    "hecer_dlss_depth_2x": 10.0,
    "downsample_3": 1.0,
    "repixel_fine_detail_1x": 900.0,
    "repixel_face_restoration": 4.0,  # add-on inside the RePixel stage
    "repixel_denoise": 2.0,  # add-on inside the RePixel stage
    "final_feedback": 0.0,
}


def _fmt(size: tuple[int, int]) -> str:
    return f"{size[0]}x{size[1]}"


def _scale(size: tuple[int, int], factor: float) -> tuple[int, int]:
    return tuple(max(2, round(v * factor / 2) * 2) for v in size)  # even pixels


def eta_for(stage: str, config: dict | None = None) -> float:
    config = config or {}
    overrides = config.get("eta_seconds") or {}
    if stage in overrides:
        return float(overrides[stage])
    if stage == "native_generation" and "generation_eta_seconds" in config:
        return float(config["generation_eta_seconds"])
    return DEFAULT_ETA_SECONDS[stage]


def build_stage_plan(
    enabled: set[str] | None = None, config: dict | None = None
) -> list[dict]:
    """Ordered stage list for one combination, resolutions propagated.

    enabled=None means the full pipeline. Disabled optional stages are omitted
    entirely; every later stage then works on whatever size the previous
    enabled stage produced, and each downsample returns to the size before
    its upscale (downsample_2 to 4/3 of it, as in the full pipeline).
    """
    config = config or {}
    enabled = set(TOGGLE_NAMES) if enabled is None else set(enabled)
    if "hecer_dlss_depth_1_5x" in enabled:
        enabled.remove("hecer_dlss_depth_1_5x")
        enabled.add("hecer_dlss_depth_2x")
    for toggle, needs in DEPENDENT_TOGGLES.items():
        if toggle in enabled and needs not in enabled:
            raise ValueError(f"{toggle} requires {needs}")
    stages: list[dict] = []

    def add(
        name: str,
        in_size,
        out_size,
        extra_config: dict | None = None,
        eta: float | None = None,
    ) -> None:
        cfg = dict(STAGE_DEFAULT_CONFIG[name])
        cfg.update((config.get("stage_config") or {}).get(name, {}))
        if extra_config:
            cfg.update(extra_config)
        stages.append(
            asdict(
                Stage(
                    name=name,
                    input_size=in_size if isinstance(in_size, str) else _fmt(in_size),
                    output_size=out_size
                    if isinstance(out_size, str)
                    else _fmt(out_size),
                    tool=STAGE_TOOLS[name],
                    config=cfg,
                    eta_seconds=eta_for(name, config) if eta is None else eta,
                )
            )
        )

    size = tuple(config.get("native_size", NATIVE_SIZE))
    add(
        "ai_prompt_builder",
        "tags/character/body/location/lighting/feedback strategy",
        "ordered prompt + stage prompts",
    )
    add("native_generation", "prompt", size)
    if "anatomy_hand_fix" in enabled:
        add("anatomy_hand_fix", size, size)
    if "muscaler" in enabled:
        add("muscaler", size, _scale(size, 1.5))
        size = _scale(size, 1.5)
    if "tile_refine" in enabled:
        add("tile_refine", size, size)
    if "blueforcer_dlss5_1_5x" in enabled:
        up = _scale(size, 1.5)
        add("blueforcer_dlss5_1_5x", size, up)
        add("downsample_1", up, size)
    if "upscaleimage_ultra_hd_2x" in enabled:
        up = _scale(size, 2.0)
        target = _scale(size, 4 / 3)
        add("upscaleimage_ultra_hd_2x", size, up)
        add("downsample_2", up, target)
        size = target
    if "hecer_dlss_depth_2x" in enabled:
        up = _scale(size, 2.0)
        add("hecer_dlss_depth_2x", size, up, {"scale": 2.0})
        add("downsample_3", up, size)
    if "repixel_fine_detail_1x" in enabled:
        face = "repixel_face_restoration" in enabled
        denoise = "repixel_denoise" in enabled
        eta = (
            eta_for("repixel_fine_detail_1x", config)
            + (eta_for("repixel_face_restoration", config) if face else 0.0)
            + (eta_for("repixel_denoise", config) if denoise else 0.0)
        )
        add(
            "repixel_fine_detail_1x",
            size,
            size,
            {
                "face_restoration": face,
                "denoise": "off",
                "requested_denoise": "light" if denoise else "off",
            },
            eta=eta,
        )
    add("final_feedback", size, size)
    return stages


# Full pipeline, for reference/back-compat. Per-combination plans come from
# build_stage_plan(); do not mutate this list.
PIPELINE = [
    Stage(
        s["name"],
        s["input_size"],
        s["output_size"],
        s["tool"],
        s["config"],
        eta_seconds=s["eta_seconds"],
    )
    for s in build_stage_plan()
]


# --------------------------------------------------------------------------- #
# AI prompt builder (deterministic, no GPU; the small iGPU chat may rewrite
# grammar afterwards, must-keep tags preserved - that call lives in the Suite)
# --------------------------------------------------------------------------- #
PROMPT_SECTIONS = [  # ordered scene prompt, not tag soup; quality last
    "subject",
    "body",
    "hair",
    "clothing",
    "pose_action",
    "anatomy_state",
    "object",
    "scene",
    "lighting_camera",
    "quality",
]


def _dedupe(parts: list[str]) -> list[str]:
    seen, out = set(), []
    for part in parts:
        key = " ".join(str(part).lower().split()).strip(" ,.")
        if key and key not in seen:
            seen.add(key)
            out.append(str(part).strip(" ,"))
    return out


def build_ai_prompt(spec: dict | None = None, tags: list[str] | None = None) -> dict:
    """Build the ordered generation prompt plus per-stage prompts.

    spec keys (all optional, str or list[str]): the PROMPT_SECTIONS names,
    character, character_trigger, location, lighting, must_keep, negative,
    feedback_strategy. Bare tags are appended to their section if given as
    "section:value", otherwise to pose_action's section neighbour "scene"
    is wrong for a tag - unsectioned tags go last before quality so nothing
    the user checked is silently dropped.
    """
    spec = dict(spec or {})
    sections: dict[str, list[str]] = {name: [] for name in PROMPT_SECTIONS}

    def put(section: str, value) -> None:
        if value is None:
            return
        for item in value if isinstance(value, (list, tuple)) else [value]:
            if str(item).strip():
                sections[section].append(str(item).strip())

    put("subject", spec.get("character_trigger") or spec.get("character"))
    put("subject", spec.get("subject"))
    put("body", spec.get("body"))
    put("hair", spec.get("hair"))
    put("clothing", spec.get("clothing"))
    put("pose_action", spec.get("pose_action") or spec.get("pose"))
    put("anatomy_state", spec.get("anatomy_state"))
    put("object", spec.get("object"))
    put("scene", spec.get("scene") or spec.get("location"))
    put("lighting_camera", spec.get("lighting_camera") or spec.get("lighting"))
    put("quality", spec.get("quality") or "high detail, sharp focus")
    unsectioned = []
    for tag in list(tags or []) + list(spec.get("tags") or []):
        if ":" in str(tag) and str(tag).split(":", 1)[0] in sections:
            section, value = str(tag).split(":", 1)
            put(section, value)
        else:
            unsectioned.append(str(tag))
    sections = {name: _dedupe(parts) for name, parts in sections.items()}
    must_keep = _dedupe([str(t) for t in spec.get("must_keep") or []])
    ordered = [part for name in PROMPT_SECTIONS for part in sections[name]]
    full = (
        ", ".join(
            _dedupe(
                ordered[: -len(sections["quality"])] + unsectioned + sections["quality"]
            )
        )
        if sections["quality"]
        else ", ".join(_dedupe(ordered + unsectioned))
    )
    for tag in must_keep:  # must-keep is never dropped, even if unsectioned
        if tag.lower() not in full.lower():
            full = f"{full}, {tag}" if full else tag
    words = full.split()
    short = " ".join(words[:90])
    anchor = ", ".join(
        _dedupe(
            sections["subject"]
            + sections["body"]
            + sections["hair"]
            + sections["clothing"]
        )
    )
    return {
        "prompt": full,
        "prompt_short": short,
        "word_count": len(words),
        "word_budget": {"short": 90, "full": 170},
        "over_budget": len(words) > 170,
        "negative_prompt": ", ".join(
            _dedupe(
                [str(t) for t in spec.get("negative") or []]
                + [
                    "deformed hands",
                    "extra fingers",
                    "missing fingers",
                    "distorted anatomy",
                    "blurry",
                    "watermark",
                ]
            )
        ),
        "sections": sections,
        "unsectioned_tags": _dedupe(unsectioned),
        "must_keep": must_keep,
        "feedback_strategy": spec.get("feedback_strategy", ""),
        "stage_prompts": {
            # Stage 1 gets the full prompt; refine stages get anchor+delta
            # only, never the full prompt repeated.
            "native_generation": full,
            "anatomy_hand_fix": {
                "anchor": anchor,
                "delta": "correct hands and anatomy, natural fingers",
                "preserve": "identity, pose, clothing, scene, lighting",
            },
            "tile_refine": {
                "anchor": anchor,
                "delta": "refine skin and fine detail tile by tile",
                "preserve": "identity, pose, anatomy, scene, lighting",
            },
            "repixel_fine_detail_1x": {
                "anchor": anchor,
                "delta": "restore fine detail and face, light denoise",
                "preserve": "identity, anatomy, colours, composition",
            },
        },
        "llm_rewrite": "optional, grammar only, must-keep tags preserved (Suite/iGPU chat)",
    }


# --------------------------------------------------------------------------- #
# Ablation combinations: ALL of them
# --------------------------------------------------------------------------- #
def combination_id(enabled: set[str]) -> str:
    """Stable readable id, e.g. full pipeline = AMTBUHRFD, bare = BASE."""
    code = "".join(TOGGLE_CODES[name] for name in TOGGLE_NAMES if name in enabled)
    return code or "BASE"


def is_valid_combination(enabled: set[str]) -> bool:
    return all(
        needs in enabled
        for toggle, needs in DEPENDENT_TOGGLES.items()
        if toggle in enabled
    )


def generate_ablation_combinations(config: dict | None = None) -> list[dict]:
    """Every valid combination of the optional stages.

    9 toggles = 512 raw subsets; face restoration and denoise only exist
    inside RePixel, so subsets with F/D but no R collapse away, leaving
    2^6 * (1 + 2^2) = 320 valid combinations. Mandatory in every one: AI
    prompt builder, native generation (seed 42), final feedback/learning
    bundle. Execution order: full pipeline first (the baseline), then by
    number of omitted stages ascending (leave-one-out, leave-two-out, ...),
    cheapest first inside each depth - stopping early still leaves the most
    informative comparisons done.
    """
    config = config or {}
    if int(config.get("seed", SEED)) != SEED:
        raise ValueError(
            f"pipeline bench is seed {SEED} only, got {config.get('seed')}"
        )
    combos = []
    for bits in itertools.product([True, False], repeat=len(TOGGLE_NAMES)):
        enabled = {name for name, on in zip(TOGGLE_NAMES, bits, strict=False) if on}
        if not is_valid_combination(enabled):
            continue
        stages = build_stage_plan(enabled, config)
        combos.append(
            {
                "combination_id": combination_id(enabled),
                "enabled": [name for name in TOGGLE_NAMES if name in enabled],
                "disabled": [name for name in TOGGLE_NAMES if name not in enabled],
                # Depth counts omitted main stages only: RePixel is one stage,
                # face restoration/denoise are its sub-options, so "no RePixel"
                # is a leave-one-out combination, not leave-three-out.
                "omitted_count": sum(
                    1
                    for name in TOGGLE_NAMES
                    if name not in DEPENDENT_TOGGLES and name not in enabled
                ),
                "omitted_suboptions": sum(
                    1 for name in DEPENDENT_TOGGLES if name not in enabled
                ),
                "is_baseline_full_pipeline": len(enabled) == len(TOGGLE_NAMES),
                "is_bare_generation": not enabled,
                "seed": SEED,
                "stages": stages,
                "stage_names": [s["name"] for s in stages],
                "final_size": stages[-1]["output_size"],
                "eta_seconds": round(sum(s["eta_seconds"] for s in stages), 1),
                "status": "pending",  # pending|running|done|scored|failed
                "stage_seconds": {},  # filled by mark_combination_result
                "scores": None,  # filled by score_combination
                "user_verdict": "",  # user judges the visual result
                "learning_bundle": "",
            }
        )
    combos.sort(
        key=lambda c: (
            c["omitted_count"],
            c["omitted_suboptions"],
            c["eta_seconds"],
            c["combination_id"],
        )
    )
    for index, combo in enumerate(combos):
        combo["execution_index"] = index
    return combos


def named_variants(combos: list[dict]) -> dict[str, str]:
    """The hand-named RePixel comparisons, mapped onto generated combinations."""
    by_id = {c["combination_id"]: c["combination_id"] for c in combos}
    wanted = {
        "full pipeline (baseline)": "AMTBUHRFD",
        "without RePixel": "AMTBUH",
        "RePixel fine-detail 1x only": "AMTBUHR",
        "RePixel + face restoration": "AMTBUHRF",
        "RePixel + face restoration + denoise": "AMTBUHRFD",
        "without UpscaleImage, with RePixel": "AMTBHRFD",
        "without HECer, with RePixel": "AMTBURFD",
        "without Blueforcer, with RePixel": "AMTUHRFD",
        "MuScaler+tile+RePixel only": "MTRFD",
        "with anatomy/hand fix + RePixel": "ARFD",
        "without anatomy/hand fix, with RePixel": "RFD",
        "bare generation, no enhancement": "BASE",
    }
    return {label: cid for label, cid in wanted.items() if cid in by_id}


# --------------------------------------------------------------------------- #
# ETA
# --------------------------------------------------------------------------- #
def format_eta(seconds: float) -> str:
    seconds = int(round(seconds))
    hours, rest = divmod(seconds, 3600)
    minutes, secs = divmod(rest, 60)
    if hours:
        return f"{hours}h {minutes:02d}m"
    if minutes:
        return f"{minutes}m {secs:02d}s"
    return f"{secs}s"


def bench_eta(combos: list[dict]) -> dict:
    """Sequential ETA (one GPU, combinations never run in parallel)."""
    total = sum(c["eta_seconds"] for c in combos)
    by_depth: dict[int, dict] = {}
    for combo in combos:
        depth = by_depth.setdefault(
            combo["omitted_count"], {"combinations": 0, "eta_seconds": 0.0}
        )
        depth["combinations"] += 1
        depth["eta_seconds"] = round(depth["eta_seconds"] + combo["eta_seconds"], 1)
    cumulative, running = {}, 0.0
    for depth in sorted(by_depth):
        running += by_depth[depth]["eta_seconds"]
        cumulative[depth] = {
            "eta_seconds": round(running, 1),
            "eta": format_eta(running),
        }
    remaining = sum(
        c["eta_seconds"] for c in combos if c.get("status") in {"pending", "running"}
    )
    return {
        "combinations": len(combos),
        "total_eta_seconds": round(total, 1),
        "total_eta": format_eta(total),
        "mean_eta_seconds": round(total / len(combos), 1) if combos else 0.0,
        "remaining_eta_seconds": round(remaining, 1),
        "remaining_eta": format_eta(remaining),
        "by_omitted_count": {
            str(k): {**v, "eta": format_eta(v["eta_seconds"])}
            for k, v in sorted(by_depth.items())
        },
        "cumulative_through_omitted_count": {str(k): v for k, v in cumulative.items()},
        "basis": "planning estimates per stage; recalibrated from recorded "
        "stage_seconds as combinations complete (calibrate_eta)",
        "parallel": False,
    }


def calibrate_eta(combos: list[dict]) -> dict:
    """Median measured seconds per stage from completed combinations."""
    measured: dict[str, list[float]] = {}
    for combo in combos:
        for stage, seconds in (combo.get("stage_seconds") or {}).items():
            if isinstance(seconds, (int, float)) and seconds > 0:
                measured.setdefault(stage, []).append(float(seconds))
    return {
        stage: {
            "samples": len(values),
            "median_seconds": round(statistics.median(values), 2),
            "planning_estimate_seconds": DEFAULT_ETA_SECONDS.get(stage),
        }
        for stage, values in sorted(measured.items())
    }


def apply_eta_calibration(combos: list[dict]) -> list[dict]:
    """Re-price pending combinations with measured medians where available."""
    calibration = calibrate_eta(combos)
    for combo in combos:
        if combo.get("status") not in {"pending", "running"}:
            continue
        total = 0.0
        for stage in combo["stages"]:
            name = stage["name"]
            if name == "repixel_fine_detail_1x" and name not in calibration:
                total += stage["eta_seconds"]  # includes F/D add-ons already
            else:
                total += calibration.get(name, {}).get(
                    "median_seconds", stage["eta_seconds"]
                )
        combo["eta_seconds"] = round(total, 1)
    return combos


# --------------------------------------------------------------------------- #
# Scoring. AI scores the dimensions; user's visual verdict stays separate
# and is never averaged away.
# --------------------------------------------------------------------------- #
SCORE_DIMENSIONS = {  # dimension: weight, weights sum to 1.0; all 0-10
    "hands": 0.18,
    "anatomy": 0.18,
    "face": 0.14,
    "identity_character": 0.12,
    "skin": 0.12,
    "detail_sharpness": 0.10,
    "prompt_adherence": 0.08,
    "artifact_freedom": 0.08,  # 10 = no artifacts (plastic skin, halos, seams)
}
assert abs(sum(SCORE_DIMENSIONS.values()) - 1.0) < 1e-9


def score_combination(scores: dict, user_verdict: str = "") -> dict:
    """Validate one combination's dimension scores and weight them."""
    missing = [d for d in SCORE_DIMENSIONS if d not in scores]
    if missing:
        raise ValueError(f"missing score dimensions: {missing}")
    clean = {}
    for dimension in SCORE_DIMENSIONS:
        value = float(scores[dimension])
        if not 0.0 <= value <= 10.0:
            raise ValueError(f"{dimension} score {value} outside 0-10")
        clean[dimension] = value
    weighted = sum(clean[d] * w for d, w in SCORE_DIMENSIONS.items())
    return {
        "dimensions": clean,
        "weights": dict(SCORE_DIMENSIONS),
        "weighted_total": round(weighted, 3),
        "user_verdict": user_verdict,
        "judging": "user judges the visual result; AI scores dimensions separately",
    }


def rank_combinations(combos: list[dict]) -> dict:
    """Rank scored combinations; delta against the full-pipeline baseline."""
    scored = [c for c in combos if c.get("scores")]
    baseline = next((c for c in scored if c["is_baseline_full_pipeline"]), None)
    baseline_total = baseline["scores"]["weighted_total"] if baseline else None
    ranked = sorted(
        scored,
        key=lambda c: (
            -c["scores"]["weighted_total"],
            c["eta_seconds"],
            c["combination_id"],
        ),
    )
    rows = []
    for rank, combo in enumerate(ranked, 1):
        total = combo["scores"]["weighted_total"]
        rows.append(
            {
                "rank": rank,
                "combination_id": combo["combination_id"],
                "enabled": combo["enabled"],
                "disabled": combo["disabled"],
                "final_size": combo["final_size"],
                "eta_seconds": combo["eta_seconds"],
                "weighted_total": total,
                "delta_vs_full_pipeline": (
                    round(total - baseline_total, 3)
                    if baseline_total is not None
                    else None
                ),
                "dimensions": combo["scores"]["dimensions"],
                "user_verdict": combo.get("user_verdict", ""),
            }
        )
    recommendation = None
    if rows and baseline_total is not None:
        best = rows[0]
        if best["combination_id"] == combination_id(set(TOGGLE_NAMES)):
            recommendation = "full pipeline stays the preset"
        elif best["delta_vs_full_pipeline"] >= 0.3:
            recommendation = (
                f"{best['combination_id']} beats the full pipeline by "
                f"{best['delta_vs_full_pipeline']} - candidate preset, "
                "promote only after repeated feedback or a second "
                "seed-42 prompt confirms it, keep rollback"
            )
        elif (
            best["delta_vs_full_pipeline"] >= -0.1
            and best["eta_seconds"] < baseline["eta_seconds"]
        ):
            recommendation = (
                f"{best['combination_id']} matches the full pipeline "
                f"({best['delta_vs_full_pipeline']}) in "
                f"{format_eta(best['eta_seconds'])} instead of "
                f"{format_eta(baseline['eta_seconds'])} - faster preset "
                "candidate, same confirmation rule"
            )
        else:
            recommendation = "no clear win over the full pipeline; keep it"
    return {
        "scored": len(rows),
        "unscored": len(combos) - len(rows),
        "baseline_combination": baseline["combination_id"] if baseline else None,
        "baseline_weighted_total": baseline_total,
        "ranking": rows,
        "recommendation": recommendation,
    }


# --------------------------------------------------------------------------- #
# Bench plan + persistence (planning/scoring/bundling only, no GPU runs here)
# --------------------------------------------------------------------------- #
def gpu_locked() -> bool:
    try:
        lock = json.loads(GPU_LOCK.read_text(encoding="utf-8"))
        return bool(lock.get("active", lock.get("locked")))
    except Exception:
        return False


def build_bench_plan(
    prompt_spec: dict | None = None,
    tags: list[str] | None = None,
    config: dict | None = None,
) -> dict:
    """Complete seed-42 ablation bench plan for one prompt/config."""
    config = dict(config or {})
    if int(config.get("seed", SEED)) != SEED:
        raise ValueError(
            f"pipeline bench is seed {SEED} only, got {config.get('seed')}"
        )
    config["seed"] = SEED
    prompt = build_ai_prompt(prompt_spec, tags)
    combos = generate_ablation_combinations(config)
    digest = hashlib.sha256(
        json.dumps(
            {"prompt": prompt["prompt"], "config": config},
            sort_keys=True,
            ensure_ascii=False,
        ).encode("utf-8")
    ).hexdigest()[:10]
    return {
        "schema": "unified-image-pipeline-bench/1",
        "bench_id": f"pipeline-bench-{digest}",
        "created_unix": time.time(),
        "seed": SEED,
        "prompt_builder": prompt,
        "config": config,
        "toggles": [
            {"name": name, "code": code, "requires": DEPENDENT_TOGGLES.get(name)}
            for name, code in OPTIONAL_TOGGLES
        ],
        "mandatory_stages": [
            "ai_prompt_builder",
            "native_generation",
            "final_feedback",
        ],
        "coupled_downsamples": {
            "blueforcer_dlss5_1_5x": "downsample_1",
            "upscaleimage_ultra_hd_2x": "downsample_2",
            "hecer_dlss_depth_2x": "downsample_3",
        },
        "combinations": combos,
        "named_variants": named_variants(combos),
        "eta": bench_eta(combos),
        "scoring": {
            "dimensions": SCORE_DIMENSIONS,
            "scale": "0-10 per dimension",
            "user_verdict_separate": True,
        },
        "execution": {
            "runs_here": False,
            "executor": "Suite/ComfyUI bridge, one combination at a time",
            "gpu_lock_must_be_free": True,
            "gpu_locked_now": gpu_locked(),
            "order": "full pipeline, then leave-one-out, leave-two-out, ...; "
            "cheapest first inside each depth",
            "save_every_intermediate": True,
            "same_prompt_seed_config_for_all": True,
        },
        "learning_bundle": {
            "per_combination": "manifest + every intermediate image + stage "
            "prompts/config/timings/scores (learning-bundle.zip)",
            "per_bench": "bench plan + state + ranking + ETA calibration + all "
            "combination manifests (bench-learning-bundle.zip)",
            "idle_analysis": "vision AI compares final and every intermediate "
            "stage; identify which stage introduced/fixed each "
            "feature; update prompt strategy/preset only after "
            "repeated feedback or seed-42 A/B evidence",
        },
    }


def write_bench_plan(plan: dict, root: Path | None = None) -> Path:
    """Write bench.json + combinations.jsonl; returns the bench directory."""
    bench_dir = (root or BENCH_ROOT) / plan["bench_id"]
    (bench_dir / "combinations").mkdir(parents=True, exist_ok=True)
    (bench_dir / "bench.json").write_text(
        json.dumps(plan, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    with (bench_dir / "combinations.jsonl").open("w", encoding="utf-8") as fh:
        for combo in plan["combinations"]:
            fh.write(json.dumps(combo, ensure_ascii=False) + "\n")
    return bench_dir


def load_bench(bench_dir: Path) -> dict:
    return json.loads((Path(bench_dir) / "bench.json").read_text(encoding="utf-8"))


def _save_bench(bench_dir: Path, plan: dict) -> None:
    plan["eta"] = bench_eta(plan["combinations"])
    plan["eta_calibration"] = calibrate_eta(plan["combinations"])
    (Path(bench_dir) / "bench.json").write_text(
        json.dumps(plan, indent=2, ensure_ascii=False), encoding="utf-8"
    )


def next_combination(plan: dict) -> dict | None:
    """Next pending combination in execution order (resume-safe)."""
    pending = [c for c in plan["combinations"] if c.get("status") == "pending"]
    return min(pending, key=lambda c: c["execution_index"]) if pending else None


def mark_combination_result(
    bench_dir: Path,
    combination_id_: str,
    stage_seconds: dict | None = None,
    scores: dict | None = None,
    user_verdict: str = "",
    learning_bundle: str = "",
    failed: bool = False,
) -> dict:
    """Record one executed combination; recalibrates remaining ETAs."""
    bench_dir = Path(bench_dir)
    plan = load_bench(bench_dir)
    combo = next(
        (c for c in plan["combinations"] if c["combination_id"] == combination_id_),
        None,
    )
    if combo is None:
        raise ValueError(f"unknown combination {combination_id_}")
    if stage_seconds:
        combo["stage_seconds"] = {k: float(v) for k, v in stage_seconds.items()}
        combo["measured_seconds"] = round(sum(combo["stage_seconds"].values()), 1)
    if scores is not None:
        combo["scores"] = score_combination(scores, user_verdict)
    if user_verdict:
        combo["user_verdict"] = user_verdict
    if learning_bundle:
        combo["learning_bundle"] = learning_bundle
    combo["status"] = (
        "failed" if failed else ("scored" if combo.get("scores") else "done")
    )
    apply_eta_calibration(plan["combinations"])
    plan["ranking"] = rank_combinations(plan["combinations"])
    _save_bench(bench_dir, plan)
    return {
        "combination": combo,
        "eta": plan["eta"],
        "ranking": plan["ranking"],
        "next": (next_combination(plan) or {}).get("combination_id"),
    }


def create_bench_learning_bundle(bench_dir: Path) -> Path:
    """Zip bench plan/state, ranking, calibration and combination manifests."""
    bench_dir = Path(bench_dir)
    plan = load_bench(bench_dir)
    plan["ranking"] = rank_combinations(plan["combinations"])
    _save_bench(bench_dir, plan)
    bundle = bench_dir / "bench-learning-bundle.zip"
    with zipfile.ZipFile(bundle, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.write(bench_dir / "bench.json", "bench.json")
        if (bench_dir / "combinations.jsonl").exists():
            zf.write(bench_dir / "combinations.jsonl", "combinations.jsonl")
        zf.writestr(
            "ranking.json", json.dumps(plan["ranking"], indent=2, ensure_ascii=False)
        )
        zf.writestr(
            "eta-calibration.json",
            json.dumps(
                calibrate_eta(plan["combinations"]), indent=2, ensure_ascii=False
            ),
        )
        for manifest in sorted(bench_dir.glob("combinations/*/manifest.json")):
            zf.write(manifest, f"combinations/{manifest.parent.name}/manifest.json")
    return bundle


# --------------------------------------------------------------------------- #
# Single run: manifest, stage recording, feedback + learning bundle
# --------------------------------------------------------------------------- #
def create_run(
    run_id: str,
    prompt: str,
    tags: list[str],
    config: dict,
    root: Path | None = None,
    stages: list[dict] | None = None,
    prompt_builder: dict | None = None,
) -> Path:
    run = (root or RUN_ROOT) / run_id
    (run / "stages").mkdir(parents=True, exist_ok=True)
    manifest = {
        "run_id": run_id,
        "created_unix": time.time(),
        "seed": config.get("seed", SEED),
        "prompt": prompt,
        "tags": tags,
        "config": config,
        "prompt_builder": prompt_builder or {},
        "stages": stages if stages is not None else [asdict(s) for s in PIPELINE],
        "scores": None,
        "feedback": {"rating": "", "good_text": "", "bad_text": ""},
        "learning_status": "waiting_for_feedback",
    }
    (run / "manifest.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    return run


def create_combination_run(bench_dir: Path, plan: dict, combo: dict) -> Path:
    """Run directory for one bench combination, under the bench directory."""
    return create_run(
        combo["combination_id"],
        plan["prompt_builder"]["prompt"],
        plan["prompt_builder"]["unsectioned_tags"],
        {
            **plan["config"],
            "combination_id": combo["combination_id"],
            "enabled": combo["enabled"],
            "disabled": combo["disabled"],
        },
        root=Path(bench_dir) / "combinations",
        stages=combo["stages"],
        prompt_builder=plan["prompt_builder"],
    )


def record_stage(
    run: Path,
    stage_name: str,
    image: Path,
    seconds: float,
    notes: str = "",
    scores: dict | None = None,
) -> dict:
    manifest_path = run / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    copied = run / "stages" / f"{stage_name}{image.suffix.lower()}"
    shutil.copy2(image, copied)
    for stage in manifest["stages"]:
        if stage["name"] == stage_name:
            stage.update(image=str(copied), seconds=seconds, notes=notes)
    if scores is not None:
        manifest["scores"] = score_combination(scores)
    manifest_path.write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    return manifest


def save_feedback_and_bundle(
    run: Path,
    rating: str,
    good_text: str,
    bad_text: str,
    scores: dict | None = None,
    feedback_log: Path | None = None,
) -> Path:
    if rating not in {"good", "bad"}:
        raise ValueError("rating must be good or bad")
    manifest_path = run / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest["feedback"] = {
        "rating": rating,
        "good_text": good_text,
        "bad_text": bad_text,
    }
    if scores is not None:
        manifest["scores"] = score_combination(scores, rating)
    manifest["learning_status"] = "pending_idle_analysis"
    manifest["learning_task"] = (
        "Vision AI compares final and every intermediate stage against prompt, tags, "
        "stage prompts and config; praise is reward, criticism is penalty; identify "
        "which stage introduced/fixed each feature; update prompt strategy only after "
        "repeated feedback or seed-42 A/B evidence."
    )
    manifest_path.write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    bundle = run / "learning-bundle.zip"
    with zipfile.ZipFile(bundle, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.write(manifest_path, "manifest.json")
        for image in sorted((run / "stages").glob("*")):
            zf.write(image, f"stages/{image.name}")
    log = feedback_log or FEEDBACK_LOG
    log.parent.mkdir(parents=True, exist_ok=True)
    with log.open("a", encoding="utf-8") as fh:
        fh.write(
            json.dumps(
                {
                    "run_id": manifest["run_id"],
                    "bundle": str(bundle),
                    "rating": rating,
                    "good_text": good_text,
                    "bad_text": bad_text,
                    "scores": manifest.get("scores"),
                    "analysis_status": "pending_idle_analysis",
                },
                ensure_ascii=False,
            )
            + "\n"
        )
    return bundle


# --------------------------------------------------------------------------- #
# Node-pack installation (explicit only; never runs on import or by default)
# --------------------------------------------------------------------------- #
def install(allow_gpu_lock: bool = False) -> dict:
    """Download node packs and run their documented runtime installers.

    Refuses while the GPU lock is active because installers may download
    runtimes, compile helpers or probe the GPU.
    """
    if gpu_locked() and not allow_gpu_lock:
        return {"ok": False, "blocked": "gpu_lock_active", "repos": REPOS}
    CUSTOM_NODES.mkdir(parents=True, exist_ok=True)
    results = {}
    for name, url in REPOS.items():
        dest = CUSTOM_NODES / name
        if dest.exists():
            subprocess.run(["git", "-C", str(dest), "pull", "--ff-only"], check=False)
        else:
            subprocess.run(["git", "clone", url, str(dest)], check=True)
            if name == "ComfyUI-DLSS5":
                subprocess.run(["git", "lfs", "install"], cwd=dest, check=False)
                subprocess.run(["git", "lfs", "pull"], cwd=dest, check=False)
        results[name] = {"path": str(dest), "url": url}
        for installer in ("install_runtime.py", "install.py", "setup.py"):
            script = dest / installer
            if script.exists() and installer != "setup.py":
                subprocess.run(
                    [sys.executable, str(script), "--yes"]
                    if name == "ComfyUI-DLSS5-Enhancer"
                    else [sys.executable, str(script)],
                    cwd=dest,
                    check=False,
                )
                results[name]["installer"] = installer
                break
    return {"ok": True, "installed": results, "restart_comfyui_required": True}


# --------------------------------------------------------------------------- #
# AI config authority, feedback analysis, preset promotion
# --------------------------------------------------------------------------- #
AI_CONFIG_AUTHORITY = {
    "owner": "local AI through Suite UI, CLI, MCP and API",
    "scope": "A-Z: prompt, tags, character, body, model, LoRA chain, seed, steps, CFG, sampler, scheduler, denoise, start resolution, every intermediate resolution, downsample, final resolution, export",
    "presets": "presets are starting points only; AI may create, version and replace presets when evidence is better",
    "idle_experiment_days": ["Tuesday", "Thursday", "Sunday"],
    "idle_rules": [
        "experiment only when GPU lock is free and user is idle",
        "seed 42 A/B against current preset, one variable at a time",
        "save every intermediate image and config in learning bundle",
        "promote preset only after repeated feedback or clear A/B win",
        "keep rollback preset and write evidence to Obsidian",
    ],
    "interfaces": ["Suite UI", "CLI", "MCP", "localhost API"],
}

REPIXEL_BENCH = {
    "repo": "https://github.com/juansebsol/re-pixel",
    "cli": "repixel-cli",
    "stage": "after HECer DLSS 2x and downsample_3 to 2048x3072",
    "mode": "fine-detail 1x same resolution + face restoration + compression repair",
    "ablation": "all 320 valid combinations of the 9 optional toggles "
    "(generate_ablation_combinations), same seed 42, same prompt, "
    "save every intermediate; named comparisons in named_variants()",
    "judging": "user judges visual result; AI scores hands, anatomy, identity, "
    "skin, face, artifacts separately (SCORE_DIMENSIONS)",
}


def _load_json(path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default


def analyze_feedback(limit=500):
    rows = []
    if FEEDBACK_LOG.exists():
        for line in FEEDBACK_LOG.read_text(encoding="utf-8").splitlines()[-limit:]:
            try:
                rows.append(json.loads(line))
            except Exception:
                pass
    good = sum(r.get("rating") == "good" for r in rows)
    bad = sum(r.get("rating") == "bad" for r in rows)
    pending = [r for r in rows if r.get("analysis_status") == "pending_idle_analysis"]
    return {
        "total": len(rows),
        "good": good,
        "bad": bad,
        "pending_idle_analysis": len(pending),
        "pending_bundles": [r.get("bundle") for r in pending],
        "rule": "update strategy only after repeated feedback or seed-42 A/B evidence",
    }


def experiment_plan(preset_name, variable, candidate):
    return {
        "preset": preset_name,
        "variable": variable,
        "candidate": candidate,
        "seed": SEED,
        "days": AI_CONFIG_AUTHORITY["idle_experiment_days"],
        "gpu_lock_must_be_free": True,
        "one_variable_at_a_time": True,
        "save_all_stages": True,
        "promote_if": "repeated feedback or clear seed-42 A/B win",
        "rollback_kept": True,
    }


def promote_preset(name, config, evidence):
    if not evidence:
        raise ValueError("evidence required")
    store = _load_json(PRESET_STORE, {})
    old = store.get(name)
    version = (old or {}).get("version", 0) + 1
    store[name] = {
        "version": version,
        "config": config,
        "evidence": evidence,
        "rollback": old,
        "promoted_unix": time.time(),
    }
    PRESET_STORE.parent.mkdir(parents=True, exist_ok=True)
    PRESET_STORE.write_text(
        json.dumps(store, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    return store[name]


def rollback_preset(name):
    store = _load_json(PRESET_STORE, {})
    cur = store.get(name)
    if not cur or not cur.get("rollback"):
        return {"ok": False, "reason": "no rollback"}
    store[name] = cur["rollback"]
    PRESET_STORE.write_text(
        json.dumps(store, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    return {"ok": True, "preset": store[name]}


# --------------------------------------------------------------------------- #
# CLI: dry-run planning by default; installation only when explicitly asked
# --------------------------------------------------------------------------- #
def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command")
    plan_p = sub.add_parser(
        "bench-plan", help="generate the seed-42 ablation bench plan"
    )
    plan_p.add_argument("--prompt", default="", help="subject/scene prompt text")
    plan_p.add_argument("--tags", default="", help="comma-separated tags")
    plan_p.add_argument(
        "--generation-eta",
        type=float,
        default=None,
        help="measured generation seconds for the chosen base",
    )
    plan_p.add_argument(
        "--write",
        action="store_true",
        help="write bench.json/combinations.jsonl under BENCH_ROOT",
    )
    sub.add_parser("combinations", help="list all ablation combinations + ETA")
    sub.add_parser(
        "install", help="clone node packs (refused while GPU lock is active)"
    )
    args = parser.parse_args(argv)

    if args.command == "install":
        print(json.dumps(install(), indent=2, ensure_ascii=False))
        return 0
    config = {}
    if getattr(args, "generation_eta", None):
        config["generation_eta_seconds"] = args.generation_eta
    spec = {"subject": args.prompt} if getattr(args, "prompt", "") else {}
    tags = [t.strip() for t in getattr(args, "tags", "").split(",") if t.strip()]
    plan = build_bench_plan(spec, tags, config)
    summary = {
        "bench_id": plan["bench_id"],
        "seed": SEED,
        "prompt": plan["prompt_builder"]["prompt"],
        "combinations": len(plan["combinations"]),
        "named_variants": plan["named_variants"],
        "eta": plan["eta"],
        "first_combinations": [
            {
                "combination_id": c["combination_id"],
                "disabled": c["disabled"],
                "final_size": c["final_size"],
                "eta": format_eta(c["eta_seconds"]),
            }
            for c in plan["combinations"][:12]
        ],
        "gpu_locked_now": plan["execution"]["gpu_locked_now"],
        "note": "planning only, no GPU run started",
    }
    if getattr(args, "write", False):
        summary["bench_dir"] = str(write_bench_plan(plan))
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
