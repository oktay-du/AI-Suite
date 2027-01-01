import json
import subprocess
import sys
import time
import urllib.request

from suite_transport import local_open
from suite_paths import llama_server, model_path

BASE = [
    "-ngl",
    "99",
    "-fa",
    "on",
    "-ctk",
    "q8_0",
    "-ctv",
    "q8_0",
    "--jinja",
    "--host",
    "127.0.0.1",
    "-t",
    "6",
    "--parallel",
    "1",
]
MODELS = {
    "qwen4": dict(port=8080, note="main, via Qwen4Stack.ps1", args=[]),
    "qwen4-bench": dict(
        port=8097,
        args=[
            "-m",
            r"C:\AI\models\llm\qwen4-35b-a3b\GSQ-RCO-IQ2_S\Swift-Qwen4-35B-A3B-Heretic-Cyber-GSQ-RCO-IQ2_S-Multilingual-Fix-00001-of-00002.gguf",
            "--mmproj",
            r"C:\AI\models\llm\qwen4-35b-a3b\mmproj-BF16.gguf",
            "--device",
            "CUDA0",
            "--split-mode",
            "none",
            "--mmproj-device",
            "Vulkan1",
            "--image-min-tokens",
            "512",
            "--image-max-tokens",
            "1024",
            "--lora",
            r"C:\AI\models\llm\qwen4-35b-a3b\loras\Qwen4-35B-A3B-omp-v3-lora-f16.gguf",
            "--spec-type",
            "draft-mtp",
            "--spec-draft-model",
            r"C:\AI\models\llm\qwen4-35b-a3b\loras\Qwen4-35B-A3B-omp-v3-mtp-Q4_K_M.gguf",
            "-ngld",
            "99",
            "--spec-draft-device",
            "CUDA0",
            "--spec-draft-n-max",
            "2",
            "--spec-draft-type-k",
            "q8_0",
            "--spec-draft-type-v",
            "q8_0",
            "-ot",
            "per_layer_token_embd=CPU",
            "--load-mode",
            "none",
            "--lazy-mode",
            "on",
            "--fit",
            "off",
            "--cpu-moe",
            "--moe-cache-mib",
            "2048",
            "--moe-cache-cpu-share",
            "0",
            "-tb",
            "6",
            "-b",
            "2048",
            "-ub",
            "1024",
            "-c",
            "49152",
            "--cache-ram",
            "768",
            "--temp",
            "0.6",
            "--top-p",
            "0.95",
            "--top-k",
            "20",
            "--reasoning-format",
            "deepseek",
            "--reasoning-budget",
            "2048",
        ],
    ),
    "endy-cyber": dict(
        port=8091,
        args=[
            "-m",
            r"C:\AI\models\bench\Endy-Qwen3.6-CyberSec-35B-A3B-Q3_K_M.gguf",
            "--mmproj",
            r"C:\AI\models\bench\Endy-Qwen3.6-CyberSec-mmproj-f16.gguf",
            "--device",
            "CUDA0",
            "--mmproj-device",
            "Vulkan1",
            "-c",
            "49152",
            "--cpu-moe",
            "--moe-cache-mib",
            "4096",
            "--moe-cache-cpu-share",
            "0.95",
            "-ub",
            "768",
            "--spec-type",
            "draft-mtp",
            "--spec-draft-n-max",
            "1",
            "--temp",
            "0.6",
            "--top-p",
            "0.95",
            "--top-k",
            "20",
            "--dry-multiplier",
            "0.8",
            "--dry-base",
            "1.75",
            "--dry-allowed-length",
            "2",
            "--repeat-penalty",
            "1.1",
            "--repeat-last-n",
            "512",
        ],
    ),
    "q36-userd": dict(
        port=8092,
        args=[
            "-m",
            r"C:\AI\models\lmstudio-best\userd\userd-Q36-35B-A3B-Q4_K_M\userd-Q36-35B-A3B-Q4_K_M.gguf",
            "--mmproj",
            r"C:\AI\models\lmstudio-best\userd\userd-Q36-35B-A3B-Q4_K_M\mmproj-userd-Q36-35B-A3B-Q4_K_M.gguf",
            "--device",
            "CUDA0",
            "--mmproj-device",
            "Vulkan1",
            "-c",
            "65536",
            "--cpu-moe",
            "--moe-cache-mib",
            "5120",
            "--moe-cache-cpu-share",
            "0.95",
            "-ub",
            "768",
            "--temp",
            "0.6",
            "--top-p",
            "0.95",
            "--top-k",
            "20",
        ],
    ),
    "qwen38-9b": dict(
        port=8093,
        args=[
            "-m",
            r"C:\AI\models\llm\mradermacher\Qwen3.8-9B-Distill-uncensored-heretic-GGUF\Qwen3.8-9B-Distill-uncensored-heretic.Q4_K_M.gguf",
            "--mmproj",
            r"C:\AI\models\llm\mradermacher\Qwen3.8-9B-Distill-uncensored-heretic-GGUF\Qwen3.8-9B-Distill-uncensored-heretic.mmproj-Q8_0.gguf",
            "--device",
            "CUDA0",
            "--mmproj-device",
            "Vulkan1",
            "-c",
            "65536",
            "--spec-type",
            "draft-mtp",
            "--spec-draft-n-max",
            "3",
            "--cache-ram",
            "2048",
            "-ub",
            "2048",
            "-b",
            "2048",
            "--temp",
            "0.6",
            "--top-p",
            "0.95",
            "--top-k",
            "20",
        ],
    ),
    "ornith-9b": dict(
        port=8094,
        args=[
            "-md",
            r"C:\AI\models\bench\Ornith-1.5-9B-DFlash-Q4_K_M.gguf",
            "--spec-type",
            "draft-dflash",
            "--spec-draft-n-max",
            "4",
            "-m",
            r"C:\AI\models\llm\mradermacher\Ornith-1.5-9B-uncensored-GGUF\Ornith-1.5-9B-uncensored.Q4_K_M.gguf",
            "--mmproj",
            r"C:\AI\models\llm\mradermacher\Ornith-1.5-9B-uncensored-GGUF\mmproj-Ornith-1.5-9B-uncensored.Q4_K_M.gguf",
            "--device",
            "CUDA0",
            "--mmproj-device",
            "Vulkan1",
            "-c",
            "49152",
            "--temp",
            "0.6",
            "--top-p",
            "0.95",
            "--top-k",
            "20",
            "--presence-penalty",
            "0",
        ],
    ),
    "vision-2b": dict(
        port=8083,
        args=[
            "-m",
            r"C:\AI\models\vision\Qwen3.5-2B-heretic-Q4_K_M.gguf",
            "--mmproj",
            r"C:\AI\models\vision\mmproj-Qwen3.5-2B-heretic-Q8_0.gguf",
            "--device",
            "Vulkan1",
            "-c",
            "8192",
            "--temp",
            "0.6",
            "--top-p",
            "0.95",
            "--top-k",
            "20",
        ],
    ),
    "lfm25-vl": dict(
        port=8095,
        args=[
            "-m",
            r"C:\AI\models\llm\ai-suite\lfm25-vl-3b-q4\LFM2.5-VL-3B-Q4_K_M.gguf",
            "--mmproj",
            r"C:\AI\models\llm\ai-suite\lfm25-vl-3b-q4\mmproj-LFM2.5-VL-3B-Q8_0.gguf",
            "--device",
            "Vulkan1",
            "-c",
            "8192",
            "--temp",
            "0.6",
        ],
    ),
    "minicpm-2b": dict(
        port=8096,
        args=[
            "-m",
            r"C:\AI\models\llm\ai-suite\minicpm5-2b-abliterated-q4\MiniCPM5-2B-abliterated-Q4_K_M.gguf",
            "--device",
            "Vulkan1",
            "-c",
            "8192",
            "--temp",
            "0.6",
            "--top-p",
            "0.95",
        ],
    ),
    "embed": dict(
        port=8081,
        args=[
            "-m",
            r"C:\AI\models\embed\Qwen3-Embedding-0.6B-Q8_0.gguf",
            "--embedding",
            "--pooling",
            "last",
            "--device",
            "Vulkan1",
            "-ub",
            "8192",
            "-c",
            "8192",
        ],
    ),
    "rerank": dict(
        port=8082,
        args=[
            "-m",
            r"C:\AI\models\embed\qwen3-reranker-0.6b-q8_0.gguf",
            "--embedding",
            "--pooling",
            "rank",
            "--device",
            "Vulkan1",
            "-c",
            "8192",
        ],
    ),
}


