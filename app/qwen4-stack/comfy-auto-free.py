import json
import time
import urllib.request

from suite_transport import local_open

last = time.time()
while True:
    try:
        q = json.load(local_open("http://127.0.0.1:8188/queue", timeout=5))
        if q.get("queue_running") or q.get("queue_pending"):
            last = time.time()
        elif time.time() - last > 30:
            req = urllib.request.Request(
                "http://127.0.0.1:8188/free",
                data=b'{"unload_models":true,"free_memory":true}',
                headers={"Content-Type": "application/json"},
            )
            local_open(req, timeout=10)
            last = time.time()
    except Exception:
        pass
    time.sleep(5)
