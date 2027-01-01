"""Local image stages with session-scoped cancellation and per-run provenance."""

import contextlib
import hashlib
import json
import os
import shutil
import subprocess
import tempfile
import time
import uuid
import zipfile
from pathlib import Path

import numpy as np
import suite_image_tail as tail
from PIL import Image
from suite_image_catalog import MUSCALER, REFINE

INVOKE = Path.home() / "Invoke/.venv"
POSE_ENV = INVOKE / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
COMFY_INPUT = Path.home() / "ComfyUI-Shared/input"
LABELS = {
    "anatomy_hand_fix": "Hands & anatomy",
    "face_fix": "Face detail",
    "intimate_fix": "Adult anatomy mask",
    "muscaler": "MuScaler 1.5×",
    "tile_refine": "Tile refinement",
    "blueforcer_dlss5_1_5x": "Blueforcer DLSS 1.5×",
    "downsample_1": "Linear-light Lanczos",
    "upscaleimage_ultra_hd_2x": "Ultra HD Deep RRDB 2×",
    "downsample_2": "Linear-light Lanczos",
    "hecer_dlss_depth_2x": "HECer DLSS 2× + depth",
    "downsample_3": "Linear-light Lanczos",
    "repixel_fine_detail_1x": "RePixel 1× · Fine Detail, faces and compression repair",
}
FILTERS = [k for k in LABELS if not k.startswith("downsample")]
BLUE = "blueforcer_dlss5_1_5x"
RRDB = "upscaleimage_ultra_hd_2x"
HECER = "hecer_dlss_depth_2x"
REPIX = "repixel_fine_detail_1x"
FIX = "anatomy_hand_fix"
FACE = "face_fix"
REGION = "intimate_fix"
LOCAL = (FIX, FACE, REGION)
CONTROLS = [
    "TTPLANET_Controlnet_Tile_realistic_v2_fp16.safetensors",
    "2vXpSwA7-anytest_v4-merged.safetensors",
]


def controls(ui, base):
    if ui._IMAGE_PROFILES.get(base, {}).get("family") != "SDXL":
        return []
    return [f for f in CONTROLS if ui._model_file("controlnet", f)]


YOLO_ENV = (
    Path(__file__).resolve().parent
    / ".venv-archive"
    / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
)
DETECTORS = Path(__file__).resolve().parents[1] / "models/comfyui/ultralytics"
HAND_ZIP = DETECTORS / "PitHandDetailer-v2-Test-v9c.zip"
SEGMENT = DETECTORS / "pussy_yolo11l-seg.pt"
HAND_HASH = "09e97f94d22ab6d997d02333f6304334b7d544cb3b3daccab67b3a144a81b952"
SEG_HASH = "8ca79171ac17d469213c20c328fdbd05395288c954248ef018b7fd1ce0df23ad"
TILE = "tile_refine"
DOWNS = {"downsample_1": BLUE, "downsample_2": RRDB, "downsample_3": HECER}

# Use the bundled full model. Never ask MediaPipe to download optional models.
MASK_SOURCE = """
import os,sys,cv2,numpy as np
import mediapipe as mp
im=cv2.imread(sys.argv[1])
im=cv2.cvtColor(im,cv2.COLOR_BGR2RGB)
h,w=im.shape[:2]
mask=np.zeros((h,w),np.uint8)
def point(l):
    return (round(l.x*w),round(l.y*h))
if sys.argv[3]=='face_fix':
    with mp.solutions.face_detection.FaceDetection(model_selection=1,min_detection_confidence=0.65) as detector:
        for face in detector.process(im).detections or []:
            box=face.location_data.relative_bounding_box
            center=(int((box.xmin+box.width/2)*w),int((box.ymin+box.height/2)*h))
            axes=(int(box.width*w*0.49),int(box.height*h*0.54))
            cv2.ellipse(mask,center,axes,0,0,360,255,-1)
    if np.any(mask):cv2.imwrite(sys.argv[2],cv2.GaussianBlur(mask,(13,13),3))
    sys.exit(0)
with mp.solutions.hands.Hands(static_image_mode=True,max_num_hands=4,min_detection_confidence=0.45) as hands:
    for hand in hands.process(im).multi_hand_landmarks or []:
        pts=np.array([point(a) for a in hand.landmark],np.int32)
        cv2.fillConvexPoly(mask,cv2.convexHull(pts),255)
with mp.solutions.pose.Pose(static_image_mode=True,model_complexity=1,min_detection_confidence=0.55) as pose:
    landmarks=pose.process(im).pose_landmarks
    if landmarks:
        lm=landmarks.landmark
        for a,b in [(15,19),(16,20),(27,31),(28,32),(13,13),(14,14),(25,25),(26,26)]:
            if min(lm[a].visibility,lm[b].visibility)>0.7:
                cv2.line(mask,point(lm[a]),point(lm[b]),255,max(6,round(min(w,h)*0.045)))
r=max(3,round(min(w,h)*0.012))
mask=cv2.dilate(mask,cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(r*2+1,r*2+1)))
if np.any(mask):cv2.imwrite(sys.argv[2],mask)
"""