def mem():
    vram = None
    try:
        out = (
            subprocess.check_output(
                [
                    "nvidia-smi",
                    "--query-gpu=memory.used,memory.free,memory.total",
                    "--format=csv,noheader,nounits",
                ],
                text=True,
                timeout=10,
            )
            .strip()
            .splitlines()[0]
        )
        u, f, t = [int(x) for x in out.split(",")]
        vram = {"vram_used_mib": u, "vram_free_mib": f, "vram_total_mib": t}
    except Exception as e:
        vram = {"vram_error": str(e)}
    ram = {}
    try:
        import ctypes

        class MS(ctypes.Structure):
            _fields_ = [
                ("dwLength", ctypes.c_ulong),
                ("dwMemoryLoad", ctypes.c_ulong),
                ("ullTotalPhys", ctypes.c_ulonglong),
                ("ullAvailPhys", ctypes.c_ulonglong),
                ("ullTotalPageFile", ctypes.c_ulonglong),
                ("ullAvailPageFile", ctypes.c_ulonglong),
                ("ullTotalVirtual", ctypes.c_ulonglong),
                ("ullAvailVirtual", ctypes.c_ulonglong),
                ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
            ]

        ms = MS()
        ms.dwLength = ctypes.sizeof(MS)
        ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(ms))
        ram = {
            "ram_total_gb": round(ms.ullTotalPhys / 2**30, 1),
            "ram_free_gb": round(ms.ullAvailPhys / 2**30, 1),
            "ram_used_gb": round((ms.ullTotalPhys - ms.ullAvailPhys) / 2**30, 1),
            "ram_load_pct": ms.dwMemoryLoad,
        }
    except Exception as e:
        ram = {"ram_error": str(e)}
    return {**vram, **ram}


