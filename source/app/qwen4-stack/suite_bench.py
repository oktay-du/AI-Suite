"""Opt-in single-case benchmarks. No write access to router profiles or presets."""

import argparse
import base64
import concurrent.futures
import contextlib
import json
import socket
import subprocess
import tempfile
import threading
import time
from pathlib import Path

import psutil
import suite_modes as modes
import suite_profiles as profiles
import suite_paths
from suite_prompt_router import size

HOME = Path(__file__).resolve().parent
CONFIG = HOME / "bench-only.json"
MAIN = modes.MAIN
VISION = "qwen4-vision"
PROMPT = "Name the largest planet in the solar system. Answer in one word."
CANCEL = threading.Event()
RUNNING = threading.Lock()


def catalog():
    data = json.loads(CONFIG.read_text("utf8"))
    if data.get("manual_only") is not True:
        raise ValueError("Bench requires manual selection")
    return data


def choices(data):
    return (
        [p["id"] for p in data["presets"]]
        + [m + "::baseline" for m in data["extra_baselines"]]
        + [
            "combo-" + str(i + 1) + " · " + " + ".join(names)
            for i, names in enumerate(data["combos"])
        ]
    )


def selection():
    """Keep the rest of the UI usable without the optional benchmark catalog."""
    try:
        cases = choices(catalog())
        if not cases or not all(isinstance(case, str) and case for case in cases):
            raise ValueError("No valid cases")
    except (OSError, ValueError, TypeError, KeyError, AttributeError) as exc:
        return (
            [],
            None,
            f"Benchmark unavailable · check bench-only.json ({type(exc).__name__}).",
        )
    preferred = "granite-1b::baseline"
    return (
        cases,
        preferred if preferred in cases else cases[0],
        (
            f"{len(cases)} cases. Choose one case with an idle router. "
            "No result becomes a default automatically."
        ),
    )


def resolve(data, case, mode):
    known = choices(data)
    if case not in known or mode not in ("omp", "lu"):
        raise ValueError("Unknown bench case or source profile")
    if case.startswith("combo-"):
        if mode != "omp":
            raise ValueError("Parallel combinations require OMP source profiles")
        names = data["combos"][int(case.split(" ")[0].split("-")[1]) - 1]
        return [resolve(data, n + "::baseline", mode)[0] for n in names]
    model, variant = case.split("::")
    source = data["profiles"][mode]
    row = dict(source[model])
    spec = data["variants"][variant]
    is_q4 = model in (MAIN, VISION)
    if variant == "vision_lora":
        if not is_q4:
            raise ValueError("No matching vision + LoRA profile for this architecture")
        row = dict(source[spec["vision_profile"]])
    elif variant == "mtp_balanced":
        if not row.get("spec-draft-model"):
            raise ValueError("No compatible MTP head")
        row.update(spec)
    elif variant == "dflash2_aggressive":
        if (
            not is_q4
            or not spec["draft_path"]
            or not Path(spec["draft_path"]).is_file()
        ):
            raise ValueError("No matching local DFlash2 draft configured")
        row.update(
            {"spec-type": spec["spec-type"], "spec-draft-model": spec["draft_path"]}
        )
    elif variant == "moe_cache_fit":
        if not is_q4:
            raise ValueError("No supported MoE cache on this profile")
        row.pop("moe-cache-mib", None)
        row.pop("moe-cache-cpu-share", None)
        row.update(spec)
    elif variant in ("cpu", "vulkan1"):
        if model == "ui-tars-7b" and variant == "vulkan1":
            raise ValueError("Known Intel Vulkan device loss for UI-TARS")
        row.update(spec)
        if "mmproj" in row:
            row["mmproj-device"] = row["device"]
            if variant == "cpu":
                row.pop("mmproj-device")
                row["mmproj-offload"] = "false"
        if "spec-draft-model" in row:
            row["spec-draft-device"] = row["device"]
            row["n-gpu-layers-draft"] = row["n-gpu-layers"]
        if is_q4 and variant == "cpu":
            for k in ("moe-cache-mib", "moe-cache-cpu-share", "cpu-moe"):
                row.pop(k, None)
    elif variant == "low_ram":
        for k, cap in [
            ("ctx-size", "ctx-cap"),
            ("ubatch-size", "ubatch-cap"),
            ("moe-cache-mib", "moe-cap"),
        ]:
            if k in row:
                row[k] = str(min(int(row[k]), spec[cap]))
    elif variant != "baseline":
        raise ValueError("No verified conversion of this preset to server arguments")
    # Vulkan1 is a historical preset name, not a stable adapter number.
    hw = modes.resources.devices()
    for k in ("device", "mmproj-device", "spec-draft-device"):
        if row.get(k, "").startswith("Vulkan"):
            row[k] = hw["intel"]
        elif row.get(k, "").startswith("CUDA"):
            row[k] = hw["rtx"]
    return [(model, row)]


