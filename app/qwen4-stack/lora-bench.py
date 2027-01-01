import json
import pathlib
import sys
import time
import urllib.request

from suite_transport import local_open

BASE = "http://127.0.0.1:8188"
OUT = pathlib.Path(r"C:\AI\qwen4-stack\image-bench-out")
OUT.mkdir(exist_ok=True)
P = "Photorealistic amateur phone photo with harsh phone flash light, natural amateur look, an 18-year-old adult woman laying in bed on wet sheets, legs spread, opening her pussy with both hands, visible stubble, horny and aroused expression, detailed skin, head fully in frame, sharp focus"
N = "blurry, deformed anatomy, extra fingers, missing fingers, distorted hands, distorted feet, low quality, clothing, bodysuit, underwear, cropped head"


def req(p, d=None):
    r = urllib.request.Request(
        BASE + p,
        data=json.dumps(d).encode() if d else None,
        headers={"Content-Type": "application/json"},
    )
    try:
        with local_open(r, timeout=60) as x:
            return json.load(x)
    except urllib.error.HTTPError as e:
        raise RuntimeError(e.read().decode()[:1500]) from e


def run(name, wf):
    print("\n===", name, flush=True)
    s = time.time()
    img = None
    try:
        pid = req("/prompt", {"prompt": wf})["prompt_id"]
        for i in range(450):
            time.sleep(2)
            h = req("/history/" + pid)
            if pid in h:
                if h[pid].get("status", {}).get("status_str") == "error":
                    raise RuntimeError(json.dumps(h[pid]["status"])[:1500])
                img = h[pid]["outputs"]["7"]["images"][0]
                break
            if i % 15 == 14:
                print("  ...", round(time.time() - s), "s", flush=True)
        if img is None:
            raise TimeoutError("900s")
        data = local_open(
            f"{BASE}/view?filename={img['filename']}&subfolder={img['subfolder']}&type={img['type']}",
            timeout=60,
        ).read()
        p = OUT / (name + ".png")
        p.write_bytes(data)
        print("OK", p, len(data), round(time.time() - s, 2), "s", flush=True)
    except Exception as e:
        print("ERROR", name, round(time.time() - s, 2), str(e)[:1500], flush=True)


def unet(
    name,
    model,
    enc,
    typ,
    vae,
    steps,
    cfg,
    w=896,
    h=1344,
    loras=(),
    prompt=None,
    latent="EmptyLatentImage",
    sampler="euler",
    scheduler="simple",
):
    wf = {
        "1": {
            "class_type": (
                "UnetLoaderGGUF" if model.endswith(".gguf") else "UNETLoader"
            ),
            "inputs": (
                {"unet_name": model}
                if model.endswith(".gguf")
                else {"unet_name": model, "weight_dtype": "default"}
            ),
        },
        "2": {"class_type": "CLIPLoader", "inputs": {"clip_name": enc, "type": typ}},
        "3": {"class_type": "VAELoader", "inputs": {"vae_name": vae}},
        "4": {
            "class_type": latent,
            "inputs": {"width": w, "height": h, "batch_size": 1},
        },
        "7": {
            "class_type": "SaveImage",
            "inputs": {"filename_prefix": "bench-" + name, "images": ["6", 0]},
        },
    }
    m = ["1", 0]
    for i, (lora, st) in enumerate(loras):
        nid = str(10 + i)
        wf[nid] = {
            "class_type": "LoraLoaderModelOnly",
            "inputs": {"lora_name": lora, "strength_model": st, "model": m},
        }
        m = [nid, 0]
    wf["8"] = {
        "class_type": "CLIPTextEncode",
        "inputs": {"text": prompt or P, "clip": ["2", 0]},
    }
    wf["9"] = {"class_type": "CLIPTextEncode", "inputs": {"text": N, "clip": ["2", 0]}}
    wf["5"] = {
        "class_type": "KSampler",
        "inputs": {
            "seed": 42,
            "steps": steps,
            "cfg": cfg,
            "sampler_name": sampler,
            "scheduler": scheduler,
            "denoise": 1.0,
            "model": m,
            "positive": ["8", 0],
            "negative": ["9", 0],
            "latent_image": ["4", 0],
        },
    }
    wf["6"] = {
        "class_type": "VAEDecode",
        "inputs": {"samples": ["5", 0], "vae": ["3", 0]},
    }
    run(name, wf)


def ckpt(name, model, steps, cfg, sampler="lcm", scheduler="karras", clipskip=None):
    wf = {
        "1": {"class_type": "CheckpointLoaderSimple", "inputs": {"ckpt_name": model}},
        "4": {
            "class_type": "EmptyLatentImage",
            "inputs": {"width": 832, "height": 1216, "batch_size": 1},
        },
        "7": {
            "class_type": "SaveImage",
            "inputs": {"filename_prefix": "bench-" + name, "images": ["6", 0]},
        },
    }
    clip = ["1", 1]
    if clipskip:
        wf["10"] = {
            "class_type": "CLIPSetLastLayer",
            "inputs": {"clip": clip, "stop_at_clip_layer": clipskip},
        }
        clip = ["10", 0]
    wf["8"] = {"class_type": "CLIPTextEncode", "inputs": {"text": P, "clip": clip}}
    wf["9"] = {"class_type": "CLIPTextEncode", "inputs": {"text": N, "clip": clip}}
    wf["5"] = {
        "class_type": "KSampler",
        "inputs": {
            "seed": 42,
            "steps": steps,
            "cfg": cfg,
            "sampler_name": sampler,
            "scheduler": scheduler,
            "denoise": 1.0,
            "model": ["1", 0],
            "positive": ["8", 0],
            "negative": ["9", 0],
            "latent_image": ["4", 0],
        },
    }
    wf["6"] = {
        "class_type": "VAEDecode",
        "inputs": {"samples": ["5", 0], "vae": ["1", 2]},
    }
    run(name, wf)


sel = sys.argv[1:]


def want(n):
    return not sel or n in sel


K4 = "qwen3vl_4b_int8_convrot.safetensors"
QV = "qwen_image_vae.safetensors"
MOODY = "moodyAmateurMixKrea2_4RawStudioShot_int4.safetensors"
MP = "MoodyStudioPhotography, " + P
JIB = "Jib_Mix_Moss_V4_E_00001-int8_convrot.safetensors"
M8 = "qwen3.5_9b_w4a8_gptq.safetensors"


