"""Local finishing tools. No runtime downloads, no assistant calls or benchmark jobs."""

import hashlib
import json
import os
import subprocess
import sys
import tempfile
import time
from collections import Counter
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
RR = ROOT / "tools/image-finish/esrgan-thick-1.0.0"
CLI = (
    Path(os.environ["LOCALAPPDATA"]) / "Programs/RePixel/repixel-cli.exe"
    if os.environ.get("LOCALAPPDATA")
    else None
)
HECER_ROOT = Path(sys.prefix).parent / "custom_nodes/ComfyUI-DLSS5/runtime"
DEPTH_ROOT = (
    ROOT / "models/huggingface/hub/models--depth-anything--Depth-Anything-V2-Small-hf"
)
RR_HASH = "eac8e728a01c12cd628c62f7b45c010a36180f2dbca55aef5809c56032609a47"
MODEL_HASH = "fa724ce9e0fc0e17af6422f8c981c10c8cbff039e8205911613b610b74446b96"
RP_OPTIONS = [
    "--model",
    "fine-detail",
    "--scale",
    "1",
    "--creativity",
    "4",
    "--faces",
    "--face-strength",
    "80",
    "--repair-compression",
    "50",
    "--sharpen",
    "0",
]
CACHE = (0, None)


def repixel_issue():
    global CACHE
    if CLI is None or not CLI.is_file():
        return "Installed RePixel CLI missing"
    if time.monotonic() - CACHE[0] < 90 and CACHE[0]:
        return CACHE[1]
    try:
        raw = subprocess.run(
            [str(CLI), "--json", "models", "status"],
            capture_output=True,
            creationflags=0x08000000,
            timeout=12,
            check=True,
        )
        status = json.loads(raw.stdout)
        items = {
            "fine detail": status["models"]["fine_detail"],
            "faces": status["faces"],
            "compression": status["compression"],
        }
        bad = [name for name, v in items.items() if v["status"] != "ready"]
        issue = "Missing RePixel models: " + ", ".join(bad) if bad else None
    except (
        ValueError,
        KeyError,
        TypeError,
        subprocess.SubprocessError,
        OSError,
    ) as exc:
        issue = "RePixel readiness check failed: " + type(exc).__name__
    CACHE = (time.monotonic(), issue)
    return issue


def hecer_issue():
    needed = [
        "nvngx_dlss.dll",
        "nvngx_dlssnr.dll",
        "vsdlsssr.dll",
        "vsdlssnr.dll",
    ]
    interpreter = os.environ.get("SUITE_HECER_PYTHON") or os.environ.get("DLSS5_PYTHON")
    if interpreter and not (
        Path(interpreter).is_absolute() and Path(interpreter).is_file()
    ):
        return "HECer interpreter unavailable"
    if not interpreter and not (HECER_ROOT / "bridge-python/python.exe").is_file():
        # A running ComfyUI may have a separately selected DLSS5_PYTHON.
        # Registration is checked again before the graph is submitted.
        if not (HECER_ROOT.parent / "nodes.py").is_file():
            return "HECer runtime incomplete"
    if not all((HECER_ROOT / p).is_file() for p in needed):
        return "HECer runtime incomplete"
    if not any(
        p.stat().st_size == 99173660
        and all(
            (p.parent / n).is_file()
            for n in ("config.json", "preprocessor_config.json")
        )
        for p in DEPTH_ROOT.glob("snapshots/*/model.safetensors")
    ):
        return "Depth Anything V2 Small missing"
    return None


def rr_issue():
    if not (RR / "model.json").exists() or not all(
        (RR / f"group1-shard{i}of7.bin").is_file() for i in range(1, 8)
    ):
        return "ESRGAN Thick 2x weights missing"
    return None


def hecer_graph(node, src):
    return {
        "1": node("LoadImage", image=src),
        "2": node(
            "DLSS5EasyPipeline",
            image=["1", 0],
            scenario="Still image",
            operation="Upscale + neural rendering",
            scale="2x",
            quality="Quality",
            look="Neutral / faithful",
            effect_strength=0.85,
            depth_model="Depth Anything V2 Small",
            depth_precision="FP32",
            motion_model="Optical Flow (fastest)",
        ),
        "7": node("PreviewImage", images=["2", 0]),
    }


