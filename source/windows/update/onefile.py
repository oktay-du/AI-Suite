"""Build either a generic offline updater or a separate local-only variant."""

import argparse
from pathlib import Path

from av_update import create, decode, encode, filelist, read, require
from build_update import archive
from channel import PACKAGE, describe
from updater import TAG

HERE = Path(__file__).resolve().parent


def build(data, *, private=None, channel=None):
    require(not (private and channel), "NO_PRIVATE_PUBLISH")
    config = {"offline": describe(data, TAG)}
    if channel is not None:
        require(set(channel) == {"repository", "public_key"}, "CHANNEL_FORMAT")
        config["channel"] = channel
    parts = {
        name: read(HERE / name) for name in ["av_update.py", "channel.py", "updater.py"]
    }
    parts.update(
        {
            PACKAGE: data,
            "bootstrap.json": encode(config),
            "__main__.py": b"import updater\nraise SystemExit(updater.main())\n",
        }
    )
    if private:
        parts["laptop_local.py"] = read(private)
    return archive(parts)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("package", type=Path)
    p.add_argument("destination", type=Path)
    optional = p.add_mutually_exclusive_group()
    optional.add_argument("--private", type=Path)
    optional.add_argument("--channel", type=Path)
    a = p.parse_args()
    out = a.destination.absolute()
    payload = build(
        read(a.package.absolute()),
        private=a.private.absolute() if a.private else None,
        channel=decode(read(a.channel.absolute())) if a.channel else None,
    )
    create(out, payload)
    create(out.with_name(out.name + ".sha256"), filelist({out.name: payload}))
