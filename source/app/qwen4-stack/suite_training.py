"""Operator-configured, local image LoRA training. No model downloads or shell."""

import json
import os
import re
import shutil
import subprocess
import time
import tomllib
from pathlib import Path
from tempfile import mkdtemp

from suite_loopback import request
from suite_transport import python_worker_environment

ROUTE = "/api/train/diffusion"


def direct_cpu(args):
    return (
        args.get("backend", "unsloth") == "unsloth"
        and not os.getenv("SUITE_UNSLOTH_TRAINER")
        and os.getenv("SUITE_UNSLOTH_MODE") == "cpu"
    )


def local(key, *, folder=False):
    p = Path(os.environ.get(key, ""))
    if (
        not p.is_absolute()
        or str(p).startswith(("//", "\\\\"))
        or p.resolve() != p
        or not (p.is_dir() if folder else p.is_file())
    ):
        raise PermissionError(f"Set {key} to a trusted absolute local path")
    return p


def steps():
    n = int(os.environ.get("SUITE_TRAIN_STEPS", "500"))
    if not 1 <= n <= 100000:
        raise ValueError("Invalid training step count")
    return n


def stage(folder, files, work):
    from PIL import Image

    data = work / "images"
    data.mkdir()
    for i, name in enumerate(files):
        src = folder / name
        if src.stat().st_size > 40 * 1024 * 1024:
            raise ValueError("Training image exceeds 40 MiB")
        dest = data / f"sample{i:04}{src.suffix.lower()}"
        shutil.copyfile(src, dest)
        with Image.open(dest, formats=["JPEG", "PNG", "WEBP", "BMP"]) as picture:
            if picture.width * picture.height > 32000000:
                raise ValueError("Excessive training resolution")
            picture.verify()
        caption = src.with_suffix(".txt")
        text = folder.name
        if caption.exists() or caption.is_symlink():
            if (
                caption.resolve() != caption
                or not caption.is_file()
                or caption.stat().st_size > 16384
            ):
                raise ValueError("Invalid caption")
            text = caption.read_text(encoding="utf-8-sig").strip() or text
        dest.with_suffix(".txt").write_text(text, encoding="utf8")
    return data


def studio(route, body=None):
    token = os.environ.get("SUITE_UNSLOTH_TOKEN", "")
    if not token.strip():
        raise PermissionError(
            "Configure a private SUITE_UNSLOTH_TOKEN for image training"
        )
    return request("unsloth", ROUTE + route, body, token=token, timeout=120)


def studio_train(config, folder, work, verify):
    health = verify()
    if health["chat_only"] or health.get("detecting"):
        raise PermissionError("Unsloth hardware unavailable or still detecting")
    info = studio("/info")
    root = local("SUITE_UNSLOTH_OUTPUTS", folder=True)
    if not info.get("outputs_root") or Path(info["outputs_root"]).resolve() != root:
        raise PermissionError("Unsloth output root mismatch")
    name = "suite-" + work.name
    output = root / name
    if output.exists() or output.is_symlink():
        raise PermissionError("Output is occupied")
    marker = folder / ".studio-job"
    with marker.open("x", encoding="utf8") as handle:
        handle.write(name)
    reply = studio("/start", dict(config, output_dir=name))
    job = reply.get("job_id")
    if (
        not isinstance(job, str)
        or not re.fullmatch(r"[a-zA-Z0-9_-]{1,128}", job)
        or reply.get("status") != "running"
    ):
        raise RuntimeError(
            "Unconfirmed training start. Inspect Studio before retrying."
        )
    with marker.open("a", encoding="utf8") as handle:
        handle.write("\n" + job)
    deadline = time.monotonic() + 86400
    while time.monotonic() < deadline:
        run = studio("/status")
        if run.get("job_id") != job:
            run = studio("/runs/" + job)
        if run.get("job_id") != job:
            raise RuntimeError("Cannot establish training job identity")
        status = run.get("status")
        if status == "completed":
            result = Path(run.get("lora_path") or "")
            if (
                not result.is_absolute()
                or result.resolve() != result
                or not result.is_relative_to(output)
                or result.suffix != ".safetensors"
            ):
                raise RuntimeError("Unexpected Studio output")
            return result
        if status in ("stopped", "error"):
            marker.unlink()
            raise RuntimeError("Studio stopped without a completed adapter")
        if status not in (
            "running",
            "preparing",
            "starting",
            "loading",
            "queued",
            "saving",
        ):
            raise RuntimeError("Unknown Studio job status")
        time.sleep(3)
    raise TimeoutError("Check the pending training job in Studio")