SEG_SOURCE = """
import sys,cv2,numpy as np,os
from ultralytics import YOLO
im=cv2.imread(sys.argv[1])
mask=cv2.imread(sys.argv[2],0) if os.path.exists(sys.argv[2]) else np.zeros(im.shape[:2],np.uint8)
model=YOLO(sys.argv[3],task='segment')
assert model.names[0].lower()==sys.argv[4]
pred=model.predict(im,imgsz=640,device='cpu',conf=0.55,verbose=False,save=False)[0]
if pred.masks is not None:
    for poly in pred.masks.xy:
        cv2.fillPoly(mask,[poly.astype(np.int32)],255)
if np.any(mask):
    cv2.imwrite(sys.argv[2],cv2.GaussianBlur(mask,(9,9),2))
"""


def detect(src, target, mode):
    from suite_transport import python_worker_environment
    from suite_v3 import companion, private_environment

    safe_env = python_worker_environment(private_environment(os.environ))
    sources = []
    if mode in (FACE, FIX):
        companion(POSE_ENV, python=True)
        p = subprocess.run(
            [str(POSE_ENV), "-c", MASK_SOURCE, str(src), str(target), mode],
            env=safe_env,
            capture_output=True,
            timeout=60,
            creationflags=0x08000000 if os.name == "nt" else 0,
        )
        if not p.returncode:
            sources.append(
                "MediaPipe face" if mode == FACE else "MediaPipe hands and pose"
            )
    if mode in (FIX, REGION) and YOLO_ENV.exists():
        archive = HAND_ZIP if mode == FIX else SEGMENT
        expected = HAND_HASH if mode == FIX else SEG_HASH
        if (
            archive.is_file()
            and hashlib.sha256(archive.read_bytes()).hexdigest() == expected
        ):
            with tempfile.TemporaryDirectory(prefix="suite-mask-") as folder:
                model = archive
                if mode == FIX:
                    model = Path(folder) / "hand.pt"
                    with (
                        zipfile.ZipFile(archive) as z,
                        z.open("PitHandDetailer-v2-Test-v9c.pt") as stream,
                        model.open("wb") as dst,
                    ):
                        shutil.copyfileobj(stream, dst)
                companion(YOLO_ENV, python=True)
                env = dict(
                    safe_env,
                    YOLO_AUTOINSTALL="false",
                    YOLO_OFFLINE="true",
                    YOLO_CONFIG_DIR=folder,
                )
                p = subprocess.run(
                    [
                        str(YOLO_ENV),
                        "-c",
                        SEG_SOURCE,
                        str(src),
                        str(target),
                        str(model),
                        "hand" if mode == FIX else "pussy",
                    ],
                    env=env,
                    cwd=folder,
                    capture_output=True,
                    timeout=90,
                    creationflags=0x08000000 if os.name == "nt" else 0,
                )
                if not p.returncode:
                    sources.append(
                        "PitHandDetailer" if mode == FIX else "YOLO11 segmentation"
                    )
    if not sources:
        raise ValueError("No verified detector available")
    return sources