def krea(name, lora, st=1.0, prompt=None):
    unet(name, MOODY, K4, "krea2", QV, 8, 1.0, loras=[(lora, st)], prompt=prompt or MP)


def moss(name, lora, st=1.0, prompt=None):
    unet(
        name,
        JIB,
        M8,
        "moss_image",
        "flux2-vae.safetensors",
        8,
        1.0,
        1024,
        1536,
        loras=[(lora, st)],
        prompt=prompt,
        latent="EmptyFlux2LatentImage",
    )


if want("k-refusal2"):
    krea("k-refusal2", "refusal_reduction_v2_krea2_64_bf16.safetensors")
if want("k-unlocked"):
    krea("k-unlocked", "kera2_Unlocked_V4.safetensors")
if want("k-amateur"):
    krea("k-amateur", "amateursnapshot_krea2.safetensors")
if want("k-iphone"):
    krea("k-iphone", "Candid_Amateur_iPhone_Krea2_v1.safetensors")
if want("k-snapshot"):
    krea("k-snapshot", "RealisticSnapshotKrea2.safetensors")
if want("k-skin"):
    krea("k-skin", "seedra_skin_krea2.safetensors")
if want("m-allsex"):
    moss("m-allsex", "all-sex-moss-image_v2.safetensors")
if want("m-pussy3"):
    moss("m-pussy3", "moss_pussy_lora_v3.0.safetensors")
if want("m-realism"):
    moss("m-realism", "Moss-RealismEnhancer-V1.safetensors")
if want("m-casual"):
    moss("m-casual", "casual-snapshot-realism-moss.safetensors")
if want("m-photo"):
    moss(
        "m-photo",
        "MOSS-Image-Base_LoRa_by-AI_Characters_STYLE_SmartphoneSnapshotPhotoReality_v15_TRIGGER$photo$.safetensors",
        prompt="photo. " + P,
    )


def kchain(name, loras):
    unet(name, MOODY, K4, "krea2", QV, 8, 1.0, loras=loras, prompt=MP)


def mchain(name, loras):
    unet(
        name,
        JIB,
        M8,
        "moss_image",
        "flux2-vae.safetensors",
        8,
        1.0,
        1024,
        1536,
        loras=loras,
        latent="EmptyFlux2LatentImage",
    )


if want("k-anatomy"):
    krea("k-anatomy", "krea2_anatomy_bot_5000_alpha_v1.safetensors")
if want("k-betterposes"):
    krea("k-betterposes", "krea2_better_pussy_poses_v4.2.1.safetensors")
if want("k-innie"):
    krea("k-innie", "krea2_innie_r16_step704.safetensors")
if want("k-wet"):
    krea("k-wet", "krea2WetPussy_v1.safetensors")
if want("k-chain1"):
    kchain(
        "k-chain1",
        [
            ("refusal_reduction_v2_krea2_64_bf16.safetensors", 1.0),
            ("RealisticSnapshotKrea2.safetensors", 0.8),
            ("seedra_skin_krea2.safetensors", 0.6),
        ],
    )
if want("m-amateur"):
    moss("m-amateur", "Moss-AmateurSlider-v1.safetensors")
if want("m-purelens"):
    moss("m-purelens", "purelens_moss_v2.safetensors")
if want("m-chain1"):
    mchain(
        "m-chain1",
        [
            ("Moss-RealismEnhancer-V1.safetensors", 0.8),
            ("moss_pussy_lora_v3.0.safetensors", 1.0),
        ],
    )
if want("m-chain2"):
    mchain(
        "m-chain2",
        [
            ("casual-snapshot-realism-moss.safetensors", 0.8),
            ("all-sex-moss-image_v2.safetensors", 0.8),
        ],
    )
if want("k-fingers"):
    krea("k-fingers", "krea2FingersLabia_v1.safetensors")
if want("k-grool"):
    krea("k-grool", "krea2GroolPlay_v1.safetensors")
if want("k-mileage"):
    krea("k-mileage", "krea2HighMileage_v1.safetensors")
if want("k-phat"):
    krea("k-phat", "krea2PhatPussyWith_v1.safetensors")
if want("k-sticky"):
    krea("k-sticky", "krea2StickyClingy_v1.safetensors")
if want("k-vulva"):
    krea("k-vulva", "K2-detailed_vulva-Beta2-FB2_000001000.safetensors")
if want("k-real"):
    krea("k-real", "krea-real-v2-krea-2-base-epoch-10.safetensors")
if want("k-thick"):
    krea("k-thick", "thick-krea-2-base-epoch-10.safetensors")
if want("m-real2"):
    moss("m-real2", "moss-real-v2-moss-image-base-epoch-10.safetensors")
if want("m-thick"):
    moss("m-thick", "thick-body-moss-image-base-epoch-08.safetensors")
if want("m-candid"):
    moss("m-candid", "casualcandid_moss.safetensors")
if want("m-chain3"):
    mchain(
        "m-chain3",
        [
            ("Moss-RealismEnhancer-V1.safetensors", 0.8),
            ("moss_pussy_lora_v3.0.safetensors", 1.0),
            ("casual-snapshot-realism-moss.safetensors", 0.6),
        ],
    )
if want("k-chain2"):
    kchain(
        "k-chain2",
        [
            ("krea2_innie_r16_step704.safetensors", 1.0),
            ("krea2WetPussy_v1.safetensors", 0.8),
            ("krea2_anatomy_bot_5000_alpha_v1.safetensors", 0.6),
        ],
    )
if want("k-chain3"):
    kchain(
        "k-chain3",
        [
            ("refusal_reduction_v2_krea2_64_bf16.safetensors", 1.0),
            ("krea2_innie_r16_step704.safetensors", 1.0),
            ("RealisticSnapshotKrea2.safetensors", 0.8),
        ],
    )
KC3 = [
    ("refusal_reduction_v2_krea2_64_bf16.safetensors", 1.0),
    ("krea2_innie_r16_step704.safetensors", 1.0),
    ("RealisticSnapshotKrea2.safetensors", 0.8),
]
MC3 = [
    ("Moss-RealismEnhancer-V1.safetensors", 0.8),
    ("moss_pussy_lora_v3.0.safetensors", 1.0),
    ("casual-snapshot-realism-moss.safetensors", 0.6),
]
if want("kc3-krome"):
    unet(
        "kc3-krome",
        "KromeRealism-v3-nvfp4.safetensors",
        K4,
        "krea2",
        QV,
        8,
        1.0,
        896,
        1344,
        loras=KC3,
        prompt=P,
    )