def child(argv, cwd, env, *, payload=None):
    clean = {
        k: v
        for k, v in env.items()
        if k.upper()
        not in {"PYTHONPATH", "PYTHONHOME", "HF_TOKEN", "SUITE_UNSLOTH_TOKEN"}
    }
    clean.update(
        HF_HUB_OFFLINE="1",
        TRANSFORMERS_OFFLINE="1",
        HF_HUB_DISABLE_TELEMETRY="1",
        WANDB_MODE="disabled",
        OMP_NUM_THREADS="1",
    )
    result = subprocess.run(
        [str(s) for s in argv],
        cwd=cwd,
        env=python_worker_environment(clean),
        input=json.dumps(payload) if payload else "",
        encoding="utf8",
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        check=False,
    )
    if result.returncode:
        raise RuntimeError(
            f"Training stage {Path(argv[3]).stem} failed with exit {result.returncode}"
        )


def unsloth(data, work, folder, env, verify):
    base = local("SUITE_UNSLOTH_BASE", folder=True)
    if not (base / "model_index.json").is_file():
        raise PermissionError("Select a local SDXL Diffusers pipeline")
    config = dict(
        base_model=str(base),
        data_dir=str(data),
        instance_prompt=folder.name,
        train_steps=steps(),
        resolution=int(os.environ.get("SUITE_TRAIN_RESOLUTION", "512")),
        lora_rank=16,
    )
    if not 64 <= config["resolution"] <= 2048 or config["resolution"] % 8:
        raise ValueError("Invalid SDXL resolution")
    mode = os.environ.get("SUITE_UNSLOTH_MODE", "studio")
    if mode == "studio":
        return studio_train(config, folder, work, verify)
    if mode != "cpu":
        raise ValueError("Unknown Unsloth mode")
    worker = Path(__file__).with_name("suite_unsloth_worker.py")
    if os.name == "nt":
        import runpy

        scripts = Path(__file__).resolve().parents[1] / "scripts"
        python, binding = runpy.run_path(str(scripts / "role_guard.py"))["authorize"](
            "training"
        )
        command = [
            python,
            "-sP",
            "-S",
            "-B",
            scripts / "runtime_select.py",
            "--approved-process",
            "training",
            binding,
            worker,
        ]
        env = dict(env, SUITE_UNSLOTH_PYTHON=str(python))
    else:
        python = Path(os.environ.get("SUITE_UNSLOTH_PYTHON", ""))
        command = [python, "-sP", "-B", worker]
    if (
        not python.is_absolute()
        or not python.is_file()
        or (os.name == "nt" and python.suffix.lower() != ".exe")
    ):
        raise PermissionError("Set SUITE_UNSLOTH_PYTHON to the Studio interpreter")
    out = work / "cpu"
    config.update(
        output_dir=str(out), mixed_precision="no", gradient_checkpointing=False
    )
    child(
        command,
        work,
        dict(env, CUDA_VISIBLE_DEVICES=""),
        payload=config,
    )
    return out / "pytorch_lora_weights.safetensors"


def lu_paths(root, windows):
    return (
        root / "venv" / ("Scripts/python.exe" if windows else "bin/python"),
        root / "musubi-tuner",
    )


