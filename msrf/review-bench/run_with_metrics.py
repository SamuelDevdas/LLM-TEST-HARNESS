"""Instrumented wrapper around the frozen Review Bench v1 local Pi runner.

Does NOT alter packets, scoring, receipts or prompts. Reuses bench.py / collect.py /
score.py from the reference project and only adds per-call oMLX server metrics
(tokens, cache, throughput, elapsed, loaded-model memory) as sidecar JSON.

Usage:
  python -B run_with_metrics.py --model <exact pi omlx model id> --rounds 4 \
      --output <new dir>

The receipts written are byte-compatible with `bench.py score` and
`bench.py details`.
"""
import argparse
import json
import os
from pathlib import Path
import sys
import time
import urllib.request

DEFAULT_BENCH = ("/Users/samue/Desktop/1-QUICK REFERENCE/reference_projects/"
                 "SD-PersonalToolbox/utils/review-bench")
BENCH = Path(os.environ.get("REVIEW_BENCH_DIR", DEFAULT_BENCH))
sys.path.insert(0, str(BENCH))

import bench  # noqa: E402
from collect import record  # noqa: E402
from score import evaluate, summarize  # noqa: E402

BASE = "http://127.0.0.1:8000"
KEY_FILES = [Path("~/.omlx/settings.json").expanduser(),
             Path("~/.omlx/coding-harnesses.key").expanduser()]


def bearer():
    for path in KEY_FILES:
        try:
            text = path.read_text().strip()
            if path.suffix == ".json":
                key = json.loads(text).get("auth", {}).get("api_key")
            else:
                key = text
            if key:
                return key
        except OSError:
            continue
    return "1234"