def alive(port):
    try:
        local_open(f"http://127.0.0.1:{port}/health", timeout=2)
        return True
    except Exception:
        return False


def start(name):
    m = MODELS[name]
    if alive(m["port"]):
        print(name, "already up", m["port"])
        return
    args = [model_path(value) for value in m["args"]]
    cmd = [str(llama_server())] + BASE + args + ["--port", str(m["port"]), "--alias", name]
    subprocess.Popen(cmd, creationflags=0x00000008)
    for _ in range(120):
        if alive(m["port"]):
            print(name, "up", m["port"])
            return
        time.sleep(2)
    print(name, "FAILED to start")


def stop(name):
    port = MODELS[name]["port"]
    subprocess.run(
        [
            "powershell",
            "-NoProfile",
            "-Command",
            f"Get-NetTCPConnection -LocalPort {port} -State Listen -ErrorAction SilentlyContinue | ForEach-Object {{ Stop-Process -Id $_.OwningProcess -Force }}",
        ]
    )
    print(name, "stopped")


def bench(name):
    print(name, "mem_before", json.dumps(mem()), flush=True)
    start(name)
    port = MODELS[name]["port"]
    print(name, "mem_loaded", json.dumps(mem()), flush=True)

    def run(mt):
        body = json.dumps(
            {
                "model": name,
                "messages": [
                    {
                        "role": "user",
                        "content": "Write a Python function to find all prime numbers up to 1000.",
                    }
                ],
                "max_tokens": mt,
                "temperature": 0.6,
            }
        ).encode()
        t = time.time()
        req = urllib.request.Request(
            f"http://127.0.0.1:{port}/v1/chat/completions",
            body,
            {"Content-Type": "application/json"},
        )
        r = json.load(local_open(req, timeout=600))
        return r, time.time() - t

    run(50)  # warmup: fills moe-cache/KV
    r, dt = run(300)
    u = r.get("usage", {})
    tm = r.get("timings", {})
    print(name, "mem_after_bench", json.dumps(mem()), flush=True)
    print(
        name,
        json.dumps(
            {
                "sec": round(dt, 1),
                "tokens": u.get("completion_tokens"),
                "tok_s": round(u.get("completion_tokens", 0) / dt, 1) if dt else 0,
                "decode_tok_s": round(tm.get("predicted_per_second", 0), 1),
                "prefill_tok_s": round(tm.get("prompt_per_second", 0), 1),
            }
        ),
    )