def stage_order(pipe):
    for row in pipe.build_stage_plan()[2:-1]:
        yield row["name"]
        if row["name"] == FIX:
            yield FACE
            yield REGION


def availability(ui, base):
    issues = {}
    if ui._IMAGE_PROFILES[base]["family"] not in REFINE:
        for n in (*LOCAL, TILE):
            issues[n] = "No verified refinement profile for this family"
    mp = INVOKE / "Lib/site-packages/mediapipe/modules"
    if not POSE_ENV.is_file() or not all(
        (mp / name).is_file()
        for name in [
            "pose_landmark/pose_landmark_full.tflite",
            "hand_landmark/hand_landmark_full.tflite",
        ]
    ):
        issues[FIX] = "Local landmark models missing"
    if (
        not POSE_ENV.is_file()
        or not (mp / "face_detection/face_detection_full_range_sparse.tflite").exists()
    ):
        issues[FACE] = "Face detector missing"
    if not YOLO_ENV.exists() or not SEGMENT.exists():
        issues[REGION] = "Segmentation weights or runtime missing"
    if not ui._model_file("upscale_models", MUSCALER):
        issues["muscaler"] = "Model file missing"
    runtime = ui._MODEL_ROOTS[-1].parent / "custom_nodes/ComfyUI-DLSS5-Enhancer/runtime"
    if not all(
        (runtime / name).is_file()
        for name in [
            "nvngx.dll",
            "dxgi.dll",
            "nvngx_dlss.dll",
            "nvngx_dlssnr.dll",
            "renodx-dlss5.addon64",
        ]
    ):
        issues[BLUE] = "Incomplete Blueforcer runtime"
    for key, probe in [
        (RRDB, tail.rr_issue),
        (HECER, tail.hecer_issue),
        (REPIX, tail.repixel_issue),
    ]:
        reason = probe()
        if reason:
            issues[key] = reason
    return issues


def describe(ui, base, enabled):
    issues = availability(ui, base)
    stages = stage_order(ui.MODULES["unified-image-pipeline"])
    lines = []
    for n in stages:
        key = DOWNS.get(n, n)
        state = (
            "Skip · " + issues[key]
            if key in issues
            else "Off"
            if key not in enabled
            else "Use detected mask"
            if key in LOCAL
            else "Ready"
        )
        if key == REPIX and key in enabled and key not in issues:
            state = "Detail 4/8, compression repair 50%, faces 80%, sharpen 0%. Separate denoise requires General and is skipped. May take several minutes."
        lines.append(f"| {LABELS[n]} | {state} |")
    if ui._IMAGE_PROFILES[base]["family"] == "Krea2":
        lines.append(
            "| Krea2 Tile Control | Skip · LLLite loader and apply nodes missing. Tile refinement can run independently. |"
        )
    return "| Finishing order | Availability |\n|---|---|\n" + "\n".join(lines)


def resize_linear(src, dst, size):
    with Image.open(src) as im:
        bands = []
        for chan in im.convert("RGB").split():
            a = np.asarray(chan, dtype=np.float32) / 255
            lin = np.where(a <= 0.04045, a / 12.92, ((a + 0.055) / 1.055) ** 2.4)
            out = np.asarray(
                Image.fromarray(lin).resize(size, Image.Resampling.LANCZOS)
            ).clip(0, 1)
            rgb = np.where(
                out <= 0.0031308, 12.92 * out, 1.055 * out ** (1 / 2.4) - 0.055
            )
            bands.append(Image.fromarray(np.rint(255 * rgb).astype(np.uint8)))
        Image.merge("RGB", bands).save(dst)


@contextlib.contextmanager
def link_input(path):
    # Shared input is on the same volume. Never duplicate large stage files.
    link = COMFY_INPUT / ("suite-" + uuid.uuid4().hex + ".png")
    os.link(path, link)
    try:
        yield link.name
    finally:
        link.unlink(missing_ok=True)


def node(kind, **inputs):
    return {"class_type": kind, "inputs": inputs}


def preview(graph, ref):
    graph["7"] = node("PreviewImage", images=ref)
    return graph


