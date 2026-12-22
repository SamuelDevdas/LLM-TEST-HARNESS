"""Safely switch the single loaded oMLX model (one GPU workload at a time).

Usage: python3 omlx_model.py status
       python3 omlx_model.py load <exact-model-id>
       python3 omlx_model.py unload <exact-model-id>
"""
import json
import os
from pathlib import Path
import sys
import time
import urllib.error
import urllib.request

BASE = "http://127.0.0.1:8000"


def bearer():
    for path in (Path("~/.omlx/settings.json").expanduser(),
                 Path("~/.omlx/coding-harnesses.key").expanduser()):
        try:
            text = path.read_text().strip()
            key = (json.loads(text).get("auth", {}).get("api_key")
                   if path.suffix == ".json" else text)
            if key:
                return key
        except OSError:
            pass
    return "1234"


KEY = bearer()


def call(method, path, timeout=30):
    req = urllib.request.Request(BASE + path, method=method,
                                 headers={"Authorization": f"Bearer {KEY}"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        body = r.read()
        return json.loads(body) if body else {}


def models():
    return call("GET", "/admin/api/models").get("models", [])


def stats():
    return call("GET", "/admin/api/stats")


def status():
    ms = models()
    st = stats()
    for m in ms:
        if m.get("loaded") or m.get("is_loading"):
            print(f"{m['id']}: loaded={m.get('loaded')} loading={m.get('is_loading')} "
                  f"engine={m.get('engine_type')}")
    print("active_requests:", st.get("active_models", {}).get("total_active_requests"),
          "waiting:", st.get("active_models", {}).get("total_waiting_requests"))


def wait_state(model_id, want_loaded, timeout=240):
    t0 = time.time()
    while time.time() - t0 < timeout:
        entry = next((m for m in models() if m.get("id") == model_id), None)
        if entry is None:
            raise SystemExit(f"Unknown model id: {model_id}")
        if entry.get("loaded") == want_loaded and not entry.get("is_loading"):
            return entry
        time.sleep(2)
    raise SystemExit(f"Timed out waiting for {model_id} loaded={want_loaded}")


def load(model_id):
    st = stats()
    if st.get("active_models", {}).get("total_active_requests"):
        raise SystemExit("A request is active; refusing to switch models")
    for m in models():
        if not m.get("loaded") or m["id"] == model_id:
            continue
        if m.get("engine_type") in ("markitdown",) or m.get("is_helper") or m.get("is_hidden"):
            continue
        print("unloading", m["id"], flush=True)
        try:
            call("POST", f"/admin/api/models/{urllib.parse.quote(m['id'])}/unload",
                 timeout=120)
            wait_state(m["id"], False)
        except urllib.error.HTTPError as exc:
            if exc.code != 404:
                raise
            print("  unload 404 ignored for", m["id"], flush=True)
    entry = next((m for m in models() if m.get("id") == model_id), None)
    if entry is None:
        raise SystemExit(f"Unknown model id: {model_id}")
    if not entry.get("loaded"):
        print("loading", model_id, flush=True)
        call("POST", f"/admin/api/models/{urllib.parse.quote(model_id)}/load",
             timeout=600)
        wait_state(model_id, True, timeout=600)
    print("ready:", model_id, flush=True)


if __name__ == "__main__":
    import urllib.parse
    cmd = sys.argv[1] if len(sys.argv) > 1 else "status"
    if cmd == "status":
        status()
    elif cmd == "load" and len(sys.argv) == 3:
        load(sys.argv[2])
    elif cmd == "unload" and len(sys.argv) == 3:
        call("POST", f"/admin/api/models/{urllib.parse.quote(sys.argv[2])}/unload",
             timeout=120)
        wait_state(sys.argv[2], False)
        print("unloaded", sys.argv[2])
    else:
        print(__doc__)
        sys.exit(2)
