#!/usr/bin/env python3
"""Lazy loader for side models on iGPU/CPU. Usage:
  model-loader.py embed|rerank|vision-igpu|vision-nvidia|stt <file> [lang]|tts <lang> <text>
Starts server on demand, reuses if port answers, stops after idle via --stop <name>.
"""

import socket
import subprocess
import sys
import time
from pathlib import Path

from suite_paths import APP, llama_server, model_path, plain, tool

WHISPER = Path("whisper.cpp/whisper-cli.exe")
PARAKEET = Path("whisper.cpp/parakeet-cli.exe")
MODELS = r"C:\AI\models"
SERVERS = {
    "embed": [
        "-m",
        MODELS + r"\embed\Qwen3-Embedding-0.6B-Q8_0.gguf",
        "--embedding",
        "--pooling",
        "last",
        "--device",
        "Vulkan1",
        "-ngl",
        "99",
        "--port",
        "8081",
        "-ub",
        "8192",
    ],
    "rerank": [
        "-m",
        MODELS + r"\embed\qwen3-reranker-0.6b-q8_0.gguf",
        "--embedding",
        "--pooling",
        "rank",
        "--device",
        "Vulkan1",
        "-ngl",
        "99",
        "--port",
        "8082",
    ],
    "vision-igpu": [
        "-m",
        MODELS + r"\vision\Qwen3.5-2B-heretic-Q4_K_M.gguf",
        "--mmproj",
        MODELS + r"\vision\mmproj-Qwen3.5-2B-heretic-Q8_0.gguf",
        "--device",
        "Vulkan1",
        "-ngl",
        "99",
        "--port",
        "8083",
        "-c",
        "8192",
    ],
    "vision-nvidia": [
        "-m",
        MODELS + r"\vision\Qwen3.5-2B-heretic-Q4_K_M.gguf",
        "--mmproj",
        MODELS + r"\vision\mmproj-Qwen3.5-2B-heretic-Q8_0.gguf",
        "--device",
        "CUDA0",
        "-ngl",
        "99",
        "--port",
        "8084",
        "-c",
        "8192",
    ],
}
PORTS = {"embed": 8081, "rerank": 8082, "vision-igpu": 8083, "vision-nvidia": 8084}
# STT routing by language: Parakeet Ultra = 25 EU langs (de/en/...), Whisper turbo = fa/ar/tr/rest
PARAKEET_LANGS = {
    "de",
    "en",
    "fr",
    "es",
    "it",
    "pt",
    "nl",
    "pl",
    "ru",
    "uk",
    "cs",
    "sk",
    "sl",
    "hr",
    "bg",
    "ro",
    "hu",
    "el",
    "da",
    "sv",
    "fi",
    "et",
    "lv",
    "lt",
    "mt",
}
PIPER_VOICES = {
    "de": "de_DE-thorsten-high",
    "tr": "tr_TR-dfki-medium",
    "fa": "fa_IR-amir-medium",
    "ar": "ar_JO-kareem-medium",
    "en": "en_US-lessac-medium",
}


def up(port):
    try:
        with socket.create_connection(("127.0.0.1", port), 1):
            return True
    except OSError:
        return False


def ensure(name):
    if up(PORTS[name]):
        print(f"{name} already running:{PORTS[name]}")
        return
    args = [model_path(value) for value in SERVERS[name]]
    subprocess.Popen([str(llama_server()), *args], creationflags=0x00000008)
    for _ in range(60):
        if up(PORTS[name]):
            print(f"{name} started:{PORTS[name]}")
            return
        time.sleep(1)
    sys.exit(f"{name} did not start")


def stt(path, lang="auto"):
    if lang in PARAKEET_LANGS:
        model, exe = MODELS + r"\stt\ggml-parakeet-ultra-q8_0.bin", PARAKEET
    else:
        model, exe = MODELS + r"\stt\ggml-large-v3-turbo-q5_0.bin", WHISPER
    model = model_path(model)
    exe = tool(exe, "SUITE_PARAKEET_CLI" if exe == PARAKEET else "SUITE_WHISPER_CLI")
    print("STT model:", model)
    subprocess.run([exe, "-m", model, "-f", path, "-l", lang, "-otxt"], check=False)


def tts(lang, text):
    if lang == "en":  # Kokoro natural English
        script = tool(Path("qwen4-stack/kokoro-tts.py"), "SUITE_KOKORO_SCRIPT")
        subprocess.run([sys.executable, str(script), text])
    else:
        voice = PIPER_VOICES.get(lang, PIPER_VOICES["de"])
        plain(APP / "archiv").mkdir(exist_ok=True)
        subprocess.run(
            [
                "piper",
                "--model",
                MODELS + rf"\tts\piper\{voice}.onnx",
                "--output_file",
                str(plain(APP / "archiv" / "tts-out.wav")),
            ],
            input=text.encode(),
            check=False,
        )
        print("Piper Stimme:", voice)


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd in SERVERS:
        ensure(cmd)
    elif cmd == "stt":
        stt(sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else "auto")
    elif cmd == "tts":
        tts(sys.argv[2], " ".join(sys.argv[3:]))
    elif cmd == "stop":
        subprocess.run(
            [
                "powershell",
                "-c",
                f"Get-NetTCPConnection -LocalPort {PORTS[sys.argv[2]]} | ForEach-Object {{ Stop-Process -Id $_.OwningProcess -Force }}",
            ]
        )
    else:
        sys.exit(__doc__)