def axes(total, tile, overlap):
    offsets = [0]
    while offsets[-1] + tile < total:
        offsets.append(min(total - tile, offsets[-1] + tile - overlap))
    return offsets


def refine(ui, payload, source, size, mode, mask=None):
    opts = {**payload, "width": size[0], "height": size[1]}
    opts["prompt"] = (
        payload["anchor"]
        + ", "
        + (
            "preserve the pose, correct joint alignment and natural hand proportions"
            if mode == FIX
            else "preserve facial identity, expression and age, refine eyes and facial proportions"
            if mode == FACE
            else "preserve identity and pose, correct only the masked anatomical proportions"
            if mode == REGION
            else "preserve composition, improve fine surface detail"
            if mode == TILE
            else "preserve identity, pose and composition"
        )
    )
    opts["negative"] = (
        payload["negative"] + ", changed identity, changed pose, extra objects"
    )
    g, missing, _ = ui._worker_image_workflow(opts)
    if missing:
        raise ValueError("Missing files: " + ", ".join(missing))
    g["input"] = node("LoadImage", image=source)
    vae = g["6"]["inputs"]["vae"]
    sampler = g["5"]["inputs"]
    config = ui.MODULES["unified-image-pipeline"].STAGE_DEFAULT_CONFIG
    sampler["denoise"] = config.get(mode, {}).get("denoise", 0.35)
    if mode in LOCAL:
        if mode == FACE:
            sampler["denoise"] = 0.20
        g["mask"] = node("LoadImageMask", image=mask, channel="red")
        g["4"] = node("VAEEncode", pixels=["input", 0], vae=vae)
        g["noise"] = node("SetLatentNoiseMask", samples=["4", 0], mask=["mask", 0])
        sampler["latent_image"] = ["noise", 0]
        g["local"] = node(
            "ImageCompositeMasked",
            destination=["input", 0],
            source=["6", 0],
            x=0,
            y=0,
            resize_source=False,
            mask=["mask", 0],
        )
        return preview(g, ["local", 0])
    if mode != TILE:
        g["4"] = node("VAEEncode", pixels=["input", 0], vae=vae)
        return preview(g, ["6", 0])
    control = opts.get("tile_control")
    if control:
        if control not in controls(ui, opts["base"]):
            raise ValueError("Unverified tile control for this model")
        g["control"] = node("ControlNetLoader", control_net_name=control)
    del g["4"], g["5"], g["6"]
    tile = config[TILE]["tile"]
    overlap = config[TILE]["overlap"]
    w, h = size
    tw, th = min(w, tile), min(h, tile)
    prev = ["input", 0]
    for y in axes(h, th, overlap):
        for x in axes(w, tw, overlap):
            key = f"t{x}_{y}"
            g[key + "a"] = node(
                "ImageCrop", image=["input", 0], x=x, y=y, width=tw, height=th
            )
            g[key + "b"] = node("VAEEncode", pixels=[key + "a", 0], vae=vae)
            local = dict(sampler, latent_image=[key + "b", 0])
            if control:
                g[key + "net"] = node(
                    "ControlNetApplyAdvanced",
                    positive=sampler["positive"],
                    negative=sampler["negative"],
                    control_net=["control", 0],
                    image=[key + "a", 0],
                    strength=0.5,
                    start_percent=0.0,
                    end_percent=1.0,
                    vae=vae,
                )
                local.update(positive=[key + "net", 0], negative=[key + "net", 1])
            g[key + "c"] = node("KSampler", **local)
            g[key + "d"] = node("VAEDecode", samples=[key + "c", 0], vae=vae)
            g[key + "e"] = node("SolidMask", value=1.0, width=tw, height=th)
            g[key + "f"] = node(
                "FeatherMask",
                mask=[key + "e", 0],
                left=overlap if x else 0,
                top=overlap if y else 0,
                right=0,
                bottom=0,
            )
            g[key] = node(
                "ImageCompositeMasked",
                destination=prev,
                source=[key + "d", 0],
                x=x,
                y=y,
                resize_source=False,
                mask=[key + "f", 0],
            )
            prev = [key, 0]
    return preview(g, prev)