VARIANTS = {
    "qwen4-bench": {
        "vision": [
            ("ini-cache1280-share0", {}),
            ("cache2048", {"--moe-cache-mib": "2048"}),
            ("cache2560", {"--moe-cache-mib": "2560"}),
            (
                "cache2048-share95",
                {"--moe-cache-mib": "2048", "--moe-cache-cpu-share": "0.95"},
            ),
            ("ub2048", {"-ub": "2048"}),
            ("spec-n3", {"--spec-draft-n-max": "3"}),
        ],
        "novision": [
            ("ini-cache1280-share0", {}),
            ("cache2048", {"--moe-cache-mib": "2048"}),
            ("cache3072", {"--moe-cache-mib": "3072"}),
            ("cache4096", {"--moe-cache-mib": "4096"}),
            (
                "cache3072-share95",
                {"--moe-cache-mib": "3072", "--moe-cache-cpu-share": "0.95"},
            ),
            ("cache3072-ub2048", {"--moe-cache-mib": "3072", "-ub": "2048"}),
            (
                "cache3072-spec-n3",
                {"--moe-cache-mib": "3072", "--spec-draft-n-max": "3"},
            ),
            ("ctx64k-cache2048", {"-c": "65536", "--moe-cache-mib": "2048"}),
            (
                "moe-cache-fit",
                {
                    "--moe-cache-fit": "",
                    "--moe-cache-mib": None,
                    "--moe-cache-cpu-share": None,
                },
            ),
            (
                "cache2560-spec-n3",
                {"--moe-cache-mib": "2560", "--spec-draft-n-max": "3"},
            ),
            (
                "cache2048-spec-n3",
                {"--moe-cache-mib": "2048", "--spec-draft-n-max": "3"},
            ),
        ],
    },
    "endy-cyber": {
        "vision": [
            ("ncmoe37-cache512", {}),
            ("ncmoe31", {"--n-cpu-moe": "31"}),
            ("ncmoe28", {"--n-cpu-moe": "28"}),
            (
                "cmoe-cache3072-share95",
                {
                    "--n-cpu-moe": None,
                    "--cpu-moe": "",
                    "--moe-cache-mib": "3072",
                    "--moe-cache-cpu-share": "0.95",
                },
            ),
        ],
        "novision": [
            ("ncmoe28", {"--n-cpu-moe": "28"}),
            ("ncmoe25", {"--n-cpu-moe": "25"}),
            ("ncmoe22", {"--n-cpu-moe": "22"}),
            (
                "cmoe-cache4096-share95",
                {
                    "--n-cpu-moe": None,
                    "--cpu-moe": "",
                    "--moe-cache-mib": "4096",
                    "--moe-cache-cpu-share": "0.95",
                },
            ),
            ("ctx64k-ncmoe28", {"-c": "65536", "--n-cpu-moe": "28"}),
            ("loadnone-ncmoe25", {"--n-cpu-moe": "25", "--load-mode": "none"}),
        ],
    },
    "q36-userd": {
        "vision": [
            ("ncmoe37-cache512", {}),
            ("ncmoe31", {"--n-cpu-moe": "31"}),
            (
                "cmoe-cache3072-share95",
                {
                    "--n-cpu-moe": None,
                    "--cpu-moe": "",
                    "--moe-cache-mib": "3072",
                    "--moe-cache-cpu-share": "0.95",
                },
            ),
        ],
        "novision": [
            ("ncmoe31", {"--n-cpu-moe": "31"}),
            ("ncmoe28", {"--n-cpu-moe": "28"}),
            ("ncmoe25", {"--n-cpu-moe": "25"}),
            (
                "cmoe-cache4096-share95",
                {
                    "--n-cpu-moe": None,
                    "--cpu-moe": "",
                    "--moe-cache-mib": "4096",
                    "--moe-cache-cpu-share": "0.95",
                },
            ),
            ("ctx64k-ncmoe31", {"-c": "65536", "--n-cpu-moe": "31"}),
        ],
    },
    "qwen38-9b": {
        "vision": [
            ("mtp3-ctx32k", {}),
            ("mtp2", {"--spec-draft-n-max": "2"}),
            ("mtp4", {"--spec-draft-n-max": "4"}),
            ("nomtp", {"--spec-type": None, "--spec-draft-n-max": None}),
        ],
        "novision": [
            ("mtp3-ctx32k", {}),
            ("mtp3-ctx64k", {"-c": "65536"}),
            ("mtp4-ctx64k", {"-c": "65536", "--spec-draft-n-max": "4"}),
            ("mtp3-ctx96k", {"-c": "98304"}),
        ],
    },
    "ornith-9b": {
        "vision": [("ctx32k", {}), ("ctx16k", {"-c": "16384"})],
        "novision": [
            ("ctx32k", {}),
            ("ctx64k", {"-c": "65536"}),
            ("ctx96k", {"-c": "98304"}),
        ],
    },
}