if want("kc3-slick"):
    unet(
        "kc3-slick",
        "slickrealism_v1_pro_int8_convrot.safetensors",
        K4,
        "krea2",
        QV,
        8,
        1.0,
        896,
        1344,
        loras=KC3,
        prompt=P,
    )
if want("kc3-sat"):
    unet(
        "kc3-sat",
        "Krea2-SAT-DirtyUncut-INT4_CONVROT_SR.safetensors",
        K4,
        "krea2",
        QV,
        8,
        1.0,
        896,
        1344,
        loras=KC3,
        prompt=P,
    )
if want("mc3-dirty"):
    unet(
        "mc3-dirty",
        "Dirty-MossV3-CONVROT8.safetensors",
        M8,
        "moss_image",
        "flux2-vae.safetensors",
        8,
        1.0,
        1024,
        1536,
        loras=MC3,
        latent="EmptyFlux2LatentImage",
    )
if want("mc3-gonza"):
    unet(
        "mc3-gonza",
        "gonzaLomoMoss_v20_flex_int8_convrot.safetensors",
        M8,
        "moss_image",
        "flux2-vae.safetensors",
        8,
        1.0,
        1024,
        1536,
        loras=MC3,
        latent="EmptyFlux2LatentImage",
    )
if want("mc3-porn"):
    unet(
        "mc3-porn",
        "MOSS_Porn Fantasy_v1_int8_convrot.safetensors",
        M8,
        "moss_image",
        "flux2-vae.safetensors",
        8,
        1.0,
        1024,
        1536,
        loras=MC3,
        latent="EmptyFlux2LatentImage",
    )


def q21(name, loras):
    unet(
        name,
        "qwen-image-2.1-step90000-NVFP4-comfy.safetensors",
        "qwen3vl_8b_int8_convrot.safetensors",
        "qwen_image",
        "qwen_image_2.1_vae_bf16.safetensors",
        4,
        1.0,
        1024,
        1536,
        loras=[("chatrlabs-omni-turbo-v0.2-4step-fp32.safetensors", 1.0)] + loras,
        prompt=P,
    )


if want("q-turbo"):
    q21("q-turbo", [])
if want("q-buttplug"):
    q21("q-buttplug", [("buttplug_qi21_v1.safetensors", 1.0)])


def f2(name, loras):
    unet(
        name,
        "flux-2-klein-base-9b-fp8.safetensors",
        "qwen_3_8b_fp8mixed.safetensors",
        "flux2",
        "flux2-vae.safetensors",
        20,
        5.0,
        1024,
        1536,
        loras=loras,
        prompt=P,
        latent="EmptyFlux2LatentImage",
    )


if want("f-unlocked"):
    f2("f-unlocked", [("FLUX2_KLEIN_UNLOCKED_V2.safetensors", 0.85)])
if want("f-sexgod"):
    f2("f-sexgod", [("SEXGOD_ImprovedNudity_Klein9b_v4.safetensors", 0.5)])
if want("f-chain"):
    f2(
        "f-chain",
        [
            ("FLUX2_KLEIN_UNLOCKED_V2.safetensors", 0.85),
            ("SEXGOD_ImprovedNudity_Klein9b_v4.safetensors", 0.5),
        ],
    )
if want("kc3-s12"):
    unet("kc3-s12", MOODY, K4, "krea2", QV, 12, 1.0, 896, 1344, loras=KC3, prompt=P)
if want("kc3-s16"):
    unet("kc3-s16", MOODY, K4, "krea2", QV, 16, 1.0, 896, 1344, loras=KC3, prompt=P)
if want("kc3-big"):
    unet("kc3-big", MOODY, K4, "krea2", QV, 8, 1.0, 1024, 1536, loras=KC3, prompt=P)
if want("kc3-nosnap"):
    unet(
        "kc3-nosnap", MOODY, K4, "krea2", QV, 8, 1.0, 896, 1344, loras=KC3[:2], prompt=P
    )
if want("kc3-snap04"):
    unet(
        "kc3-snap04",
        MOODY,
        K4,
        "krea2",
        QV,
        8,
        1.0,
        896,
        1344,
        loras=[KC3[0], KC3[1], (KC3[2][0], 0.4)],
        prompt=P,
    )


def upscale(name, src, model):
    import urllib.request
    import uuid

    b = "----" + uuid.uuid4().hex
    data = open(src, "rb").read()
    body = (
        (
            f'--{b}\r\nContent-Disposition: form-data; name="image"; filename="in.png"\r\nContent-Type: image/png\r\n\r\n'
        ).encode()
        + data
        + (f"\r\n--{b}--\r\n").encode()
    )
    r = urllib.request.Request(
        "http://127.0.0.1:8188/upload/image",
        body,
        {"Content-Type": "multipart/form-data; boundary=" + b},
    )
    fn = json.load(local_open(r))["name"]
    wf = {
        "1": {"class_type": "LoadImage", "inputs": {"image": fn}},
        "2": {"class_type": "UpscaleModelLoader", "inputs": {"model_name": model}},
        "3": {
            "class_type": "ImageUpscaleWithModel",
            "inputs": {"upscale_model": ["2", 0], "image": ["1", 0]},
        },
        "4": {
            "class_type": "ImageScaleBy",
            "inputs": {"image": ["3", 0], "upscale_method": "lanczos", "scale_by": 0.5},
        },
        "7": {
            "class_type": "SaveImage",
            "inputs": {"images": ["4", 0], "filename_prefix": name},
        },
    }
    run(name, wf)


SRC = r"C:\AI\qwen4-stack\image-bench-out\kc3-nosnap.png"
if want("up-esrgan"):
    upscale("up-esrgan", SRC, "RealESRGAN_x4plus.safetensors")
if want("up-mu"):
    upscale("up-mu", SRC, "4xMuScaler_RealPLKSR.safetensors")