def arguments(row):
    args = []
    for k, v in row.items():
        if k in ("load-on-startup", "sleep-idle-seconds"):
            continue
        if v == "false":
            if k == "mmproj-offload":
                args.append("--no-mmproj-offload")
            continue
        args.append("--" + k)
        if v != "true":
            args.append(str(v))
    return args


def preview(case, mode):
    try:
        data = catalog()
        selected = resolve(data, case, mode)
        lines = ["Bench only · unverified · seed " + str(data["seed"])]
        preset = next((p for p in data["presets"] if p["id"] == case), None)
        if (
            preset
            and preset.get("usb_A_case_id")
            and data.get("usb_A_measured_profile_catalog")
        ):
            measured = json.loads(
                Path(data["usb_A_measured_profile_catalog"]).read_text("utf8")
            )["profiles"][preset["usb_A_case_id"]]
            omit = {"load-on-startup", "sleep-idle-seconds", "verbosity", "log-colors"}

            def normal(row):
                return profiles.canonical(
                    {k: v for k, v in row.items() if k not in omit}
                )

            if len(selected) == 1 and normal(selected[0][1]) == normal(
                measured["settings"]
            ):
                lines[0] = (
                    f"Bench only · USB A {preset['usb_A_status']} · {preset['usb_A_quality']} · {preset['usb_A_decode_tok_s']} tok/s · seed {data['seed']}"
                )
            else:
                lines.append(
                    "USB A measurement exists for a different CUDA configuration; this selection is separately testable."
                )
        for name, row in selected:
            lines.append(
                f"{name} · {row['device']} · ctx {row['ctx-size']} · {Path(row['model']).name}"
            )
            base = data["profiles"][mode][name]
            diff = [
                k + "=" + str(row.get(k, "off"))
                for k in sorted(set(row) | set(base))
                if row.get(k) != base.get(k)
            ]
            if diff:
                lines.append("Overrides: " + ", ".join(diff))
            elif not case.endswith("::baseline") and len(selected) == 1:
                lines.append("Same parameters as baseline. No duplicate run.")
        if any(n == "qwen3-asr" for n, _ in selected):
            lines.append("Requires a short WAV via CLI --audio.")
        return "\n".join(lines)
    except Exception as exc:
        return "Unavailable · " + str(exc)


def check():
    if CANCEL.is_set():
        raise InterruptedError("Cancelled")
    modes.guard()
    if modes.residents(modes.registry()):
        raise modes.Busy("Router in use. Wait for idle or release on Start.")
    if psutil.virtual_memory().available < 4 * modes.GIB:
        raise modes.Busy("RAM reserve reached")


def budget(selected):
    if sum(row["device"].startswith("CUDA") for _, row in selected) > 1:
        raise modes.Busy("Only one NVIDIA chain is allowed")
    required = 5.0
    gpu = 0.0
    for name, row in selected:
        amount = size({"status": {"args": arguments(row)}})
        required += amount + 0.6
        if row["device"] == "CUDA0":
            gpu += 7.45 if name == MAIN else 6.9 if name == VISION else amount + 0.65
        if (
            name in (MAIN, VISION)
            and row["device"] == "CUDA0"
            and "moe-cache-fit" not in row
        ):
            required -= max(0, amount - 13.5)
    if required > psutil.virtual_memory().available / modes.GIB:
        raise modes.Busy(
            f"Insufficient RAM for this case including reserve ({required:.1f} GiB)"
        )
    if gpu and modes.free_cuda() < gpu:
        raise modes.Busy(f"Insufficient free NVIDIA memory ({gpu:.2f} GiB needed)")


@contextlib.contextmanager
def worker(name, row):
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    exe = suite_paths.llama_server()
    args = [
        str(exe),
        "--host",
        "127.0.0.1",
        "--port",
        str(port),
        "--alias",
        name,
    ] + arguments(row)
    with tempfile.TemporaryFile() as log:
        started = time.monotonic()
        proc = subprocess.Popen(
            args,
            cwd=exe.parent if exe.is_relative_to(suite_paths.APP) else suite_paths.APP,
            stdin=subprocess.DEVNULL,
            stdout=log,
            stderr=subprocess.STDOUT,
            creationflags=0x08000000,
        )
        try:
            while True:
                if proc.poll() is not None:
                    log.seek(0)
                    raise RuntimeError(
                        f"{name} exit {proc.returncode}: "
                        + log.read()[-440:].decode("utf8", "replace")
                    )
                if time.monotonic() - started > 120:
                    raise TimeoutError("Worker startup timed out")
                check()
                try:
                    if modes.fetch(port, "/health", timeout=1).get("status") == "ok":
                        break
                except OSError:
                    pass
                time.sleep(0.45)
            yield name, port, round(time.monotonic() - started, 2)
        finally:
            # Only this child belongs to this benchmark. Never stop the Suite router.
            if proc.poll() is None:
                proc.terminate()
            proc.wait(timeout=15)