def apply_override(args, ov):
    args = list(args)
    if "--n-cpu-moe" in ov and ov["--n-cpu-moe"]:
        for k in ("--cpu-moe", "--moe-cache-cpu-share"):
            if k in args:
                i = args.index(k)
                del args[i : i + (1 if k == "--cpu-moe" else 2)]
        if "--moe-cache-mib" in args:
            i = args.index("--moe-cache-mib")
            args[i + 1] = "512"
    for k, v in ov.items():
        if k in args:
            i = args.index(k)
            if v is None:
                del args[i : i + 2]
            elif v == "":
                args[i] = k
            else:
                args[i + 1] = v
        elif v is not None:
            args.append(k)
            if v != "":
                args.append(v)
    return args


def tune(name):
    base = dict(MODELS[name])
    for vision in [True, False] if "--mmproj" in base["args"] else [False]:
        for label, ov in VARIANTS[name]["vision" if vision else "novision"]:
            args = apply_override(base["args"], ov)
            if not vision:
                for k in ("--mmproj", "--mmproj-device"):
                    if k in args:
                        i = args.index(k)
                        del args[i : i + 2]
            MODELS[name] = dict(base, args=args)
            print(
                "===", name, label, "vision" if vision else "novision", ov, flush=True
            )
            try:
                bench(name)
            except Exception as e:
                print(name, label, "ERROR", e)
            stop(name)
            time.sleep(3)
    MODELS[name] = base


