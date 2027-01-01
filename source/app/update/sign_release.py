"""Maintainer utility. Requires a pre-existing Ed25519 PEM outside the project."""

import argparse
import base64
from getpass import getpass
from pathlib import Path

from av_update import create, encode, read, require
from channel import META, PACKAGE, canonical, describe, version


def main():
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    from cryptography.hazmat.primitives.serialization import load_pem_private_key

    ap = argparse.ArgumentParser()
    for field in ("package", "key", "out"):
        ap.add_argument("--" + field, required=True, type=Path)
    ap.add_argument("--repo", required=True)
    ap.add_argument("--tag", required=True)
    a = ap.parse_args()
    version(a.tag)
    key_path = a.key.resolve()
    require(
        not key_path.is_relative_to(Path(__file__).resolve().parents[1])
        and not key_path.is_relative_to(a.out.resolve()),
        "KEEP_KEY_OUTSIDE_PROJECT",
    )
    key = load_pem_private_key(
        read(key_path), password=getpass("PEM passphrase: ").encode()
    )
    require(isinstance(key, Ed25519PrivateKey), "WRONG_SIGNING_KEY")
    data = read(a.package.absolute())
    metadata = dict(describe(data, a.tag), repository=a.repo)
    metadata["signature"] = base64.b64encode(key.sign(canonical(metadata))).decode()
    out = a.out.absolute()
    out.mkdir(mode=0o700, exist_ok=False)
    create(out / PACKAGE, data)
    create(out / META, encode(metadata))
    print("Public key", key.public_key().public_bytes_raw().hex())


if __name__ == "__main__":
    main()
