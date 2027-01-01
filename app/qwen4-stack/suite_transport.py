"""Separate loopback services from explicitly requested public downloads."""

import shutil
import urllib.request
from urllib.parse import urlsplit

PUBLIC = frozenset(
    (
        "civitai.com",
        "civitai.red",
        "huggingface.co",
        "github.com",
        "api.github.com",
        "www.bing.com",
    )
)
CDNS = (
    "githubusercontent.com",
    "hf.co",
    "huggingface.co",
    "civitai.com",
    "civitai.red",
    "civitai.green",
    "r2.cloudflarestorage.com",
    "civitai.workers.dev",
)


def check(url, public=False, redirect=False):
    if not isinstance(url, str) or any(
        ord(c) < 33 or ord(c) == 127 or c == "\\" for c in url
    ):
        raise ValueError("Invalid service URL")
    parts = urlsplit(url)
    host = parts.hostname or ""
    if parts.username is not None or parts.password is not None or parts.fragment:
        raise ValueError("Credentials and fragments are not allowed")
    if public:
        allowed = host in PUBLIC or (
            redirect and any(host.endswith("." + d) for d in CDNS)
        )
        if parts.scheme != "https" or not allowed or parts.port not in (None, 443):
            raise PermissionError("Unapproved download destination")
    elif (
        parts.scheme != "http"
        or host not in {"127.0.0.1", "localhost", "::1"}
        or not parts.port
    ):
        raise PermissionError("Expected a loopback service")
    return url


class Redirect(urllib.request.HTTPRedirectHandler):
    def __init__(self, public):
        self.public = public

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not self.public:
            return None
        check(newurl, True, True)
        follow = super().redirect_request(req, fp, code, msg, headers, newurl)
        if follow is not None:
            for key in ("Authorization", "Cookie", "Proxy-authorization"):
                follow.remove_header(key)
        return follow


def _open(request, timeout, public):
    check(request if isinstance(request, str) else request.full_url, public)
    opener = urllib.request.build_opener(
        urllib.request.ProxyHandler({}), Redirect(public)
    )
    return opener.open(request, timeout=timeout)


def local_open(request, timeout=60):
    return _open(request, timeout, False)


def public_open(request, timeout=60):
    return _open(request, timeout, True)


def local_copy(url, destination):
    with local_open(url) as response, open(destination, "wb") as output:
        shutil.copyfileobj(response, output)


def report_runtime(role):
    """Keep the protocol stream clean. Observe the running process, never infer from env."""
    import json
    import os
    import sys

    jit = getattr(sys, "_jit", None)
    state = {
        "role": role,
        "python": sys.version.split()[0],
        "gil": getattr(sys, "_is_gil_enabled", lambda: True)(),
        "jit_available": bool(jit and jit.is_available()),
        "jit_enabled": bool(jit and jit.is_enabled()),
    }
    if os.getenv("SUITE_VERIFIED_RUNTIME") == "1":
        if (
            state["python"] != "3.14.11"
            or sys.implementation.name != "cpython"
            or sys.maxsize != 2**63 - 1
            or state["jit_enabled"] != (os.getenv("SUITE_JIT") != "0")
        ):
            raise SystemExit("Unexpected Suite runtime")
    if not state["gil"]:
        raise SystemExit("The Suite requires the GIL")
    if os.getenv("SUITE_RUNTIME_TRACE") == "1" or (
        os.getenv("PYTHON_JIT") == "1" and not state["jit_enabled"]
    ):
        print(json.dumps(state), file=sys.stderr)
    return state


def python_worker_environment(env):
    """Match -E for inherited Python variables, then opt in for this child."""
    clean = {k: v for k, v in env.items() if not k.upper().startswith("PYTHON")}
    clean["PYTHON_JIT"] = "0" if clean.get("SUITE_JIT") == "0" else "1"
    return clean