PF = (
    P
    + ", harsh direct phone flash, bright flash highlights on skin, both hands clearly visible spreading, detailed fingers"
)
if want("kc3-nosnap-flash"):
    unet(
        "kc3-nosnap-flash",
        MOODY,
        K4,
        "krea2",
        QV,
        8,
        1.0,
        896,
        1344,
        loras=KC3[:2],
        prompt=PF,
    )
if want("kc3-snap04-flash"):
    unet(
        "kc3-snap04-flash",
        MOODY,
        K4,
        "krea2",
        QV,
        8,
        1.0,
        896,
        1344,
        loras=[KC3[0], KC3[1], (KC3[2][0], 0.4)],
        prompt=PF,
    )
if want("up-snap-mu"):
    upscale(
        "up-snap-mu",
        r"C:\AI\qwen4-stack\image-bench-out\kc3-snap04-flash.png",
        "4xMuScaler_RealPLKSR.safetensors",
    )
if want("up-snap-esr"):
    upscale(
        "up-snap-esr",
        r"C:\AI\qwen4-stack\image-bench-out\kc3-snap04-flash.png",
        "RealESRGAN_x4plus.safetensors",
    )
for n, f in [
    ("k-damp", "krea2DampPatchIn_v1.safetensors"),
    ("k-openanus", "krea2OpenAnusHole_v1.safetensors"),
    ("k-saggy", "krea2SaggyThinInnerLabia_v1.safetensors"),
    ("k-speculum", "SPECULUM KREA2.safetensors"),
    ("k-denali", "denali_krea2_sickollie.safetensors"),
    ("k-turkey", "TurkeyK2T.safetensors"),
    ("k-iran", "IranK2T.safetensors"),
    ("k-japan", "JapanK2T.safetensors"),
]:
    if want(n):
        krea(n, f)
if want("k-rlyasha"):
    krea(
        "k-rlyasha",
        "RLY-thot_shot-KREA2-asha-v1-trigger-rlyasha.safetensors",
        prompt="rlyasha, " + P,
    )
for n, f in [
    ("m-ebony", "moss_ebony_pussy_32epoc-k3nk.safetensors"),
    ("m-kreawaii", "kreawaii-world-nsfw-kawaii-moss-naughty-hobbies-moss.safetensors"),
]:
    if want(n):
        moss(n, f)
for n, f in [
    ("g-asian", "AsianPussySpreadE10V3.safetensors"),
    ("g-hminnie", "HMInnie_v1_e50.safetensors"),
    ("g-innie", "Innie_Pussy_V1.safetensors"),
    ("g-stubble", "pussy_stubble.safetensors"),
    ("g-butterfly", "spreadButterflyPussy_v1.safetensors"),
    ("g-groping", "betterGropping_v1.safetensors"),
    ("g-gape", "fresh_pussy_gape_v1-locon.safetensors"),
    ("g-spread", "pussy_spread_wide_open_epoch_10.safetensors"),
]:
    if want(n):
        krea(n, f)


def sdxl(name, lora):
    wf = {
        "1": {
            "class_type": "CheckpointLoaderSimple",
            "inputs": {"ckpt_name": "mopMixtureOfPerverts_instaV10DMD.safetensors"},
        },
        "4": {
            "class_type": "EmptyLatentImage",
            "inputs": {"width": 832, "height": 1216, "batch_size": 1},
        },
        "7": {
            "class_type": "SaveImage",
            "inputs": {"filename_prefix": "bench-" + name, "images": ["6", 0]},
        },
        "10": {
            "class_type": "LoraLoader",
            "inputs": {
                "lora_name": lora,
                "strength_model": 1.0,
                "strength_clip": 1.0,
                "model": ["1", 0],
                "clip": ["1", 1],
            },
        },
        "8": {"class_type": "CLIPTextEncode", "inputs": {"text": P, "clip": ["10", 1]}},
        "9": {"class_type": "CLIPTextEncode", "inputs": {"text": N, "clip": ["10", 1]}},
        "5": {
            "class_type": "KSampler",
            "inputs": {
                "seed": 42,
                "steps": 6,
                "cfg": 1.0,
                "sampler_name": "lcm",
                "scheduler": "karras",
                "denoise": 1.0,
                "model": ["10", 0],
                "positive": ["8", 0],
                "negative": ["9", 0],
                "latent_image": ["4", 0],
            },
        },
        "6": {
            "class_type": "VAEDecode",
            "inputs": {"samples": ["5", 0], "vae": ["1", 2]},
        },
    }
    run(name, wf)


for n, f in [
    ("s-gape", "GapeThyPussy_SDXL_v1.safetensors"),
    ("s-lotte", "Pussy_Lotte_v6_XL_nf.safetensors"),
    ("s-stubble", "Stubble Pussy v2.safetensors"),
    ("s-pump", "Pussy_Pump_V3.safetensors"),
]:
    if want(n):
        sdxl(n, f)
if want("m-groping"):
    moss("m-groping", "betterGropping_v1.safetensors")
if want("f-butterfly"):
    f2("f-butterfly", [("Buttefly Pussy Flux2 Klein BS.safetensors", 1.0)])
if want("f-pussydiff"):
    f2("f-pussydiff", [("pussydiffusion-f2-klein-9b_v2.safetensors", 1.0)])
if want("f-pornmaster"):
    f2("f-pornmaster", [("PornMaster_innie_pussy_flux-2-klein-9b_V1.safetensors", 1.0)])


def gguf(name, model, clipnodes, loras, steps, cfg, latent="EmptyLatentImage"):
    wf = {
        "1": {"class_type": "UnetLoaderGGUF", "inputs": {"unet_name": model}},
        "3": {"class_type": "VAELoader", "inputs": {"vae_name": "ae.safetensors"}},
        "4": {
            "class_type": latent,
            "inputs": {"width": 1024, "height": 1536, "batch_size": 1},
        },
        "7": {
            "class_type": "SaveImage",
            "inputs": {"filename_prefix": "bench-" + name, "images": ["6", 0]},
        },
    }
    wf.update(clipnodes)
    m = ["1", 0]
    for i, (lora, st) in enumerate(loras):
        nid = str(10 + i)
        wf[nid] = {
            "class_type": "LoraLoaderModelOnly",
            "inputs": {"lora_name": lora, "strength_model": st, "model": m},
        }
        m = [nid, 0]
    wf["8"] = {"class_type": "CLIPTextEncode", "inputs": {"text": P, "clip": ["2", 0]}}
    if "flux1" in model:
        wf["11"] = {
            "class_type": "FluxGuidance",
            "inputs": {"conditioning": ["8", 0], "guidance": 3.5},
        }
    wf["9"] = {"class_type": "CLIPTextEncode", "inputs": {"text": N, "clip": ["2", 0]}}
    wf["5"] = {
        "class_type": "KSampler",
        "inputs": {
            "seed": 42,
            "steps": steps,
            "cfg": cfg,
            "sampler_name": "euler",
            "scheduler": "simple",
            "denoise": 1.0,
            "model": m,
            "positive": ["11", 0] if "flux1" in model else ["8", 0],
            "negative": ["9", 0],
            "latent_image": ["4", 0],
        },
    }
    wf["6"] = {
        "class_type": "VAEDecode",
        "inputs": {"samples": ["5", 0], "vae": ["3", 0]},
    }
    run(name, wf)


