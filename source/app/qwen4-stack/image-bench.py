import json
import pathlib
import sys
import time
import urllib.error
import urllib.request

from suite_transport import local_open

BASE = "http://127.0.0.1:8188"
OUT = pathlib.Path(r"C:\AI\qwen4-stack\image-bench-out")
OUT.mkdir(exist_ok=True)
PROMPT = "Photorealistic full-body studio photograph of a fully nude 30-year-old adult woman standing, natural anatomy, detailed skin, hands and feet visible, neutral grey background, sharp focus"
NEG = "blurry, deformed anatomy, extra fingers, missing fingers, distorted hands, distorted feet, low quality"


def req(path, data=None):
    r = urllib.request.Request(
        BASE + path,
        data=json.dumps(data).encode() if data else None,
        headers={"Content-Type": "application/json"},
    )
    with local_open(r, timeout=60) as x:
        return json.load(x)


def clip_type(want):
    try:
        o = req("/object_info/CLIPLoader")["CLIPLoader"]["input"]["required"]["type"][0]
        print("CLIP types", o)
        for w in want:
            if w in o:
                return w
    except Exception as e:
        print("object_info CLIP", e)
    return want[0]


def qwen_encode(prompt):
    inputs = {"clip": ["2", 0]}
    try:
        spec = req("/object_info/TextEncodeQwenImage21")["TextEncodeQwenImage21"][
            "input"
        ]["required"]
        print("TextEncodeQwenImage21 inputs", list(spec))
        for k in spec:
            if k == "clip":
                continue
            inputs[k] = (
                NEG if "neg" in k else 1024 if "res" in k or "size" in k else prompt
            )
    except Exception as e:
        print(e)
        inputs.update(prompt=prompt, negative_prompt=NEG, resolution=1024)
    return {"class_type": "TextEncodeQwenImage21", "inputs": inputs}


MODELS = [
    (
        "mop-adult",
        "checkpoint",
        "mopMixtureOfPerverts_instaV10DMD.safetensors",
        None,
        None,
        4,
        1.0,
        "euler_ancestral",
        "normal",
    ),
    (
        "noctq-v4",
        "unet",
        "NoctQ_V4_int8_convrot.safetensors",
        ("qwen3vl_8b_int8_convrot.safetensors", ["qwen_image"]),
        "qwen_image_2.1_vae_bf16.safetensors",
        25,
        3.0,
        "euler",
        "simple",
    ),
    (
        "chroma1-hd",
        "unet",
        "Chroma1-HD-fp8mixed.safetensors",
        ("t5xxl_fp8_e4m3fn.safetensors", ["chroma", "flux"]),
        "ae.safetensors",
        20,
        3.0,
        "euler",
        "simple",
    ),
    (
        "flux2-klein-9b",
        "unet",
        "flux-2-klein-base-9b-fp8.safetensors",
        ("qwen3vl_8b_int8_convrot.safetensors", ["flux2"]),
        "flux2-vae.safetensors",
        20,
        3.5,
        "euler",
        "simple",
    ),
    (
        "flux3-klein",
        "unet",
        "flux3_image_klein_sd_int8_convrot.safetensors",
        ("qwen3vl_4b_int8_convrot.safetensors", ["flux3"]),
        "flux2-vae.safetensors",
        16,
        1.0,
        "euler",
        "simple",
    ),
    (
        "moody-krea2",
        "unet",
        "moodyAmateurMixKrea2_4RawStudioShot_int4.safetensors",
        ("qwen3vl_4b_int8_convrot.safetensors", ["krea2"]),
        "qwen_image_vae.safetensors",
        20,
        3.0,
        "euler",
        "simple",
    ),
]
results = []
if len(sys.argv) > 1:
    MODELS = [m for m in MODELS if m[0] in sys.argv[1:]]