VARIANTS2 = {
    "endy-cyber": [
        ("cache4096-share95", {}),
        ("cache5120", {"--moe-cache-mib": "5120"}),
        ("cache5632", {"--moe-cache-mib": "5632"}),
        ("cache6144", {"--moe-cache-mib": "6144"}),
        (
            "cache5632-share85",
            {"--moe-cache-mib": "5632", "--moe-cache-cpu-share": "0.85"},
        ),
        ("cache5120-ctx64k", {"--moe-cache-mib": "5120", "-c": "65536"}),
    ],
    "q36-userd": [
        ("cache4096-share95", {}),
        ("cache5120", {"--moe-cache-mib": "5120"}),
        ("cache5632", {"--moe-cache-mib": "5632"}),
        ("cache6144", {"--moe-cache-mib": "6144"}),
        (
            "cache5632-share85",
            {"--moe-cache-mib": "5632", "--moe-cache-cpu-share": "0.85"},
        ),
        ("cache5120-ctx64k", {"--moe-cache-mib": "5120", "-c": "65536"}),
    ],
    "qwen38-9b": [
        ("ctx64k-mtp3", {}),
        ("ctx80k", {"-c": "81920"}),
        ("ctx64k-kvf16", {"-ctk": "f16", "-ctv": "f16"}),
        ("ctx64k-ub1024", {"-ub": "1024"}),
        ("ctx64k-ub2048", {"-ub": "2048"}),
        ("ctx64k-mtp3-pcache", {"--cache-ram": "2048"}),
    ],
    "ornith-9b": [
        ("ctx64k", {}),
        (
            "dflash-n4",
            {
                "-md": r"C:\AI\models\bench\Ornith-1.5-9B-DFlash-Q4_K_M.gguf",
                "--spec-type": "draft-dflash",
                "--spec-draft-n-max": "4",
            },
        ),
        (
            "dflash-n7",
            {
                "-md": r"C:\AI\models\bench\Ornith-1.5-9B-DFlash-Q4_K_M.gguf",
                "--spec-type": "draft-dflash",
                "--spec-draft-n-max": "7",
            },
        ),
        (
            "dflash-n15",
            {
                "-md": r"C:\AI\models\bench\Ornith-1.5-9B-DFlash-Q4_K_M.gguf",
                "--spec-type": "draft-dflash",
                "--spec-draft-n-max": "15",
            },
        ),
        (
            "dflash-n7-ctx32k",
            {
                "-c": "32768",
                "-md": r"C:\AI\models\bench\Ornith-1.5-9B-DFlash-Q4_K_M.gguf",
                "--spec-type": "draft-dflash",
                "--spec-draft-n-max": "7",
            },
        ),
    ],
}


def tune2(name):
    base = dict(MODELS[name])
    for label, ov in VARIANTS2[name]:
        args = apply_override(base["args"], ov)
        for k in ("--mmproj", "--mmproj-device"):
            if k in args:
                i = args.index(k)
                del args[i : i + 2]
        MODELS[name] = dict(base, args=args)
        print("===", name, label, "novision", ov, flush=True)
        try:
            bench(name)
        except Exception as e:
            print(name, label, "ERROR", e)
        stop(name)
        time.sleep(3)
    MODELS[name] = base


VARIANTS3 = {
    "endy-cyber": [
        ("cache4096-share95", {}),
        ("share0", {"--moe-cache-cpu-share": "0"}),
        ("share50", {"--moe-cache-cpu-share": "0.5"}),
        ("ub2048-b2048", {"-ub": "2048", "-b": "2048"}),
        ("ub2048-share0", {"-ub": "2048", "-b": "2048", "--moe-cache-cpu-share": "0"}),
        (
            "moe-cache-fit",
            {
                "--moe-cache-fit": "",
                "--moe-cache-mib": None,
                "--moe-cache-cpu-share": None,
            },
        ),
        ("kvq4-cache5120", {"-ctk": "q4_0", "-ctv": "q4_0", "--moe-cache-mib": "5120"}),
        ("spec-off", {"--spec-type": None, "--spec-draft-n-max": None}),
        ("spec-n1", {"--spec-draft-n-max": "1"}),
        ("spec-n3", {"--spec-draft-n-max": "3"}),
        ("threads8", {"-t": "8"}),
        ("loadnone-cmoe", {"--load-mode": "none"}),
    ],
    "q36-userd": [
        ("cache5120-ctx64k", {}),
        ("cache5120-share90", {"--moe-cache-cpu-share": "0.90"}),
        ("cache5632-ctx64k", {"--moe-cache-mib": "5632"}),
    ],
    "qwen38-9b": [
        ("ctx64k-pcache", {}),
        ("pcache-ub2048", {"-ub": "2048", "-b": "2048"}),
        ("pcache-kvf16", {"-ctk": "f16", "-ctv": "f16"}),
        (
            "pcache-ub2048-kvf16",
            {"-ub": "2048", "-b": "2048", "-ctk": "f16", "-ctv": "f16"},
        ),
        ("spec-n2", {"--spec-draft-n-max": "2"}),
        ("threads8", {"-t": "8"}),
        ("kvq4-ctx96k", {"-ctk": "q4_0", "-ctv": "q4_0", "-c": "98304"}),
    ],
    "ornith-9b": [
        ("dflash-n4-ctx56k", {}),
        ("dflash-n4-ctx48k", {"-c": "49152"}),
        ("dflash-n4-ctx32k", {"-c": "32768"}),
        ("dflash-n3-ctx56k", {"--spec-draft-n-max": "3"}),
        ("dflash-n5-ctx56k", {"--spec-draft-n-max": "5"}),
        ("dflash-n4-ctx56k-ub2048", {"-ub": "2048", "-b": "2048"}),
    ],
}