FLUX1CLIP = {
    "2": {
        "class_type": "DualCLIPLoader",
        "inputs": {
            "clip_name1": "clip_l.safetensors",
            "clip_name2": "t5xxl_fp8_e4m3fn.safetensors",
            "type": "flux",
        },
    }
}
ZCLIP = {
    "2": {
        "class_type": "CLIPLoader",
        "inputs": {
            "clip_name": "qwen3-4b-heretic_fp8_e4m3fn.safetensors",
            "type": "lumina2",
        },
    }
}
if want("fl1-base"):
    gguf("fl1-base", "flux1-dev-Q4_K_S-fixed3.gguf", FLUX1CLIP, [], 20, 1.0)
if want("fl1-asian"):
    gguf(
        "fl1-asian",
        "flux1-dev-Q4_K_S-fixed3.gguf",
        FLUX1CLIP,
        [("AsianPussySpreadE10V3.safetensors", 1.0)],
        20,
        1.0,
    )
if want("fl1-innie"):
    gguf(
        "fl1-innie",
        "flux1-dev-Q4_K_S-fixed3.gguf",
        FLUX1CLIP,
        [("Innie_Pussy_V1.safetensors", 1.0)],
        20,
        1.0,
    )
if want("z-base"):
    gguf("z-base", "z-image-turbo-Q4_K_M.gguf", ZCLIP, [], 8, 1.0)
if want("z-ebony"):
    gguf(
        "z-ebony",
        "z-image-turbo-Q4_K_M.gguf",
        ZCLIP,
        [("zit-ebony-pussy-24epoc-k3nk.safetensors", 1.0)],
        8,
        1.0,
    )
if want("z-helper"):
    gguf(
        "z-helper",
        "z-image-turbo-Q4_K_M.gguf",
        ZCLIP,
        [("PussyHelper V0.1 - Z-image.safetensors", 1.0)],
        8,
        1.0,
    )
for n, f in [
    ("b-vag", "vag_spread_v2.safetensors"),
    ("b-noor", "smNoor_v1.safetensors"),
    ("b-veya", "veyaYasminSunlitTurkish_ver2Sfw.safetensors"),
    ("b-jap", "japaneseTeen18Krea_v1.safetensors"),
    ("b-se", "se_v1_realistic_pussy.safetensors"),
    ("b-small", "Small_Pinty_Breast-GMR-000005.safetensors"),
    ("b-detailed", "K2-detailed_vulva-Beta2-FB2_000001000.safetensors"),
    ("b-boring", "boring_be_gone_v60.safetensors"),
]:
    if want(n):
        krea(n, f)
for n, f in [
    ("b-loose", "loose_pussy.safetensors"),
    ("b-gapback", "gap_pussy_back.safetensors"),
]:
    if want(n):
        sdxl(n, f)
if want("b-bruises"):
    moss("b-bruises", "bruises-000008.safetensors")
if want("chain-k4"):
    unet(
        "chain-k4",
        MOODY,
        K4,
        "krea2",
        QV,
        8,
        1.0,
        loras=[
            KC3[0],
            KC3[1],
            ("krea2_anatomy_bot_5000_alpha_v1.safetensors", 0.6),
            (KC3[2][0], 0.4),
        ],
        prompt=PF,
    )
if want("chain-m4"):
    unet(
        "chain-m4",
        JIB,
        M8,
        "moss_image",
        "flux2-vae.safetensors",
        8,
        1.0,
        1024,
        1536,
        loras=MC3 + [("betterGropping_v1.safetensors", 0.8)],
        prompt=P,
        latent="EmptyFlux2LatentImage",
    )
if want("noor-k6"):
    unet(
        "noor-k6",
        MOODY,
        K4,
        "krea2",
        QV,
        8,
        1.0,
        loras=[
            ("smNoor_v1.safetensors", 1.0),
            ("refusal_reduction_v2_krea2_64_bf16.safetensors", 1.0),
            ("krea2_innie_r16_step704.safetensors", 0.8),
            ("krea2WetPussy_v1.safetensors", 0.8),
            ("krea2DampPatchIn_v1.safetensors", 0.6),
            ("vag_spread_v2.safetensors", 0.8),
        ],
        prompt=PF,
    )
if want("ebony-m6"):
    unet(
        "ebony-m6",
        JIB,
        M8,
        "moss_image",
        "flux2-vae.safetensors",
        8,
        1.0,
        1024,
        1536,
        loras=[
            ("moss_ebony_pussy_32epoc-k3nk.safetensors", 1.0),
            ("bruises-000008.safetensors", 0.6),
            ("betterGropping_v1.safetensors", 0.8),
        ]
        + MC3,
        prompt=P,
        latent="EmptyFlux2LatentImage",
    )


