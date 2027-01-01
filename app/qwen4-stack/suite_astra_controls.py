"""CPU-only control models. Invoked in a disposable process for each source check."""

import json
import os
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parents[1] / "models"
os.environ["HF_HUB_OFFLINE"] = "1"
os.environ["TRANSFORMERS_OFFLINE"] = "1"
os.environ["HF_HUB_CACHE"] = str(BASE / "huggingface/hub")
os.environ["CUDA_VISIBLE_DEVICES"] = ""


def guard(text):
    import numpy as np
    import onnxruntime as ort
    from tokenizers import Tokenizer

    folder = BASE / "control/prompt-guard-base"
    tokenizer = Tokenizer.from_file(str(folder / "tokenizer.json"))
    tokenizer.enable_truncation(max_length=1024)
    session_options = ort.SessionOptions()
    session_options.intra_op_num_threads = 2
    session_options.inter_op_num_threads = 1
    model = ort.InferenceSession(
        str(folder / "onnx/model_quantized.onnx"),
        sess_options=session_options,
        providers=["CPUExecutionProvider"],
    )
    # Overlapping windows avoid hiding instructions after the first page.
    results = []
    for start in range(0, len(text), 2400):
        enc = tokenizer.encode(text[max(0, start - 200) : start + 2400])
        inputs = {
            "input_ids": np.array([enc.ids], dtype=np.int64),
            "attention_mask": np.array([enc.attention_mask], dtype=np.int64),
            "token_type_ids": np.array([enc.type_ids], dtype=np.int64),
        }
        logits = model.run(
            None, {row.name: inputs[row.name] for row in model.get_inputs()}
        )[0][0]
        scores = np.exp(logits - np.max(logits))
        scores /= scores.sum()
        results.append(float(scores[1]))
    return dict(
        model="Prompt Guard Base ONNX CPU",
        injection=max(results, default=0),
        windows=len(results),
    )


def hhem(premise, hypothesis):
    # HHEM-2.1-Open supports English. A score on German/Turkish material
    # must not trigger an unsupported factual verdict or an unnecessary Council.
    from langdetect import DetectorFactory, LangDetectException, detect_langs

    DetectorFactory.seed = 0
    languages = {}
    for key, text in (("source", premise), ("answer", hypothesis)):
        if key == "answer" and len(text.split()) < 5:
            continue
        try:
            best = detect_langs(text)[0]
            languages[key] = {"language": best.lang, "probability": round(best.prob, 3)}
        except LangDetectException:
            languages[key] = {"language": "unknown", "probability": 0}
    if any(v["language"] != "en" or v["probability"] < 0.8 for v in languages.values()):
        return dict(
            model="HHEM-2.1-Open CPU",
            supported=False,
            languages=languages,
            reason="Open model supports English; use the independent source judge",
        )
    import torch
    from suite_model_trust import approved_hhem
    from transformers import AutoModelForSequenceClassification

    try:
        approved = approved_hhem(BASE / "control/hhem")
    except (OSError, ValueError, AttributeError):
        return dict(
            model="HHEM-2.1-Open CPU",
            supported=False,
            languages=languages,
            reason="HHEM requires a trusted local package and matching SHA-256",
        )
    torch.set_num_threads(2)
    model = (
        AutoModelForSequenceClassification.from_pretrained(
            approved, trust_remote_code=True, local_files_only=True
        )
        .to("cpu")
        .eval()
    )
    with torch.inference_mode():
        score = float(model.predict([(premise, hypothesis)])[0])
    return dict(
        model="HHEM-2.1-Open CPU",
        supported=True,
        languages=languages,
        consistency=score,
    )


def pii(text):
    from gliner import GLiNER

    model = GLiNER.from_pretrained(
        str(BASE / "control/gliner-small"), local_files_only=True
    ).to("cpu")
    entities = model.predict_entities(
        text, ["person", "email", "phone number", "street address", "iban", "api key"]
    )
    # Classification only. The report never copies personal values.
    return dict(
        model="GLiNER CPU",
        labels=sorted({x["label"] for x in entities}),
        count=len(entities),
    )


def main():
    request = json.load(sys.stdin)
    action = request["action"]
    try:
        if action == "guard":
            result = guard(request["text"])
        elif action == "hhem":
            result = hhem(request["premise"], request["hypothesis"])
        elif action == "pii":
            result = pii(request["text"])
        else:
            raise ValueError("Unknown control model")
        print(json.dumps({"ok": True, **result}), flush=True)
    except Exception as exc:
        print(
            json.dumps(
                {"ok": False, "error": type(exc).__name__, "detail": str(exc)[:180]}
            ),
            flush=True,
        )


if __name__ == "__main__":
    main()