def get_json(path, key, timeout=10):
    req = urllib.request.Request(BASE + path,
                                 headers={"Authorization": f"Bearer {key}"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.load(resp)


def snapshot(key):
    stats = get_json("/admin/api/stats", key)
    health = get_json("/health", key)
    return {
        "t": time.time(),
        "stats": {k: stats.get(k) for k in (
            "total_tokens_served", "total_cached_tokens", "total_prompt_tokens",
            "total_completion_tokens", "total_requests", "avg_prefill_tps",
            "avg_generation_tps")},
        "health": {
            "default_model": health.get("default_model"),
            "loaded_count": health.get("engine_pool", {}).get("loaded_count"),
            "current_model_memory": health.get("engine_pool", {}).get(
                "current_model_memory"),
            "final_ceiling": health.get("engine_pool", {}).get("final_ceiling"),
            "pid": health.get("pid"),
        },
    }


def diff(before, after):
    d = {}
    for k, v in after["stats"].items():
        b = before["stats"].get(k)
        if isinstance(v, (int, float)) and isinstance(b, (int, float)):
            d[k] = v - b
        else:
            d[k] = v
    return d


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--provider", default="omlx")
    ap.add_argument("--model", required=True)
    ap.add_argument("--rounds", type=int, default=4)
    ap.add_argument("--arm", choices=["plain", "guided", "both"], default="both")
    ap.add_argument("--timeout", type=int, default=300)
    ap.add_argument("--output", type=Path, required=True)
    ap.add_argument("--allow-incomplete", action="store_true",
                    help="record incomplete/malformed model replies and continue "
                         "remaining cells (frozen semantics still score them incomplete)")
    ap.add_argument("--only-round", type=int, default=None,
                    help="run just this round id (documented repeat of an incomplete cell)")
    args = ap.parse_args()

    os.umask(0o077)
    # Sandbox has no access to pi.dev; disable startup version/catalog network calls
    # (does not change inference, packets, scoring or receipts).
    # Prefer the installed Node 24 for Pi (context-mode requires >=24.15.0).
    n24 = Path.home() / ".nvm/versions/node/v24.15.0/bin"
    if n24.is_dir() and str(n24) not in os.environ.get("PATH", "").split(os.pathsep):
        os.environ["PATH"] = str(n24) + os.pathsep + os.environ.get("PATH", "")
    os.environ.setdefault("PI_OFFLINE", "1")
    # Pi blocks waiting on a non-TTY inherited stdin; detach fd 0 before spawning it.
    devnull = os.open(os.devnull, os.O_RDONLY)
    os.dup2(devnull, 0)
    profile = Path(os.getenv("PI_CODING_AGENT_DIR", "~/.pi/agent")).expanduser()
    provider, model = bench.local_model(profile, args.provider, args.model)
    key = bearer()
    out = args.output
    out.mkdir(parents=True, exist_ok=False, mode=0o700)
    print(f"Pi local profile {provider}/{model} | results in {out}", flush=True)

    # Reject if oMLX is still loading anything or serving a different model.
    snap0 = snapshot(key)
    if snap0["health"]["loaded_count"] != 1:
        raise SystemExit("oMLX must have exactly one loaded model before RB1")

    # Capture the exact server/model configuration for provenance.
    try:
        models = get_json("/admin/api/models", key).get("models", [])
        entry = next((m for m in models if m.get("id") == model), {})
        global_settings = None
        try:
            global_settings = get_json("/admin/api/global-settings", key)
        except Exception:
            pass
        cfg = {
            "model": model,
            "provider": provider,
            "engine_type": entry.get("engine_type"),
            "model_type": entry.get("model_type"),
            "settings": entry.get("settings"),
            "external_engines": entry.get("external_engines"),
            "dflash_compatible": entry.get("dflash_compatible"),
            "mtp_compatible": entry.get("mtp_compatible"),
            "loaded": entry.get("loaded"),
            "global_settings": global_settings,
            "start_health": snap0["health"],
            "start_stats": snap0["stats"],
            "pi_models_json": next(
                (m for m in json.loads((profile / "models.json").read_text())
                 ["providers"][provider]["models"] if m.get("id") == model), None),
            "timeout_seconds": args.timeout,
            "rounds": args.rounds,
            "arm": args.arm,
            "bench_dir": str(BENCH),
            "bench_commit_hint": "SD-PersonalToolbox 0ae34ea",
            "env": {k: os.environ.get(k) for k in ("PI_OFFLINE", "PI_CODING_AGENT_DIR")},
            "stdin": "/dev/null",
        }
        (out / "run-config.json").write_text(json.dumps(cfg, indent=2) + "\n")
    except Exception as exc:  # provenance only; never block a valid run
        print(f"warning: config capture failed: {type(exc).__name__}: {exc}",
              file=sys.stderr)

    records = []
    round_ids = [args.only_round] if args.only_round is not None else list(range(args.rounds))
    for i in round_ids:
        if args.arm == "both":
            arms = [False, True] if i % 2 == 0 else [True, False]
        else:
            arms = [args.arm == "guided"]
        for guided in arms:
            if bench.local_model(profile, args.provider, args.model) != (provider, model):
                raise ValueError("Profile changed")
            call_metrics = {}

            def invoke(q, root, _m=call_metrics):
                before = snapshot(key)
                code, text = bench.pi_run(profile, provider, model,
                                          args.timeout, q, root)
                after = snapshot(key)
                _m.update(before=before, after=after,
                          delta=diff(before, after),
                          invoked_at=time.time())
                return code, text

            status = record(out, "pi", provider + "/" + model, i, guided, invoke)
            path = out / f"pi-{i}-{'guided' if guided else 'plain'}.json"
            receipt = json.loads(path.read_text())
            records.append(receipt)
            sidecar = {"round": i, "arm": "guided" if guided else "plain",
                       "model": provider + "/" + model,
                       "seconds": receipt["seconds"],
                       "exit": receipt["exit"],
                       "receipt": path.name}
            sidecar.update(call_metrics)
            (out / f"metrics-{i}-{'guided' if guided else 'plain'}.json").write_text(
                json.dumps(sidecar, indent=2) + "\n")
            print(f"round {i} {'guided' if guided else 'plain'} "
                  f"exit={status} {receipt['seconds']}s "
                  f"prompt={call_metrics.get('delta', {}).get('total_prompt_tokens')} "
                  f"completion={call_metrics.get('delta', {}).get('total_completion_tokens')} "
                  f"gen_tps={call_metrics.get('after', {}).get('stats', {}).get('avg_generation_tps')}",
                  flush=True)
            if status or not evaluate(receipt)["complete"]:
                print(f"Incomplete response. Inspect {path}.", file=sys.stderr)
                if not args.allow_incomplete:
                    print("Stopping without retry.", file=sys.stderr)
                    return 2
    ok = summarize(records)
    return 0 if (ok or args.allow_incomplete) else 2


if __name__ == "__main__":
    raise SystemExit(main())
