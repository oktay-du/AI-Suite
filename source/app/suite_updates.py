"""Stable GitHub channel for the desktop. Sources are pinned by the local updater."""

import hashlib
import json
import os
import re
import subprocess
import tempfile
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

VERSION = "1.5.5"
HOSTS = {
    "api.github.com",
    "github.com",
    "objects.githubusercontent.com",
    "release-assets.githubusercontent.com",
}
LIMIT = 256 * 1024**2
SEM = r"(?:0|[1-9]\d{0,5})(?:\.(?:0|[1-9]\d{0,5})){2}"


def channel():
    if not os.environ.get("LOCALAPPDATA"):
        return None
    root = Path(__file__).resolve().parent
    tag = hashlib.sha256(str(root).encode()).hexdigest()[:24]
    path = (
        Path(os.environ["LOCALAPPDATA"])
        / "AI-Suite-Updater"
        / tag
        / "trusted-channel.json"
    )
    try:
        if (
            not path.is_absolute()
            or path.resolve() != path
            or path.stat().st_size > 4096
        ):
            return None
        info = json.loads(path.read_bytes())
        repo, key = info["repository"], info["public_key"]
        if re.fullmatch(
            r"[A-Za-z0-9][A-Za-z0-9-]{0,38}/[A-Za-z0-9_-][A-Za-z0-9_.-]{0,99}", repo
        ) and re.fullmatch("[0-9a-f]{64}", key):
            return repo, key
    except (ValueError, OSError, TypeError, KeyError):
        pass
    return None


def allowed(url):
    parsed = urllib.parse.urlsplit(url)
    if parsed.scheme != "https" or parsed.netloc not in HOSTS:
        raise ValueError("Unknown source")
    return url


class Redirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return super().redirect_request(req, fp, code, msg, headers, allowed(newurl))


def fetch(url, limit):
    req = urllib.request.Request(
        allowed(url), headers={"User-Agent": "AI-Suite/" + VERSION}
    )
    with urllib.request.build_opener(Redirect()).open(req, timeout=25) as response:
        allowed(response.url)
        data = response.read(limit + 1)
    if len(data) > limit:
        raise ValueError("Size limit")
    return data


def offer(repo, get):
    info = json.loads(
        get("https://api.github.com/repos/" + repo + "/releases/latest", 2_000_000)
    )
    tag = info["tag_name"]
    if (
        info.get("draft") is not False
        or info.get("prerelease") is not False
        or not re.fullmatch("v" + SEM, tag)
    ):
        raise ValueError("No stable version")
    version = tag[1:]
    if tuple(map(int, version.split("."))) <= tuple(map(int, VERSION.split("."))):
        return None
    pattern = rf"suite-{re.escape(version)}-(?:Matrix-)?Updater-{SEM}-win-x64\.exe"
    current = f"AI-Suite-{tag}-Setup-Update-win-x64.exe"
    candidates = [
        a
        for a in info["assets"]
        if a["name"] == current or re.fullmatch(pattern, a["name"])
    ]
    if len(candidates) != 1:
        raise LookupError("No matching package")
    a = candidates[0]
    url = "https://github.com/" + repo + "/releases/download/" + tag + "/" + a["name"]
    if (
        a.get("browser_download_url") != url
        or not re.fullmatch(r"sha256:[0-9a-f]{64}", a.get("digest") or "")
        or type(a["size"]) is not int
        or not 400 < a["size"] <= LIMIT
    ):
        raise ValueError("Incomplete package data")
    return dict(
        version=version, url=url, digest=a["digest"][7:], size=a["size"], asset=a["id"]
    )


def check(source, portable=False, get=fetch):
    if not source:
        return (
            "Private edition. No GitHub channel is enabled yet. The offline EXE remains available.",
            None,
        )
    if portable or os.name != "nt":
        return "There is no online package for this system yet.", None
    try:
        result = offer(source[0], get)
        if result is None:
            return "No newer stable update is available.", None
        return (
            f"Update {result['version']} available · {result['size'] / 1048576:.1f} MiB · Windows x64",
            result,
        )
    except urllib.error.HTTPError as exc:
        return (
            "No stable release is available yet."
            if exc.code == 404
            else "Source unreachable. Try again."
        ), None
    except OSError:
        return "Source unreachable. Try again later.", None
    except (KeyError, ValueError, TypeError, AttributeError):
        return "Version check failed. Nothing changed.", None
    except LookupError:
        return "No unique package for Windows x64 was found.", None


def verify(data, plan, key):
    from cryptography.exceptions import InvalidSignature
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

    if len(data) != plan["size"] or hashlib.sha256(data).hexdigest() != plan["digest"]:
        raise ValueError("Download failed")
    exe, message, signature = data[:-320], data[-320:-64], data[-64:]
    try:
        Ed25519PublicKey.from_public_bytes(bytes.fromhex(key)).verify(
            signature, message
        )
    except InvalidSignature as exc:
        raise ValueError("Invalid signature") from exc
    pe = int.from_bytes(exe[60:64], "little")
    if (
        not exe.startswith(b"MZ")
        or exe[pe : pe + 6] != b"PE\0\0\x64\x86"
        or json.loads(message)
        != dict(
            format="AV-WIN64-1",
            app="suite",
            version=plan["version"],
            sha256=hashlib.sha256(exe).hexdigest(),
        )
    ):
        raise ValueError("Application, platform or version mismatch")


def handoff(source, plan, root):
    if os.name != "nt" or not source or source != channel() or check(source)[1] != plan:
        raise ValueError("New offer required")
    data = fetch(plan["url"], plan["size"])
    verify(data, plan, source[1])
    target = Path(tempfile.mkdtemp(prefix="suite-release-")) / "suite-update.exe"
    if (
        not target.is_absolute()
        or target.resolve() != target
        or target.drive.startswith("\\")
    ):
        raise ValueError("Unsafe destination")
    with target.open("xb") as f:
        f.write(data)
    import ctypes as ct
    from ctypes import wintypes as wt

    kernel = ct.WinDLL("kernel32", use_last_error=True)
    lock = kernel.CreateFileW
    lock.restype = wt.HANDLE
    lock.argtypes = (
        wt.LPCWSTR,
        wt.DWORD,
        wt.DWORD,
        wt.LPVOID,
        wt.DWORD,
        wt.DWORD,
        wt.HANDLE,
    )
    handle = lock(str(target), 0x80000000, 1, None, 3, 0, None)
    if handle == ct.c_void_p(-1).value:
        raise OSError("File lock")
    try:
        verify(target.read_bytes(), plan, source[1])
        subprocess.Popen(
            [str(target), "--from-app", str(root)],
            cwd=os.environ["SystemRoot"],
            close_fds=True,
            creationflags=subprocess.CREATE_NEW_CONSOLE,
        )
    finally:
        kernel.CloseHandle(wt.HANDLE(handle))
