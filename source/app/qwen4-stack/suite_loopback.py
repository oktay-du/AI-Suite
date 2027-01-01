"""Direct loopback calls without proxy, redirect or caller-supplied URLs."""

import hashlib
import http.client
import json
import os
import threading
import time
from contextlib import contextmanager

PORTS = {"gateway": 8091, "comfy": 8188, "unsloth": 8888}


_session = threading.local()


@contextmanager
def connection(service, token, timeout):
    key = (os.getpid(), PORTS[service], hashlib.sha256((token or "").encode()).digest())
    cached = getattr(_session, "last", None)
    _session.last = None
    conn = None
    if cached:
        previous, then, old = cached
        if previous == key and time.monotonic() - then < 10 and old.sock:
            conn = old
            conn.timeout = timeout
            conn.sock.settimeout(timeout)
        else:
            old.close()
    if conn is None:
        conn = http.client.HTTPConnection("127.0.0.1", PORTS[service], timeout=timeout)
    try:
        yield conn
        if getattr(conn, "sock", None) and not getattr(conn, "_suite_close", False):
            _session.last = (key, time.monotonic(), conn)
            return
    except BaseException:
        conn.close()
        raise
    conn.close()


def request(service, route, payload=None, *, timeout=10, token=None, empty=False):
    headers = {"Content-Type": "application/json"}
    if token:
        if (
            service not in ("unsloth", "gateway")
            or not token.isascii()
            or not token.isprintable()
        ):
            raise PermissionError("Invalid local authorization")
        headers["Authorization"] = "Bearer " + token
    with connection(service, token, timeout) as conn:
        conn.request(
            "GET" if payload is None else "POST",
            route,
            body=None if payload is None else json.dumps(payload).encode(),
            headers=headers,
        )
        res = conn.getresponse()
        conn._suite_close = res.will_close is not False
        if res.status in {401, 403, 409, 423, 429}:
            raise PermissionError(f"{service} refused the request (HTTP {res.status})")
        if res.status != 200:
            raise RuntimeError(f"{service} returned HTTP {res.status}")
        body = res.read(4194305)
        if len(body) > 4194304:
            raise RuntimeError("Oversized local response")
        if empty and not body:
            return 200
        try:
            result = json.loads(body)
        except ValueError as exc:
            raise RuntimeError("Invalid local response") from exc
        if not isinstance(result, dict):
            raise RuntimeError("Expected an object from the local service")
        if empty:
            if result.get("error"):
                raise RuntimeError("Memory release failed")
            return 200
        return result


def chat(core, args, interface):
    core.require_gpu_unlocked("chat.ask")
    data = request(
        "gateway",
        "/v1/chat/completions",
        {"model": "auto", "messages": [{"role": "user", "content": args["prompt"]}]},
        timeout=600,
        token=os.environ.get("SUITE_GATEWAY_TOKEN"),
    )
    try:
        content = data["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError) as exc:
        raise RuntimeError("Missing chat response") from exc
    if not isinstance(content, str):
        raise RuntimeError("Invalid chat content")
    return content


def free(core, args, interface):
    core.require_gpu_unlocked("comfy.free")
    if interface == "api" and os.environ.get("SUITE_LOCAL_CONTROL") != "1":
        raise PermissionError("Enable SUITE_LOCAL_CONTROL for HTTP memory release")
    import suite_modes as modes

    try:
        with modes.serial(timeout=0):
            core.require_gpu_unlocked("comfy.free")
            modes.guard()
            queue = request("comfy", "/api/queue")
            if queue.get("queue_running") != [] or queue.get("queue_pending") != []:
                raise PermissionError("ComfyUI busy or queue state unknown")
            core.require_gpu_unlocked("comfy.free")
            return request(
                "comfy",
                "/api/free",
                {"unload_models": True, "free_memory": True},
                empty=True,
            )
    except modes.Busy as exc:
        raise PermissionError("Suite or ComfyUI is busy") from exc