def sample(handle, seed, prompt, audio):
    name, port, load = handle
    packet = {"model": name}
    if name == "qwen3-reranker":
        path = "/v1/rerank"
        packet.update(
            query=prompt,
            documents=["Jupiter is a gas giant.", "A violin has four strings."],
        )
    elif "embed" in name:
        path = "/v1/embeddings"
        packet.update(input=prompt)
    else:
        path = "/v1/chat/completions"
        text = prompt
        if name == "qwen3-asr":
            text = [
                {"type": "text", "text": "Transcribe this audio."},
                {
                    "type": "input_audio",
                    "input_audio": {"data": audio, "format": "wav"},
                },
            ]
        packet.update(
            messages=[{"role": "user", "content": text}],
            seed=seed,
            max_tokens=64,
            temperature=0,
        )
    t = time.monotonic()
    answer = modes.fetch(port, path, packet, timeout=100)
    seconds = round(time.monotonic() - t, 3)
    if "embed" in name:
        result = {"dimensions": len(answer["data"][0]["embedding"])}
    elif name == "qwen3-reranker":
        result = answer["results"]
    else:
        result = answer["choices"][0]["message"].get("content")
    if not result:
        raise RuntimeError("No usable response from " + name)
    return dict(
        model=name,
        load_s=load,
        request_s=seconds,
        result=result,
        timings=answer.get("timings", {}),
    )


def run(case, mode="omp", prompt=PROMPT, audio=None, notify=lambda message: None):
    data = catalog()
    selected = resolve(data, case, mode)
    if not prompt.strip() or len(prompt) > 4000:
        raise ValueError("Choose a short, non-empty task")
    if any(n == "qwen3-asr" for n, _ in selected):
        if (
            not audio
            or Path(audio).suffix.lower() != ".wav"
            or Path(audio).stat().st_size > 8 * 1024**2
        ):
            raise ValueError("ASR needs --audio with a short WAV (max 8 MiB)")
        audio = base64.b64encode(Path(audio).read_bytes()).decode("ascii")
    if (
        len(selected) == 1
        and not case.endswith("::baseline")
        and selected[0][1] == data["profiles"][mode][selected[0][0]]
    ):
        raise ValueError("Identical to baseline. Select baseline once.")
    if not RUNNING.acquire(False):
        raise modes.Busy("A bench is already running")
    CANCEL.clear()
    try:
        with modes.serial(timeout=0):
            modes.resources.publish(source="Benchmark", phase="isolated", profile=case)
            check()
            budget(selected)
            with contextlib.ExitStack() as stack:
                handles = []
                for name, row in selected:
                    check()
                    notify("Loading " + name + " · " + row["device"])
                    handles.append(stack.enter_context(worker(name, row)))
                notify("Running selected case")
                with concurrent.futures.ThreadPoolExecutor(
                    max_workers=len(handles)
                ) as pool:
                    jobs = [
                        pool.submit(sample, h, data["seed"], prompt, audio)
                        for h in handles
                    ]
                    try:
                        while not all(j.done() for j in jobs):
                            check()
                            time.sleep(0.35)
                        results = [j.result() for j in jobs]
                    finally:
                        stack.close()
            notify("Workers released")
            return {
                "case": case,
                "source": mode,
                "seed": data["seed"],
                "promoted": False,
                "results": results,
            }
    finally:
        RUNNING.release()


def cancel():
    if not RUNNING.locked():
        return "No benchmark running"
    CANCEL.set()
    return "Stopping benchmark workers"


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("case", nargs="?")
    cli.add_argument("--source", choices=["omp", "lu"], default="omp")
    cli.add_argument("--run", action="store_true")
    cli.add_argument("--prompt", default=PROMPT)
    cli.add_argument("--audio")
    opt = cli.parse_args()
    if opt.run and not opt.case:
        cli.error("One explicit case is required")
    if not opt.case:
        print("\n".join(choices(catalog())))
    elif not opt.run:
        print(preview(opt.case, opt.source))
    else:
        print(
            json.dumps(
                run(opt.case, opt.source, opt.prompt, opt.audio, print), indent=2
            )
        )
