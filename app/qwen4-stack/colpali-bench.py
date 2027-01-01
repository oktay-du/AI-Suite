import time
from pathlib import Path

import torch

s = time.time()
from colpali_engine.models import ColPali, ColPaliProcessor
from PIL import Image

m = ColPali.from_pretrained(
    str(Path(__file__).resolve().parents[1] / "models/control/colpali"),
    torch_dtype=torch.float32,
    device_map="cpu",
    local_files_only=True,
    trust_remote_code=False,
)
pr = ColPaliProcessor.from_pretrained(
    str(Path(__file__).resolve().parents[1] / "models/control/colpali"),
    local_files_only=True,
    trust_remote_code=False,
)
print("Load time", round(time.time() - s, 2))
img = Image.open(
    str(Path(__file__).resolve().parents[1] / "qwen4-stack/vision-test.png")
)
s = time.time()
with torch.no_grad():
    ie = m(**pr.process_images([img]))
    qe = m(**pr.process_queries(["Invoice amount due date", "Cat on a roof"]))
    scores = pr.score_multi_vector(qe, ie)
print(scores.tolist(), "|", round(time.time() - s, 2), "s")
