#!/usr/bin/env python3
"""Calibrate an RL prompt pool against the policy's measured pass rate.

Samples K completions per prompt from an OpenAI-compatible server, grades them with
msrf/rl/rewards.py, and keeps only uncapped samples for the pass-rate estimate.
Capped samples (finish_reason == "length") are counted separately and excluded:
a cap hit says "no answer within budget", not "wrong answer".

usage: calib_pool.py --src grader.jsonl --out pool.jsonl [--k 2] [--concurrency 16]
env: MSRF_SERVER, MSRF_API_KEY, MSRF_MODEL, MSRF_TEMPERATURE, MSRF_MAX_TOKENS
"""
from __future__ import annotations

import argparse
import concurrent.futures as cf
import importlib.util
import json
import os
import threading
import time
import urllib.request
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("rewards", REPO / "msrf/rl/rewards.py")
rw = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rw)


def summarise(samples: list[dict]) -> dict:
    """Aggregate raw samples into a pass-rate estimate; capped samples are excluded."""
    valid = [s for s in samples if s.get("finish_reason") != "length" and s.get("ok") is not None]
    capped = sum(1 for s in samples if s.get("finish_reason") == "length")
    passes = sum(1 for s in valid if s.get("ok"))
    n = len(valid)
    return {
        "n_samples": len(samples),
        "n_valid": n,
        "capped": capped,
        "passes": passes,
        "pass_rate": round(passes / n, 3) if n else None,
    }


def build_prompt(template: str, query: str) -> str:
    return template.replace("{{query}}", query)


def _one(item: dict, template: str, model: str, url: str, key: str,
         temperature: float, max_tokens: int) -> dict:
    body = {
        "model": model,
        "messages": [{"role": "user", "content": build_prompt(template, item["query"])}],
        "temperature": temperature,
        "top_p": 0.95,
        "max_tokens": max_tokens,
    }
    req = urllib.request.Request(
        url, data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {key}"},
    )
    try:
        with urllib.request.urlopen(req, timeout=600) as r:
            d = json.load(r)
        choice = d["choices"][0]
        text = choice["message"].get("content") or ""
        fin = choice.get("finish_reason")
        ok = bool(rw.is_correct(text, item["expected"], item["expected_type"], item["query"])["pass_"])
        return {"ok": ok, "finish_reason": fin}
    except Exception as exc:  # network/server errors: treat as invalid sample
        return {"ok": None, "finish_reason": f"error:{str(exc)[:80]}"}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--src", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--template", default=str(REPO / "msrf/eval/prompts/A_baseline.txt"))
    ap.add_argument("--k", type=int, default=2)
    ap.add_argument("--concurrency", type=int, default=16)
    args = ap.parse_args()

    base = os.environ.get("MSRF_SERVER", "http://127.0.0.1:8000/v1").rstrip("/")
    url = f"{base}/chat/completions"
    model = os.environ.get("MSRF_MODEL", "Qwen3.5-4B")
    key = os.environ.get("MSRF_API_KEY", "")
    temperature = float(os.environ.get("MSRF_TEMPERATURE", "0.8"))
    _cfg = json.loads((REPO / "msrf/eval/eval_config.json").read_text())
    max_tokens = int(os.environ.get("MSRF_MAX_TOKENS", _cfg.get("screen_max_tokens", _cfg.get("max_tokens", 3072))))
    template = Path(args.template).read_text()

    items = [json.loads(l) for l in open(args.src) if l.strip()]
    done = set()
    if os.path.exists(args.out):
        done = {json.loads(l)["id"] for l in open(args.out) if l.strip()}
    todo = [it for it in items if it["id"] not in done]
    print(f"pool {len(items)} done {len(done)} todo {len(todo)} K={args.k} concurrency={args.concurrency}",
          flush=True)

    lock = threading.Lock()
    res: dict[str, list[dict]] = {}
    started = time.time()
    completed = 0

    def evaluate(item: dict) -> tuple[str, dict]:
        return item["id"], _one(item, template, model, url, key, temperature, max_tokens)

    tasks = [(it, k) for it in todo for k in range(args.k)]
    with open(args.out, "a") as fout, cf.ThreadPoolExecutor(args.concurrency) as ex:
        futures = [ex.submit(evaluate, it) for it, _ in tasks]
        for fut in cf.as_completed(futures):
            item_id, sample = fut.result()
            with lock:
                res.setdefault(item_id, []).append(sample)
                completed += 1
                if len(res[item_id]) == args.k:
                    item = next(x for x in todo if x["id"] == item_id)
                    summary = summarise(res.pop(item_id))
                    summary.update({k: item[k] for k in ("id", "category", "query", "expected",
                                                         "expected_type")})
                    fout.write(json.dumps(summary) + "\n")
                    fout.flush()
                if completed % 40 == 0 or completed == len(tasks):
                    elapsed = time.time() - started
                    print(f"  {completed}/{len(tasks)} {elapsed:.0f}s ({elapsed / completed:.1f}s/req)",
                          flush=True)

    all_rows = [json.loads(l) for l in open(args.out) if l.strip()]
    valid = [r for r in all_rows if r["pass_rate"] is not None]
    print(f"rows {len(all_rows)} valid {len(valid)} capped_samples {sum(r['capped'] for r in all_rows)}")
    if valid:
        print("mean_valid_pass_rate", round(sum(r["pass_rate"] for r in valid) / len(valid), 3))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