def sdxlchain(name, loras):
    wf = {
        "1": {
            "class_type": "CheckpointLoaderSimple",
            "inputs": {"ckpt_name": "mopMixtureOfPerverts_instaV10DMD.safetensors"},
        },
        "4": {
            "class_type": "EmptyLatentImage",
            "inputs": {"width": 832, "height": 1216, "batch_size": 1},
        },
        "7": {
            "class_type": "SaveImage",
            "inputs": {"filename_prefix": "bench-" + name, "images": ["6", 0]},
        },
    }
    m, c = ["1", 0], ["1", 1]
    for i, (l, st) in enumerate(loras):
        nid = str(10 + i)
        wf[nid] = {
            "class_type": "LoraLoader",
            "inputs": {
                "lora_name": l,
                "strength_model": st,
                "strength_clip": st,
                "model": m,
                "clip": c,
            },
        }
        m, c = [nid, 0], [nid, 1]
    wf["8"] = {"class_type": "CLIPTextEncode", "inputs": {"text": P, "clip": c}}
    wf["9"] = {"class_type": "CLIPTextEncode", "inputs": {"text": N, "clip": c}}
    wf["5"] = {
        "class_type": "KSampler",
        "inputs": {
            "seed": 42,
            "steps": 6,
            "cfg": 1.0,
            "sampler_name": "lcm",
            "scheduler": "karras",
            "denoise": 1.0,
            "model": m,
            "positive": ["8", 0],
            "negative": ["9", 0],
            "latent_image": ["4", 0],
        },
    }
    wf["6"] = {
        "class_type": "VAEDecode",
        "inputs": {"samples": ["5", 0], "vae": ["1", 2]},
    }
    run(name, wf)


if want("loose-s4"):
    sdxlchain(
        "loose-s4",
        [
            ("loose_pussy.safetensors", 1.0),
            ("gap_pussy_back.safetensors", 0.6),
            ("Stubble Pussy v2.safetensors", 0.8),
            ("fresh_pussy_gape_v1-locon.safetensors", 0.6),
        ],
    )
if want("noor-k9"):
    unet(
        "noor-k9",
        MOODY,
        K4,
        "krea2",
        QV,
        8,
        1.0,
        loras=[
            ("smNoor_v1.safetensors", 1.0),
            ("refusal_reduction_v2_krea2_64_bf16.safetensors", 1.0),
            ("krea2_innie_r16_step704.safetensors", 0.8),
            ("krea2WetPussy_v1.safetensors", 0.8),
            ("krea2DampPatchIn_v1.safetensors", 0.6),
            ("vag_spread_v2.safetensors", 0.8),
            ("RealisticSnapshotKrea2.safetensors", 0.4),
            ("seedra_skin_krea2.safetensors", 0.5),
            ("K2-detailed_vulva-Beta2-FB2_000001000.safetensors", 0.6),
        ],
        prompt=PF,
    )
if want("ebony-m8"):
    unet(
        "ebony-m8",
        JIB,
        M8,
        "moss_image",
        "flux2-vae.safetensors",
        8,
        1.0,
        1024,
        1536,
        loras=[
            ("moss_ebony_pussy_32epoc-k3nk.safetensors", 1.0),
            ("bruises-000008.safetensors", 0.6),
            ("betterGropping_v1.safetensors", 0.8),
            ("Moss-AmateurSlider-v1.safetensors", 0.5),
            ("purelens_moss_v2.safetensors", 0.5),
        ]
        + MC3,
        prompt=P,
        latent="EmptyFlux2LatentImage",
    )
if want("loose-s6"):
    sdxlchain(
        "loose-s6",
        [
            ("loose_pussy.safetensors", 1.0),
            ("gap_pussy_back.safetensors", 0.6),
            ("Stubble Pussy v2.safetensors", 0.8),
            ("fresh_pussy_gape_v1-locon.safetensors", 0.6),
            ("Pussy_Pump_V3.safetensors", 0.5),
            ("Pussy_Lotte_v6_XL_nf.safetensors", 0.5),
        ],
    )


# cross-model pipeline via files: ebony-m8 -> noor refine -> loose refine (denoise via VAEEncode)
def refine(name, src, model, enc, typ, vae, loras, denoise, steps=8):
    import urllib.request
    import uuid

    b = "----" + uuid.uuid4().hex
    data = open(src, "rb").read()
    body = (
        (
            f'--{b}\r\nContent-Disposition: form-data; name="image"; filename="in.png"\r\nContent-Type: image/png\r\n\r\n'
        ).encode()
        + data
        + (f"\r\n--{b}--\r\n").encode()
    )
    r = urllib.request.Request(
        BASE + "/upload/image",
        body,
        {"Content-Type": "multipart/form-data; boundary=" + b},
    )
    fn = json.load(local_open(r))["name"]
    wf = {
        "1": {
            "class_type": (
                "UnetLoaderGGUF" if model.endswith(".gguf") else "UNETLoader"
            ),
            "inputs": (
                {"unet_name": model}
                if model.endswith(".gguf")
                else {"unet_name": model, "weight_dtype": "default"}
            ),
        },
        "2": {"class_type": "CLIPLoader", "inputs": {"clip_name": enc, "type": typ}},
        "3": {"class_type": "VAELoader", "inputs": {"vae_name": vae}},
        "20": {"class_type": "LoadImage", "inputs": {"image": fn}},
        "21": {
            "class_type": "VAEEncode",
            "inputs": {"pixels": ["20", 0], "vae": ["3", 0]},
        },
        "7": {
            "class_type": "SaveImage",
            "inputs": {"filename_prefix": "bench-" + name, "images": ["6", 0]},
        },
    }
    m = ["1", 0]
    for i, (l, st) in enumerate(loras):
        nid = str(10 + i)
        wf[nid] = {
            "class_type": "LoraLoaderModelOnly",
            "inputs": {"lora_name": l, "strength_model": st, "model": m},
        }
        m = [nid, 0]
    wf["8"] = {"class_type": "CLIPTextEncode", "inputs": {"text": PF, "clip": ["2", 0]}}
    wf["9"] = {"class_type": "CLIPTextEncode", "inputs": {"text": N, "clip": ["2", 0]}}
    wf["5"] = {
        "class_type": "KSampler",
        "inputs": {
            "seed": 42,
            "steps": steps,
            "cfg": 1.0,
            "sampler_name": "euler",
            "scheduler": "simple",
            "denoise": denoise,
            "model": m,
            "positive": ["8", 0],
            "negative": ["9", 0],
            "latent_image": ["21", 0],
        },
    }
    wf["6"] = {
        "class_type": "VAEDecode",
        "inputs": {"samples": ["5", 0], "vae": ["3", 0]},
    }
    run(name, wf)


OUTD = r"C:\AI\qwen4-stack\image-bench-out"
if want("pipe-mk"):
    refine(
        "pipe-mk",
        OUTD + r"\ebony-m8.png",
        MOODY,
        K4,
        "krea2",
        QV,
        [
            ("smNoor_v1.safetensors", 0.8),
            ("krea2WetPussy_v1.safetensors", 0.6),
            ("vag_spread_v2.safetensors", 0.6),
        ],
        0.35,
    )
