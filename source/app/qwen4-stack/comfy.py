import json
import pathlib
import random
import sys
import time
import urllib.request

from suite_transport import local_open

# Usage: comfy.py "prompt" [out.png] [checkpoint]
prompt = sys.argv[1]
out = (
    pathlib.Path(sys.argv[2])
    if len(sys.argv) > 2
    else pathlib.Path(__file__).resolve().parents[1] / "qwen4-stack/comfy-out.png"
)
ckpt = (
    sys.argv[3] if len(sys.argv) > 3 else "mopMixtureOfPerverts_instaV10DMD.safetensors"
)
wf = {
    "1": {"class_type": "CheckpointLoaderSimple", "inputs": {"ckpt_name": ckpt}},
    "2": {"class_type": "CLIPTextEncode", "inputs": {"text": prompt, "clip": ["1", 1]}},
    "3": {"class_type": "CLIPTextEncode", "inputs": {"text": "", "clip": ["1", 1]}},
    "4": {
        "class_type": "EmptyLatentImage",
        "inputs": {"width": 1024, "height": 1024, "batch_size": 1},
    },
    "5": {
        "class_type": "KSampler",
        "inputs": {
            "seed": random.randint(0, 2**31),
            "steps": 4,
            "cfg": 1.0,
            "sampler_name": "euler_ancestral",
            "scheduler": "normal",
            "denoise": 1.0,
            "model": ["1", 0],
            "positive": ["2", 0],
            "negative": ["3", 0],
            "latent_image": ["4", 0],
        },
    },
    "6": {"class_type": "VAEDecode", "inputs": {"samples": ["5", 0], "vae": ["1", 2]}},
    "7": {
        "class_type": "SaveImage",
        "inputs": {"filename_prefix": "omp", "images": ["6", 0]},
    },
}


def post(url, data):
    req = urllib.request.Request(
        url,
        data=json.dumps(data).encode(),
        headers={"Content-Type": "application/json"},
    )
    try:
        with local_open(req, timeout=30) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        print("HTTP", e.code, e.read().decode(errors="replace"))
        raise SystemExit(1) from e


pid = post("http://127.0.0.1:8188/prompt", {"prompt": wf})["prompt_id"]
for _ in range(300):
    time.sleep(2)
    with local_open(f"http://127.0.0.1:8188/history/{pid}", timeout=30) as r:
        hist = json.load(r)
    if pid in hist:
        imgs = hist[pid]["outputs"]["7"]["images"][0]
        url = f"http://127.0.0.1:8188/view?filename={imgs['filename']}&subfolder={imgs['subfolder']}&type={imgs['type']}"
        out.write_bytes(local_open(url, timeout=60).read())
        print(out)
        break
else:
    print("TIMEOUT")