def run_tool(cmd, limit):
    from suite_transport import python_worker_environment
    from suite_v3 import private_environment

    proc = subprocess.Popen(
        cmd,
        env=python_worker_environment(private_environment(os.environ)),
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        creationflags=0x08000000 if os.name == "nt" else 0,
    )
    start = time.monotonic()
    try:
        while True:
            try:
                out, err = proc.communicate(timeout=2)
                break
            except subprocess.TimeoutExpired:
                sec = int(time.monotonic() - start)
                if sec >= limit:
                    raise InterruptedError("Local filter timed out") from None
                yield sec
        if proc.returncode:
            message = (err or out).decode("utf8", "replace").strip()
            raise RuntimeError(message[-300:] or f"Filter exit {proc.returncode}")
    finally:
        if proc.poll() is None:
            proc.terminate()
            proc.wait(timeout=10)


def external(name, src, dst, entry):
    if name == "rrdb":
        entry["execution"] = {
            "tool": "UpscalerJS ESRGAN Thick 1.0.0",
            "scale": 2,
            "weights_sha256": RR_HASH,
            "backend": "PyTorch",
            "patch": 256,
            "context": 32,
        }
        from suite_v3 import worker_command

        yield from run_tool(
            [
                *worker_command(Path(__file__).resolve()),
                "--rrdb",
                str(src),
                str(dst),
            ],
            900,
        )
    elif name == "repixel":
        entry["execution"] = {
            "tool": "RePixel CLI",
            "options": RP_OPTIONS,
            "scale": 1,
            "note": "Compression repair 50%. General-model denoise is unavailable in Fine Detail.",
        }
        with tempfile.TemporaryDirectory(dir=dst.parent, prefix="rp-") as tmp:
            with Image.open(src) as img:
                blocks = ((img.width + 767) // 768) * ((img.height + 767) // 768)
            cmd = [str(CLI), "--json", "upscale", *RP_OPTIONS, "--out", tmp, str(src)]
            yield from run_tool(cmd, max(900, 300 + blocks * 180))
            files = list(Path(tmp).glob("*.png"))
            if len(files) != 1:
                raise ValueError("RePixel returned no unique PNG")
            files[0].replace(dst)
    else:
        raise ValueError("Unknown stage")


def upscale(src, dst):
    """Evaluate the published TFJS RRD network locally. HWIO -> OIHW, NHWC depth-to-space."""
    import numpy as np
    import torch
    import torch.nn.functional as fn

    if not torch.cuda.is_available():
        raise RuntimeError("No CUDA device for local ESRGAN Thick")
    spec = (RR / "model.json").read_bytes()
    if hashlib.sha256(spec).hexdigest() != MODEL_HASH:
        raise ValueError("Unexpected ESRGAN topology")
    model = json.loads(spec)
    (manifest,) = model["weightsManifest"]
    blob = bytearray(b"".join((RR / p).read_bytes() for p in manifest["paths"]))
    if hashlib.sha256(blob).hexdigest() != RR_HASH:
        raise ValueError("Incomplete or modified ESRGAN weights")
    weights = {}
    cursor = 0
    for desc in manifest["weights"]:
        count = int(np.prod(desc["shape"]))
        data = torch.frombuffer(
            blob, offset=cursor, count=count, dtype=torch.float32
        ).reshape(desc["shape"])
        if data.ndim == 4:
            data = data.permute(3, 2, 0, 1).contiguous(
                memory_format=torch.channels_last
            )
        weights[desc["name"]] = data.to(device="cuda", dtype=torch.float32)
        cursor += 4 * count
    if cursor != len(blob):
        raise ValueError("Unexpected ESRGAN tensor sizes")
    layers = model["modelTopology"]["model_config"]["config"]["layers"]
    ops = [
        (v["name"], v["class_name"], [k[0] for k in v["inbound_nodes"][0]], v["config"])
        for v in layers[1:]
    ]
    refs = Counter(n for _, _, ns, _ in ops for n in ns)

    def patch(x):
        live = {"LR_input": x}
        uses = refs.copy()
        for key, kind, ins, cfg in ops:
            args = [live[i] for i in ins]
            if kind == "Conv2D":
                t = fn.conv2d(
                    args[0], weights[key + "/kernel"], weights[key + "/bias"], padding=1
                )
            elif kind == "Activation":
                t = fn.relu(args[0])
            elif kind == "Concatenate":
                t = torch.cat(args, dim=1)
            elif kind == "MultiplyBeta":
                t = args[0] * cfg["beta"]
            elif kind == "Add":
                t = args[0] + args[1]
            elif kind == "PixelShuffle2x":
                b, c, h, w = args[0].shape
                t = (
                    args[0]
                    .reshape(b, 2, 2, c // 4, h, w)
                    .permute(0, 3, 4, 1, 5, 2)
                    .reshape(b, c // 4, h * 2, w * 2)
                )
            else:
                raise ValueError(kind)
            live[key] = t
            for i in ins:
                uses[i] -= 1
                if not uses[i]:
                    del live[i]
        return live["SR"]

    with Image.open(src) as im:
        rgb = np.array(im.convert("RGB"))
    h, w, _ = rgb.shape
    output = np.empty((2 * h, 2 * w, 3), dtype=np.uint8)
    # Only repeated full interior tiles share a compiled graph. Edges stay eager.
    precision = os.getenv("SUITE_RRDB_PRECISION", "fp32").lower()
    dtype = torch.float32
    if precision == "fp16" and torch.cuda.get_device_capability()[0] >= 7:
        dtype = torch.float16
    if precision == "bf16" and torch.cuda.is_bf16_supported():
        dtype = torch.bfloat16
    if precision == "tf32" and torch.cuda.get_device_capability()[0] >= 8:
        torch.backends.cudnn.allow_tf32 = True
    elif precision == "fp32":
        torch.backends.cudnn.allow_tf32 = False
    runner = None
    if min(h, w) >= 800 and os.getenv("SUITE_RRDB_COMPILE", "auto") != "0":
        try:
            import triton

            if triton.__version__:
                runner = torch.compile(
                    patch,
                    backend="inductor",
                    fullgraph=True,
                    dynamic=False,
                    mode="reduce-overhead",
                )
        except (ImportError, RuntimeError, AttributeError, ValueError):
            runner = None

    def evaluate(t):
        nonlocal runner
        if runner and tuple(t.shape) == (1, 3, 320, 320):
            try:
                return runner(t)
            except torch.cuda.OutOfMemoryError:
                raise
            except Exception:
                runner = None
        return patch(t)

    def transfer(tile):
        tensor = torch.from_numpy(tile)
        if (
            tile.nbytes <= 320 * 320 * 3
            and torch.cuda.mem_get_info()[0] > 512 * 1024**2
        ):
            try:
                return tensor.pin_memory().to("cuda", torch.float32, non_blocking=True)
            except RuntimeError:
                pass
        return tensor.to("cuda", torch.float32)

    with torch.inference_mode():
        for y in range(0, h, 256):
            for x in range(0, w, 256):
                a, b = max(0, x - 32), max(0, y - 32)
                x1, y1 = min(w, x + 256), min(h, y + 256)
                tile = rgb[b : y1 + 32, a : x1 + 32]
                t = transfer(tile).permute(2, 0, 1).unsqueeze(0) / 255.0
                with torch.autocast(
                    device_type="cuda",
                    enabled=dtype != torch.float32,
                    dtype=dtype if dtype != torch.float32 else torch.float16,
                ):
                    prediction = evaluate(
                        t.contiguous(memory_format=torch.channels_last)
                    )
                result = prediction.float()[
                    0, :, 2 * (y - b) : 2 * (y1 - b), 2 * (x - a) : 2 * (x1 - a)
                ]
                if not torch.isfinite(result).all():
                    raise ValueError("Nonfinite RRDB output")
                output[2 * y : 2 * y1, 2 * x : 2 * x1] = (
                    result.permute(1, 2, 0)
                    .clip(0, 1)
                    .mul(255)
                    .round()
                    .byte()
                    .cpu()
                    .numpy()
                )
    with Path(dst).open("xb") as f:
        Image.fromarray(output).save(f, format="PNG")


if __name__ == "__main__":
    if len(sys.argv) != 4 or sys.argv[1] != "--rrdb":
        raise SystemExit("Expected --rrdb INPUT OUTPUT")
    upscale(Path(sys.argv[2]), Path(sys.argv[3]))