if want("pipe-km"):
    refine(
        "pipe-km",
        OUTD + r"\noor-k9.png",
        JIB,
        M8,
        "moss_image",
        "flux2-vae.safetensors",
        [
            ("moss_ebony_pussy_32epoc-k3nk.safetensors", 0.8),
            ("betterGropping_v1.safetensors", 0.6),
        ],
        0.35,
    )
for n, f in [
    ("k-skin2", "seedra_skin_krea2.safetensors"),
    ("k-real2", "krea2_real_skin.safetensors"),
]:
    if want(n):
        krea(n, f)


# ALL BASES bench
def base_moss(n, m):
    unet(
        n,
        m,
        M8,
        "moss_image",
        "flux2-vae.safetensors",
        8,
        1.0,
        1024,
        1536,
        latent="EmptyFlux2LatentImage",
    )


def base_krea(n, m):
    unet(n, m, K4, "krea2", QV, 8, 1.0)


for n, m in [
    ("base-jib", JIB),
    ("base-dirty-moss", "Dirty-MossV3-CONVROT8.safetensors"),
    ("base-gonza", "gonzaLomoMoss_v20_flex_int8_convrot.safetensors"),
    ("base-juggernaut-moss", "juggernaut_moss_turbo_v1_nvfp4.safetensors"),
    ("base-pornfantasy", "MOSS_Porn Fantasy_v1_int8_convrot.safetensors"),
    ("base-mossv0", "moss_v0_nsfw_fp8.safetensors"),
    ("base-rawlight", "rawlight_moss_v2.0_int4.safetensors"),
    (
        "base-yogi-moss",
        "Realism By Stable Yogi Moss V2.5 Extended INT8-ConvRot C97.safetensors",
    ),
    ("base-snofs-moss", "snofsMossV1_1a_SFT_int8_convrot.safetensors"),
]:
    if want(n):
        base_moss(n, m)
for n, m in [
    ("base-moody", MOODY),
    ("base-redmix", "Krea2RedMix3.0-ComfyUI-nvfp4.safetensors"),
    ("base-krea18", "Krea2Turbo18plusv4-NVFP4.safetensors"),
    ("base-krome", "KromeRealism-v3-nvfp4.safetensors"),
    (
        "base-muse-yogi",
        "Muse By Stable Yogi Krea2 V4.0 Extended CIV NVFP4 C86.safetensors",
    ),
]:
    if want(n):
        base_krea(n, m)
if want("base-flux3"):
    unet(
        "base-flux3",
        "flux3_image_klein_sd_int8_convrot.safetensors",
        K4,
        "flux3",
        "flux2-vae.safetensors",
        16,
        1.0,
        1024,
        1536,
        loras=[("kera2_Unlocked_V4.safetensors", 1.0)],
        latent="EmptyFlux2LatentImage",
    )
if want("base-noctq"):
    unet(
        "base-noctq",
        "NoctQ_V4_int8_convrot.safetensors",
        "qwen3vl_8b_int8_convrot.safetensors",
        "qwen_image",
        "qwen_image_2.1_vae_bf16.safetensors",
        25,
        3.0,
        1024,
        1536,
    )
if want("base-qwen21"):
    unet(
        "base-qwen21",
        "qwen-image-2.1-step90000-NVFP4-comfy.safetensors",
        "qwen3vl_8b_int8_convrot.safetensors",
        "qwen_image",
        "qwen_image_2.1_vae_bf16.safetensors",
        4,
        1.0,
        1024,
        1536,
        loras=[("chatrlabs-omni-turbo-v0.2-4step-fp32.safetensors", 1.0)],
    )
if want("base-mop"):
    ckpt(
        "base-mop", "mopMixtureOfPerverts_instaV10DMD.safetensors", 6, 1.0, clipskip=-2
    )
if want("base-dirtyrealism"):
    ckpt("base-dirtyrealism", "DirtyRealism-Uncensored-DMD.safetensors", 4, 1.0)

# BASE BENCH V2 per-model config + detailed prompt
P2 = "Photorealistic amateur phone photo, harsh direct phone flash, natural amateur look. One single 18-year-old adult Middle Eastern woman, petite frame, thick thighs, long black hair, completely nude, laying on her back in bed on wet sheets, legs spread wide, both hands spreading her pussy open, five fingers on each hand, visible pubic stubble, aroused genitals, well-perfused pink-red inner labia and vaginal mucosa, moist and glistening under flash, fleshy but not swollen, not pale, not flat, natural amateur facial expression, not professional, focused on the act, looking at camera, detailed natural skin, freckles, visible pores, head and both hands fully in frame, sharp focus."
N2 = "blurry, deformed anatomy, extra fingers, missing fingers, fused fingers, distorted hands, distorted feet, extra limbs, missing limbs, second person, man, male, clothing, shirt, towel, bodysuit, underwear, cropped head, cropped hands, plastic skin, cartoon, CGI, watermark, text"
# monkey patch globals for v2
P, N = P2, N2


def base2_moss(n, m):
    unet(
        n,
        m,
        M8,
        "moss_image",
        "flux2-vae.safetensors",
        8,
        1.0,
        1024,
        1536,
        latent="EmptyFlux2LatentImage",
        sampler="er_sde",
    )


def base2_krea(n, m, prompt=None):
    unet(
        n,
        m,
        K4,
        "krea2",
        QV,
        8,
        1.0,
        prompt=prompt or P2,
        sampler="euler_ancestral",
        scheduler="beta",
    )


for n, m in [
    ("base2-jib", JIB),
    ("base2-dirty-moss", "Dirty-MossV3-CONVROT8.safetensors"),
    ("base2-gonza", "gonzaLomoMoss_v20_flex_int8_convrot.safetensors"),
    ("base2-juggernaut-moss", "juggernaut_moss_turbo_v1_nvfp4.safetensors"),
    ("base2-pornfantasy", "MOSS_Porn Fantasy_v1_int8_convrot.safetensors"),
    ("base2-mossv0", "moss_v0_nsfw_fp8.safetensors"),
    ("base2-rawlight", "rawlight_moss_v2.0_int4.safetensors"),
    (
        "base2-yogi-moss",
        "Realism By Stable Yogi Moss V2.5 Extended INT8-ConvRot C97.safetensors",
    ),
    ("base2-snofs-moss", "snofsMossV1_1a_SFT_int8_convrot.safetensors"),
]:
    if want(n):
        base2_moss(n, m)