def scale_graph(ui, name, src, size):
    g = {"1": node("LoadImage", image=src)}
    if name == "muscaler":
        g["2"] = node("UpscaleModelLoader", model_name=MUSCALER)
        g["3"] = node("ImageUpscaleWithModel", upscale_model=["2", 0], image=["1", 0])
        g["4"] = node(
            "ImageScale",
            image=["3", 0],
            width=size[0],
            height=size[1],
            upscale_method="lanczos",
            crop="disabled",
        )
        return preview(g, ["4", 0])
    if name == HECER:
        from suite_apps import require_nodes

        graph = tail.hecer_graph(node, src)
        info = ui._comfy_get("/object_info/DLSS5EasyPipeline")
        require_nodes({"2": graph["2"]}, info)
        return graph
    if name != BLUE:
        raise ValueError("Unknown scaler")
    spec = ui._comfy_get("/object_info/DLSS5Settings")["DLSS5Settings"]["input"][
        "required"
    ]
    settings = {k: v[1]["default"] for k, v in spec.items()}
    settings["upscaling_mode"] = "1.5x (Quality)"
    g["2"] = node("DLSS5Settings", **settings)
    g["3"] = node(
        "DLSS5EnhanceImages",
        images=["1", 0],
        settings=["2", 0],
        verify_neural_rendering=True,
    )
    return preview(g, ["3", 0])


def commit(run, data):
    tmp = run / "manifest.tmp"
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), "utf8")
    tmp.replace(run / "manifest.json")


def preflight(ui, stages):
    """Validate the entire selection before creating a run or enqueuing any work."""
    if not stages:
        raise ValueError("Choose a base model.")
    for number, stage in enumerate(stages, 1):
        base = stage.get("base")
        if base not in ui._IMAGE_PROFILES:
            raise ValueError(f"Stage {number} has no installed model profile.")
        profile = ui._IMAGE_PROFILES[base]
        if number > 1 and profile["family"] not in REFINE:
            raise ValueError(f"Stage {number} has no supported refinement profile.")
        try:
            pairs = ui.STUDIO_CATALOG.validate(base, stage.get("loras"))
        except ValueError as exc:
            raise ValueError(f"Stage {number}: {exc}") from exc
        resources = [("loras", f) for f, _ in pairs]
        if "checkpoint" in profile:
            resources.append(("checkpoints", profile["checkpoint"]))
        else:
            resources.extend(
                [
                    (
                        "unet" if profile["family"] == "ZImage" else "diffusion_models",
                        profile["unet"],
                    ),
                    ("text_encoders", profile["encoder"]),
                    ("vae", profile["vae"]),
                ]
            )
            if profile.get("encoder2"):
                resources.append(("text_encoders", profile["encoder2"]))
        gone = ui._missing_files(resources)
        if gone:
            raise ValueError(f"Stage {number} is missing " + ", ".join(gone))


def graph_record(graph):
    """Capture the actual graph, including automatic edits, without copying prompt text."""

    def digest(text):
        return hashlib.sha256(text.encode("utf8")).hexdigest()

    tools = {}
    encodings = {}
    samplers = []
    for key, node in graph.items():
        kind = node["class_type"]
        values = node["inputs"]
        tools[kind] = tools.get(kind, 0) + 1
        if kind == "CLIPTextEncode":
            encodings[key] = digest(values["text"])
        if kind == "KSampler":
            row = {
                k: values[k]
                for k in (
                    "seed",
                    "steps",
                    "cfg",
                    "sampler_name",
                    "scheduler",
                    "denoise",
                )
            }
            if row not in samplers:
                samplers.append(row)
    return {
        "graph_sha256": digest(
            json.dumps(graph, sort_keys=True, separators=(",", ":"))
        ),
        "tools": tools,
        "text_sha256": encodings,
        "samplers": samplers,
    }


