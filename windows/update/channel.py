"""Optional public GitHub channel. Only signed, fixed-format Suite overlays are accepted."""

from __future__ import annotations

import base64
import json
import re
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

from av_update import Stop, decode, filelist, require, sha, unpack

META = "suite-release.json"
PACKAGE = "suite-windows-x64.zip"
MAX_PACKAGE = 9_900_000
ALLOWED = {
    "github.com",
    "api.github.com",
    "release-assets.githubusercontent.com",
    "objects.githubusercontent.com",
    "github-releases.githubusercontent.com",
}


def safe_url(url):
    target = urlsplit(url)
    require(
        target.scheme == "https" and target.netloc in ALLOWED and not target.fragment,
        "INVALID_RELEASE_ORIGIN",
    )
    return url


class PublicOnly(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return super().redirect_request(req, fp, code, msg, headers, safe_url(newurl))


def fetch(url, limit):
    req = Request(
        safe_url(url),
        headers={
            "User-Agent": "Suite-Updater/1",
            "Accept": "application/json"
            if url.startswith("https://api.github.com/")
            else "application/octet-stream",
        },
    )
    try:
        with build_opener(PublicOnly()).open(req, timeout=25) as res:
            safe_url(res.url)
            data = res.read(limit + 1)
            require(len(data) <= limit, "DOWNLOAD_LIMIT")
            return data
    except HTTPError as exc:
        raise Stop(
            "RELEASE_NOT_FOUND" if exc.code == 404 else "GITHUB_HTTP_" + str(exc.code)
        ) from None
    except OSError:
        raise Stop("GITHUB_UNREACHABLE") from None


def version(tag):
    require(
        isinstance(tag, str)
        and re.fullmatch(r"v(0|[1-9][0-9]{0,5})(\.(0|[1-9][0-9]{0,5})){2}", tag),
        "INVALID_RELEASE_TAG",
    )
    return tuple(map(int, tag[1:].split(".")))


def describe(data, tag):
    m, files = unpack(data, sha(data), "suite")
    return dict(
        tag=tag,
        app_id="suite",
        platform="windows-x64",
        no_start=True,
        package=PACKAGE,
        size=len(data),
        sha256=sha(data),
        revision=m["revision"],
        files_sha256=sha(filelist(files)),
        manifest_sha256=sha(files["app-update.json"]),
    )


def canonical(meta):
    return json.dumps(
        meta, sort_keys=True, separators=(",", ":"), allow_nan=False
    ).encode("ascii")


def verify_signature(meta, sig, key):
    try:
        from cryptography.exceptions import InvalidSignature
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
    except ImportError:
        raise Stop("CRYPTOGRAPHY_REQUIRED_FOR_GITHUB") from None
    try:
        Ed25519PublicKey.from_public_bytes(bytes.fromhex(key)).verify(
            base64.b64decode(sig, validate=True), canonical(meta)
        )
    except (InvalidSignature, TypeError, ValueError):
        raise Stop("BAD_RELEASE_SIGNATURE") from None


def latest(channel, floor, get=fetch):
    repo = channel.get("repository")
    key = channel.get("public_key")
    require(
        isinstance(repo, str)
        and re.fullmatch(
            r"[A-Za-z0-9][A-Za-z0-9-]{0,38}/[a-zA-Z0-9_-][a-zA-Z0-9_.-]{0,99}", repo
        ),
        "INVALID_REPOSITORY",
    )
    require(
        isinstance(key, str) and re.fullmatch("[0-9a-f]{64}", key), "INVALID_PUBLIC_KEY"
    )
    info = decode(
        get("https://api.github.com/repos/" + repo + "/releases/latest", 2_000_000)
    )
    require(
        info.get("draft") is False and info.get("prerelease") is False, "NOT_STABLE"
    )
    tag = info.get("tag_name")
    require(version(tag) >= version(floor), "DOWNGRADE_BLOCKED")
    base = "https://github.com/" + repo + "/releases/download/" + tag + "/"
    for name in (META, PACKAGE):
        matches = [a for a in info["assets"] if a["name"] == name]
        require(
            len(matches) == 1 and matches[0].get("browser_download_url") == base + name,
            "UNEXPECTED_ASSET",
        )
    metadata = decode(get(base + META, 16384))
    signature = metadata.pop("signature", None)
    verify_signature(metadata, signature, key)
    require(
        metadata.get("tag") == tag
        and metadata.get("repository") == repo
        and metadata.get("package") == PACKAGE
        and metadata.get("app_id") == "suite"
        and metadata.get("no_start") is True
        and type(metadata.get("size")) is int
        and 0 < metadata["size"] <= MAX_PACKAGE,
        "WRONG_RELEASE",
    )
    data = get(base + PACKAGE, metadata["size"])
    require(
        sha(data) == metadata["sha256"] and len(data) == metadata["size"],
        "PACKAGE_HASH",
    )
    require(metadata == dict(describe(data, tag), repository=repo), "RELEASE_MISMATCH")
    return metadata, data