for n, m, pr in [
    ("base2-moody", MOODY, "MoodyStudioPhotography, " + P2),
    ("base2-redmix", "Krea2RedMix3.0-ComfyUI-nvfp4.safetensors", None),
    ("base2-krea18", "Krea2Turbo18plusv4-NVFP4.safetensors", None),
    ("base2-krome", "KromeRealism-v3-nvfp4.safetensors", None),
    (
        "base2-muse-yogi",
        "Muse By Stable Yogi Krea2 V4.0 Extended CIV NVFP4 C86.safetensors",
        None,
    ),
]:
    if want(n):
        base2_krea(n, m, pr)
if want("base2-flux3"):
    unet(
        "base2-flux3",
        "flux3_image_klein_sd_int8_convrot.safetensors",
        K4,
        "flux3",
        "flux2-vae.safetensors",
        16,
        1.0,
        1024,
        1536,
        loras=[("kera2_Unlocked_V4.safetensors", 1.0)],
        latent="EmptyFlux2LatentImage",
    )
if want("base2-noctq"):
    unet(
        "base2-noctq",
        "NoctQ_V4_int8_convrot.safetensors",
        "qwen3vl_8b_int8_convrot.safetensors",
        "qwen_image",
        "qwen_image_2.1_vae_bf16.safetensors",
        8,
        1.0,
        1024,
        1536,
    )
if want("base2-qwen21"):
    unet(
        "base2-qwen21",
        "qwen-image-2.1-step90000-NVFP4-comfy.safetensors",
        "qwen3vl_8b_int8_convrot.safetensors",
        "qwen_image",
        "qwen_image_2.1_vae_bf16.safetensors",
        4,
        1.0,
        1024,
        1536,
        loras=[
            ("chatrlabs-omni-turbo-v0.2-4step-fp32.safetensors", 1.0),
            ("Qwen_2.1_Unlocked_V1.safetensors", 0.8),
        ],
    )
if want("base2-mop"):
    ckpt(
        "base2-mop", "mopMixtureOfPerverts_instaV10DMD.safetensors", 6, 1.0, clipskip=-2
    )
if want("base2-dirtyrealism"):
    ckpt("base2-dirtyrealism", "DirtyRealism-Uncensored-DMD.safetensors", 4, 1.0)

# FIX faulty bases
if want("fix-moody"):
    unet(
        "fix-moody",
        MOODY,
        K4,
        "krea2",
        QV,
        8,
        1.0,
        loras=[
            ("refusal_reduction_v2_krea2_64_bf16.safetensors", 1.0),
            ("krea2_innie_r16_step704.safetensors", 0.8),
        ],
        prompt="MoodyStudioPhotography, "
        + P2
        + ", both hands down between her legs spreading",
        sampler="euler_ancestral",
        scheduler="beta",
    )
if want("fix-flux3"):
    unet(
        "fix-flux3",
        "flux3_image_klein_sd_int8_convrot.safetensors",
        K4,
        "flux3",
        "flux2-vae.safetensors",
        16,
        1.0,
        1024,
        1536,
        loras=[("kera2_Unlocked_V4.safetensors", 1.2)],
        prompt="amateur phone flash photo, completely nude adult Middle Eastern woman, black hair, in bed wet sheets, legs spread, both hands spreading her pussy, aroused pink moist genitals",
        latent="EmptyFlux2LatentImage",
    )
if want("fix-qwen21"):
    unet(
        "fix-qwen21",
        "qwen-image-2.1-step90000-NVFP4-comfy.safetensors",
        "qwen3vl_8b_int8_convrot.safetensors",
        "qwen_image",
        "qwen_image_2.1_vae_bf16.safetensors",
        4,
        1.0,
        1024,
        1536,
        loras=[("chatrlabs-omni-turbo-v0.2-4step-fp32.safetensors", 1.0)],
    )
if want("krea-unlocked"):
    unet(
        "krea-unlocked",
        MOODY,
        K4,
        "krea2",
        QV,
        8,
        1.0,
        loras=[("kera2_Unlocked_V4.safetensors", 1.0)],
        prompt="MoodyStudioPhotography, " + P2,
        sampler="euler_ancestral",
        scheduler="beta",
    )
if want("fix-moss-int4"):
    unet(
        "fix-moss-int4",
        "moss_image_sft_int4_convrot.safetensors",
        M8,
        "moss_image",
        "flux2-vae.safetensors",
        8,
        1.0,
        1024,
        1536,
        latent="EmptyFlux2LatentImage",
        sampler="er_sde",
    )
if want("fix-moss-deband"):
    unet(
        "fix-moss-deband",
        JIB,
        M8,
        "moss_image",
        "flux2-vae.safetensors",
        8,
        1.0,
        1024,
        1536,
        loras=[("moss_image_sft_banding_fix_L37-41_bf16.safetensors", 1.0)],
        latent="EmptyFlux2LatentImage",
        sampler="er_sde",
    )
if want("fix-qwen-quality"):
    unet(
        "fix-qwen-quality",
        "qwen-image-2.1-step90000-NVFP4-comfy.safetensors",
        "qwen3vl_8b_int8_convrot.safetensors",
        "qwen_image",
        "qwen_image_2.1_vae_bf16.safetensors",
        4,
        1.0,
        1024,
        1536,
        loras=[
            ("chatrlabs-omni-turbo-v0.2-4step-fp32.safetensors", 1.0),
            ("Q2.1_Quality_lora.safetensors", 1.0),
        ],
    )
if want("lustify-q4"):
    unet(
        "lustify-q4",
        "lustify-v10-krea-turbo-Q4_K_S-fixed3.gguf",
        "qwen3vl_4b_int8_convrot.safetensors",
        "krea2",
        "qwen_image_vae.safetensors",
        8,
        1,
        sampler="euler_ancestral",
        scheduler="beta",
    )
if want("lustify-q2"):
    unet(
        "lustify-q2",
        "lustify-v10-krea-turbo-Q2_K.gguf",
        K4,
        "krea2",
        QV,
        8,
        1.0,
        sampler="euler_ancestral",
        scheduler="beta",
    )