def process(ui, payload, stages, enabled, confirm):
    """Yield status, current prompt ID, completed run or None. No partial preview."""
    if not confirm:
        yield "Confirm generation first. Nothing was submitted.", "", None
        return
    try:
        from suite_image_brain import execution_plan

        requested = stages
        stages = execution_plan(ui.STUDIO_CATALOG, requested)
        preflight(ui, stages)
    except ValueError as exc:
        yield f"Preflight stopped · {exc}", "", None
        return
    if ui._gpu_locked() or not ui._port_open(8188):
        rec = ui._worker_queued(
            "image.generate",
            {**payload, "stages": requested, "filters": enabled},
            "GPU lock active or ComfyUI offline.",
        )
        yield rec["reason"], "", None
        return
    pipe = ui.MODULES["unified-image-pipeline"]
    issues = availability(ui, stages[-1]["base"])
    cfg = {
        **payload,
        "stages": stages,
        "requested_stages": requested,
        "filters": enabled,
    }
    run = pipe.create_run(
        uuid.uuid4().hex[:16],
        payload["prompt"],
        payload["tags"],
        cfg,
        root=pipe.RUN_ROOT,
        stages=[],
    )
    data = json.loads((run / "manifest.json").read_text("utf8"))
    data["learning_status"] = "processing"
    commit(run, data)
    current = None
    current_hash = None
    size = (payload["width"], payload["height"])
    prior = {}
    skipped = []
    steps = [
        ("native_generation" if i == 0 else "refine_" + str(i), stage)
        for i, stage in enumerate(stages)
    ]
    steps.extend((n, stages[-1]) for n in stage_order(pipe))
    try:
        for i, (name, stage) in enumerate(steps):
            base = stage["base"]
            model = ui._IMAGE_PROFILES[base]
            options = {**payload, **stage}
            triggers = [
                model.get("trigger", "")
                if payload.get("style_key", "").startswith("Realistic")
                else ""
            ]
            if "krea-detail-enhancer-exp.safetensors" in stage.get("loras", ""):
                triggers.append("enhance this image")
            for key in ("prompt", "anchor"):
                original = options.get(key, payload["prompt"])
                options[key] = ", ".join(
                    [
                        t
                        for t in triggers
                        if t and t.casefold() not in original.casefold()
                    ]
                    + [original]
                )
            title = LABELS.get(name, base)
            if name not in LABELS and stage.get("parts", 1) > 1:
                title += f" · pass {stage['part']}/{stage['parts']}"
            start = time.monotonic()
            entry = {
                "name": name,
                "base": base,
                "status": "pending",
                "input_size": list(size),
            }
            if name not in LABELS:
                entry.update(
                    {
                        k: stage[k]
                        for k in ("slot", "part", "parts", "lora_count", "addon_count")
                    }
                )
            data["stages"].append(entry)
            parent = DOWNS.get(name, name)
            if name in LABELS and parent not in enabled:
                entry["status"] = "off"
                continue
            if current is not None:
                entry["input_image"] = str(current)
                entry["input_sha256"] = current_hash
            yield f"{i + 1}/{len(steps)} · {title} …", "", None
            try:
                if parent in issues or (name in DOWNS and parent not in prior):
                    raise ValueError(
                        issues.get(parent, "Previous enhancement unavailable")
                    )
                if ui._gpu_locked():
                    raise InterruptedError(
                        "GPU lock active. No further jobs submitted."
                    )
                if name in DOWNS:
                    path = run / "stages" / f"{i:02d}-{name}.png"
                    goal = prior[parent]
                    if parent == RRDB:
                        goal = pipe._scale(goal, 4 / 3)
                    resize_linear(current, path, goal)
                    options = None
                elif name in (RRDB, REPIX):
                    import suite_modes as modes

                    if modes.residents(modes.registry()):
                        raise InterruptedError(
                            "Router model active. No new GPU filter submitted."
                        )
                    modes.guard()
                    path = run / "stages" / f"{i:02d}-{name}.png"
                    for elapsed in tail.external(
                        "rrdb" if name == RRDB else "repixel", current, path, entry
                    ):
                        if ui._gpu_locked():
                            raise InterruptedError(
                                "GPU lock active. Local filter stopped."
                            )
                        yield f"{title} · {elapsed} s", "", None
                else:
                    with contextlib.ExitStack() as ctx:
                        eta = pipe.DEFAULT_ETA_SECONDS.get(name, 35)
                        if current is None:
                            graph, missing, eta = ui._worker_image_workflow(options)
                            if missing:
                                raise ValueError("Missing files: " + ", ".join(missing))
                            entry["effective_prompt"] = options["prompt"]
                            preview(graph, ["6", 0])
                        else:
                            src = ctx.enter_context(link_input(current))
                            if name in ("muscaler", BLUE, HECER):
                                graph = scale_graph(
                                    ui,
                                    name,
                                    src,
                                    pipe._scale(size, 2.0 if name == HECER else 1.5),
                                )
                            else:
                                mask = None
                                if name in LOCAL:
                                    if name == REGION and not payload.get("adult"):
                                        raise ValueError("Adult mode is off")
                                    target = run / (name + "-mask.png")
                                    entry["detectors"] = detect(current, target, name)
                                    if not target.exists():
                                        raise ValueError("No matching region detected")
                                    mask = ctx.enter_context(link_input(target))
                                graph = refine(ui, options, src, size, name, mask)
                                if name == TILE and options.get("tile_control"):
                                    entry["controlnet"] = options["tile_control"]
                                entry["delta"] = graph["8"]["inputs"]["text"]
                                entry["denoise"] = (
                                    0.2
                                    if name == FACE
                                    else pipe.STAGE_DEFAULT_CONFIG.get(name, {}).get(
                                        "denoise", 0.35
                                    )
                                )
                        entry["execution"] = graph_record(graph)
                        path = None
                        pid = ""
                        for status, res, output in ui._run_comfy(
                            "image.generate", options, graph, eta, run / "stages"
                        ):
                            if res:
                                pid = res.get("prompt_id", pid)
                                entry["prompt_id"] = pid
                                if res["status"] in ("timeout", "cancelled", "queued"):
                                    raise InterruptedError(status)
                                if res["status"] == "failed":
                                    errors = [
                                        m[1].get("exception_message")
                                        for m in res.get("comfy_status", {}).get(
                                            "messages", []
                                        )
                                        if m[0] == "execution_error"
                                    ]
                                    raise ValueError(
                                        str(
                                            next((e for e in errors if e), None)
                                            or res.get("error")
                                            or status
                                        )[:250]
                                    )
                                if res["status"] == "done":
                                    path = Path(output)
                            yield f"{title} · {status}", pid, None
                        if not path:
                            raise ValueError("No stage image returned")
                with Image.open(path) as image:
                    new_size = image.size
                    image.verify()
                if name in (RRDB, HECER, REPIX, "muscaler", BLUE):
                    factor = 2 if name in (RRDB, HECER) else 1 if name == REPIX else 1.5
                    expected = size if factor == 1 else pipe._scale(size, factor)
                    if new_size != expected:
                        raise ValueError(
                            f"Unexpected size {new_size}, expected {expected}"
                        )
                with Path(path).open("rb") as handle:
                    current_hash = hashlib.file_digest(handle, "sha256").hexdigest()
                entry["output_sha256"] = current_hash
                if name in DOWNS.values():
                    prior[name] = size
                size = new_size
                current = path
                entry.update(status="done", image=str(path), output_size=list(size))
            except Exception as exc:
                if name not in LABELS or isinstance(exc, InterruptedError):
                    entry.update(status="incomplete", reason=str(exc))
                    raise
                entry.update(status="skipped", reason=str(exc))
                skipped.append(f"{title} · {exc}")
            finally:
                entry["seconds"] = round(time.monotonic() - start, 2)
                commit(run, data)
        data.update(learning_status="waiting_for_feedback", final=str(current))
        commit(run, data)
        yield f"Finished · {size[0]} × {size[1]} · {len(skipped)} skipped.", "", data
    except GeneratorExit:
        data["learning_status"] = "cancelled"
        commit(run, data)
        raise
    except Exception as exc:
        data["learning_status"] = "incomplete"
        commit(run, data)
        yield f"Pipeline stopped · {exc}", "", None