def lu_commands(data, work):
    root = local("SUITE_LU_TRAINER_ROOT", folder=True)
    python, repo = lu_paths(root, os.name == "nt")
    scripts = repo / "src/musubi_tuner"
    from suite_v3 import companion

    companion(python, python=True)
    if not python.is_file() or repo.resolve() != repo:
        raise PermissionError("Missing LU trainer environment")
    meta = tomllib.loads((repo / "pyproject.toml").read_text("utf8"))["project"]
    if (meta.get("name"), meta.get("version")) != ("musubi-tuner", "0.3.4"):
        raise PermissionError("This LU recipe requires Musubi Tuner 0.3.4")
    dit, vae, encoder = [local("SUITE_LU_" + k) for k in ("DIT", "VAE", "TEXT_ENCODER")]
    if any(p.suffix.lower() != ".safetensors" for p in (dit, vae, encoder)):
        raise ValueError("The Z-Image recipe requires local safetensors weights")
    toml = work / "dataset.toml"
    cache = work / "cache"
    cache.mkdir()
    toml.write_text(
        '[general]\nresolution = [512,512]\ncaption_extension = ".txt"\nbatch_size = 1\nenable_bucket = true\nbucket_no_upscale = false\n\n[[datasets]]\n'
        + f"image_directory = {json.dumps(data.as_posix(), ensure_ascii=False)}\ncache_directory = {json.dumps(cache.as_posix(), ensure_ascii=False)}\nnum_repeats = 1\n",
        encoding="utf8",
    )

    def stage_command(script, *args):
        source = scripts / (script + ".py")
        if not source.is_file() or source.resolve() != source:
            raise PermissionError("Missing or linked Musubi script")
        return [python, "-sP", "-B", source, *args]

    common = ["--dataset_config", toml]
    return repo, [
        stage_command("zimage_cache_latents", *common, "--vae", vae),
        stage_command(
            "zimage_cache_text_encoder_outputs",
            *common,
            "--text_encoder",
            encoder,
            "--batch_size",
            "1",
            "--fp8_llm",
        ),
        stage_command(
            "zimage_train_network",
            *common,
            "--dit",
            dit,
            "--vae",
            vae,
            "--text_encoder",
            encoder,
            "--sdpa",
            "--mixed_precision",
            "bf16",
            "--fp8_base",
            "--fp8_scaled",
            "--blocks_to_swap",
            "28",
            "--timestep_sampling",
            "shift",
            "--weighting_scheme",
            "none",
            "--discrete_flow_shift",
            "2.0",
            "--learning_rate",
            "1e-4",
            "--optimizer_type",
            "AdamW",
            "--gradient_checkpointing",
            "--gradient_checkpointing_cpu_offload",
            "--max_data_loader_n_workers",
            "0",
            "--network_module",
            "networks.lora_zimage",
            "--network_dim",
            "16",
            "--network_alpha",
            "16",
            "--max_train_steps",
            str(steps()),
            "--save_precision",
            "bf16",
            "--seed",
            "42",
            "--output_dir",
            work,
            "--output_name",
            "trained",
        ),
        stage_command(
            "convert_lora",
            "--input",
            work / "trained.safetensors",
            "--output",
            work / "converted.safetensors",
            "--target",
            "other",
        ),
    ]


def native(backend, folder, files, target, env, verify, check, inspect):
    marker = folder / ".studio-job"
    if marker.exists() or marker.is_symlink():
        raise PermissionError("Pending Studio job. Inspect before retrying.")
    work = Path(mkdtemp(dir=folder, prefix="train-"))
    try:
        data = stage(folder, files, work)
        check()
        if backend == "unsloth":
            result = unsloth(data, work, folder, env, verify)
        else:
            repo, commands = lu_commands(data, work)
            for command in commands:
                check()
                child(command, repo, env)
            result = work / "converted.safetensors"
        if (
            result.resolve() != result
            or not result.is_file()
            or inspect(result) == "not_lora"
        ):
            raise RuntimeError("No valid trained adapter")
        verified = work / "verified.safetensors"
        shutil.copyfile(result, verified)
        if inspect(verified) == "not_lora":
            raise RuntimeError("Invalid adapter copy")
        os.link(verified, target)
        marker.unlink(missing_ok=True)
    finally:
        if not marker.exists():
            shutil.rmtree(work)
