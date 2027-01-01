"""Compatibility entry for a fresh installation. Suite actions use the private module directly."""

import json
import runpy
from pathlib import Path

_impl = runpy.run_path(str(Path(__file__).with_name("suite_lora_classifier.py")))
classify = _impl["classify"]
family = _impl["family"]

if __name__ == "__main__":
    print(json.dumps(classify()))