def tune3(name):
    base = dict(MODELS[name])
    for label, ov in VARIANTS3[name]:
        args = apply_override(base["args"], ov)
        for k in ("--mmproj", "--mmproj-device"):
            if k in args:
                i = args.index(k)
                del args[i : i + 2]
        MODELS[name] = dict(base, args=args)
        print("===", name, label, "novision", ov, flush=True)
        try:
            bench(name)
        except Exception as e:
            print(name, label, "ERROR", e)
        stop(name)
        time.sleep(3)
    MODELS[name] = base


VARIANTS4 = {
    "qwen4-bench": [
        ("cache2048-vision-repeat", {}, True),
        ("cache2048-spec-n3-vision", {"--spec-draft-n-max": "3"}, True),
        ("cache2304-vision", {"--moe-cache-mib": "2304"}, True),
        ("cache2048-ctx64k-vision", {"-c": "65536"}, True),
        (
            "cache2560-spec-n3-novision",
            {"--moe-cache-mib": "2560", "--spec-draft-n-max": "3"},
            False,
        ),
        ("cache2048-spec-n3-novision", {"--spec-draft-n-max": "3"}, False),
        (
            "cache3072-spec-n3-novision-repeat",
            {"--moe-cache-mib": "3072", "--spec-draft-n-max": "3"},
            False,
        ),
    ],
}


def tune4(name):
    base = dict(MODELS[name])
    for label, ov, vision in VARIANTS4[name]:
        args = apply_override(base["args"], ov)
        if not vision:
            for k in ("--mmproj", "--mmproj-device"):
                if k in args:
                    i = args.index(k)
                    del args[i : i + 2]
        MODELS[name] = dict(base, args=args)
        print("===", name, label, "vision" if vision else "novision", ov, flush=True)
        try:
            bench(name)
        except Exception as e:
            print(name, label, "ERROR", e)
        stop(name)
        time.sleep(3)
    MODELS[name] = base


def combo(name):
    print("combo: vision-2b on iGPU +", name, "novision on NVIDIA", flush=True)
    start("vision-2b")
    print("mem with vision-2b", json.dumps(mem()), flush=True)
    base = dict(MODELS[name])
    args = list(base["args"])
    for k in ("--mmproj", "--mmproj-device"):
        if k in args:
            i = args.index(k)
            del args[i : i + 2]
    MODELS[name] = dict(base, args=args)
    try:
        bench(name)
    except Exception as e:
        print(name, "combo ERROR", e)
    stop(name)
    stop("vision-2b")
    MODELS[name] = base


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "list":
        for n, m in MODELS.items():
            print(n, m["port"], "UP" if alive(m["port"]) else "down", m.get("note", ""))
    elif cmd in ("start", "stop", "bench", "tune", "combo", "tune2", "tune3", "tune4"):
        globals()[cmd](sys.argv[2])
    elif cmd == "bench-all":
        for n in sys.argv[2:]:
            bench(n)
            stop(n)
            time.sleep(3)