for name, kind, model, enc, vae, steps, cfg, sampler, sched in MODELS:
    print("\n===", name, model, enc, vae, steps, cfg, flush=True)
    start = time.time()
    try:
        if kind == "checkpoint":
            wf = {
                "1": {
                    "class_type": "CheckpointLoaderSimple",
                    "inputs": {"ckpt_name": model},
                },
                "2": {
                    "class_type": "CLIPTextEncode",
                    "inputs": {"text": PROMPT, "clip": ["1", 1]},
                },
                "3": {
                    "class_type": "CLIPTextEncode",
                    "inputs": {"text": NEG, "clip": ["1", 1]},
                },
                "4": {
                    "class_type": "EmptyLatentImage",
                    "inputs": {"width": 1024, "height": 1024, "batch_size": 1},
                },
                "5": {
                    "class_type": "KSampler",
                    "inputs": {
                        "seed": 42,
                        "steps": steps,
                        "cfg": cfg,
                        "sampler_name": sampler,
                        "scheduler": sched,
                        "denoise": 1.0,
                        "model": ["1", 0],
                        "positive": ["2", 0],
                        "negative": ["3", 0],
                        "latent_image": ["4", 0],
                    },
                },
                "6": {
                    "class_type": "VAEDecode",
                    "inputs": {"samples": ["5", 0], "vae": ["1", 2]},
                },
                "7": {
                    "class_type": "SaveImage",
                    "inputs": {"filename_prefix": "bench-" + name, "images": ["6", 0]},
                },
            }
        else:
            wf = {
                "1": {
                    "class_type": "UNETLoader",
                    "inputs": {"unet_name": model, "weight_dtype": "default"},
                },
                "2": {
                    "class_type": "CLIPLoader",
                    "inputs": {"clip_name": enc[0], "type": clip_type(enc[1])},
                },
                "3": {"class_type": "VAELoader", "inputs": {"vae_name": vae}},
                "4": {
                    "class_type": "EmptyLatentImage",
                    "inputs": {"width": 1024, "height": 1024, "batch_size": 1},
                },
                "7": {
                    "class_type": "SaveImage",
                    "inputs": {"filename_prefix": "bench-" + name, "images": ["6", 0]},
                },
            }
            if name == "noctq-v4":
                wf["8"] = qwen_encode(PROMPT)
                pos, neg = ["8", 0], ["8", 1]
            else:
                wf["8"] = {
                    "class_type": "CLIPTextEncode",
                    "inputs": {"text": PROMPT, "clip": ["2", 0]},
                }
                wf["9"] = {
                    "class_type": "CLIPTextEncode",
                    "inputs": {"text": NEG, "clip": ["2", 0]},
                }
                pos, neg = ["8", 0], ["9", 0]
            wf["5"] = {
                "class_type": "KSampler",
                "inputs": {
                    "seed": 42,
                    "steps": steps,
                    "cfg": cfg,
                    "sampler_name": sampler,
                    "scheduler": sched,
                    "denoise": 1.0,
                    "model": ["1", 0],
                    "positive": pos,
                    "negative": neg,
                    "latent_image": ["4", 0],
                },
            }
            wf["6"] = {
                "class_type": "VAEDecode",
                "inputs": {"samples": ["5", 0], "vae": ["3", 0]},
            }
        pid = req("/prompt", {"prompt": wf})["prompt_id"]
        img = None
        for _ in range(600):
            time.sleep(2)
            h = req("/history/" + pid)
            if pid in h:
                st = h[pid].get("status", {})
                if st.get("status_str") == "error":
                    raise RuntimeError(json.dumps(st)[:3000])
                outs = h[pid].get("outputs", {})
                if "7" in outs and outs["7"].get("images"):
                    img = outs["7"]["images"][0]
                    break
        if not img:
            raise TimeoutError("No image or timeout")
        url = f"{BASE}/view?filename={img['filename']}&subfolder={img['subfolder']}&type={img['type']}"
        data = local_open(url, timeout=60).read()
        path = OUT / (name + ".png")
        path.write_bytes(data)
        sec = round(time.time() - start, 2)
        print("OK", path, len(data), "Bytes", sec, "s")
        results.append(
            dict(model=name, file=str(path), seconds=sec, bytes=len(data), status="ok")
        )
    except Exception as e:
        sec = round(time.time() - start, 2)
        err = str(e)
        if isinstance(e, urllib.error.HTTPError):
            try:
                err = e.read().decode(errors="replace")
            except:
                pass
        print("ERROR", name, sec, "s", err[:3000])
        results.append(dict(model=name, seconds=sec, status="error", error=err[:3000]))
    (OUT / "results.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
print("\nFERTIG", OUT)
for r in results:
    print(r)
