import time
from pathlib import Path

import torch
from suite_model_trust import local_dir

s = time.time()
from transformers import AutoModelForCausalLM, AutoTokenizer

p = str(local_dir(Path(__file__).resolve().parents[1] / "models/control/xlam-1b"))
tok = AutoTokenizer.from_pretrained(p, local_files_only=True, trust_remote_code=False)
m = AutoModelForCausalLM.from_pretrained(
    p, dtype=torch.float32, local_files_only=True, trust_remote_code=False
)
print("Load time", round(time.time() - s, 2))
prompt = """Tools: get_weather(city), create_invoice(customer,amount), search_archive(query)
User: Create an invoice for Example Customer for 1299 EUR and search the archive for a contract.
Return JSON tool calls only."""
inp = tok(prompt, return_tensors="pt")
s = time.time()
out = m.generate(**inp, max_new_tokens=128, do_sample=False)
print(
    tok.decode(out[0][inp.input_ids.shape[1] :], skip_special_tokens=True),
    "|",
    round(time.time() - s, 2),
    "s",
)
