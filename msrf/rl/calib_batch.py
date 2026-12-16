#!/usr/bin/env python3
"""Fast calibration: continuous-batched sampling (batch_generate) for pass-rate estimates.

For each prompt: K samples (same prompt repeated K times in one batch), graded by
msrf/rl/rewards.py. Capped samples (out_tokens >= max_tokens) are excluded from
pass_rate. Same output schema as calib_pool.py.

usage: calib_batch.py --src candidates.jsonl --out pool.jsonl
       [--template msrf/prompts/msrf-v5.md] [--k 2] [--batch 16]
env: MSRF_MAX_TOKENS (1024), MSRF_LIMIT (0=all)
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("rewards", REPO / "msrf/rl/rewards.py")
rw = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rw)
from mlx_lm import load
from mlx_lm.generate import batch_generate
from mlx_lm.sample_utils import make_sampler
import sys as _sys
_sys.path.insert(0, str(REPO))
from msrf.eval.provenance import is_reserved_holdout

MODEL = "/Users/samue/.omlx/models/unsloth/Qwen3.5-4B"


def summarise(samples: list[dict]) -> dict:
    valid = [s for s in samples if s["finish"] != "length"]
    capped = sum(1 for s in samples if s["finish"] == "length")
    passes = sum(1 for s in valid if s["ok"])
    n = len(valid)
    return {"n_samples": len(samples), "n_valid": n, "capped": capped, "passes": passes,
            "pass_rate": round(passes / n, 3) if n else None}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--src", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--template", default=str(REPO / "msrf/eval/prompts/A_baseline.txt"))
    ap.add_argument("--k", type=int, default=2)
    ap.add_argument("--batch", type=int, default=16)
    ap.add_argument("--temperature", type=float, default=0.8)
    ap.add_argument("--top-p", type=float, default=0.95)
    ap.add_argument("--top-k", type=int, default=0)
    ap.add_argument("--limit", type=int, default=0)
    a = ap.parse_args()

    _cfg = json.loads((REPO / "msrf/eval/eval_config.json").read_text())
    max_tokens = int(os.environ.get("MSRF_MAX_TOKENS", _cfg.get("screen_max_tokens", _cfg.get("max_tokens", 3072))))
    template = Path(a.template).read_text()
    if is_reserved_holdout(a.src):
        raise SystemExit("reserved confirmation holdout: calibration is forbidden")
    if not is_reserved_holdout(a.src) and Path(a.src).name.startswith("holdout"):
        raise SystemExit("holdout version not registered; refusing calibration")
    items = [json.loads(l) for l in open(a.src) if l.strip()]
    if a.limit:
        items = items[: a.limit]
    done = set()
    if os.path.exists(a.out):
        done = {json.loads(l)["id"] for l in open(a.out) if l.strip()}
    todo = [it for it in items if it["id"] not in done]
    print(f"calib_batch: n={len(items)} done={len(done)} todo={len(todo)} k={a.k} batch={a.batch} "
          f"template={Path(a.template).name} max_tokens={max_tokens} temp={a.temperature} "
          f"top_p={a.top_p} top_k={a.top_k}", flush=True)
    manifest = {'runner': 'mlx_lm.generate.batch_generate', 'model': MODEL,
                'template': str(Path(a.template).resolve()),
                'template_sha256': hashlib.sha256(template.encode()).hexdigest(),
                'source_sha256': hashlib.sha256(Path(a.src).read_bytes()).hexdigest(),
                'grader_sha256': hashlib.sha256((REPO / 'msrf/rl/rewards.py').read_bytes()).hexdigest(),
                'k': a.k, 'batch': a.batch, 'max_tokens': max_tokens,
                'temperature': a.temperature, 'top_p': a.top_p, 'top_k': a.top_k,
                'thinking': False}
    json.dump(manifest, open(a.out + '.manifest.json', 'w'), indent=2)
    if not todo:
        return 0

    model, tokenizer = load(MODEL)
    sampler = make_sampler(temp=a.temperature, top_p=a.top_p, top_k=a.top_k)
    print("model loaded", flush=True)

    def encode(query: str):
        content = template.replace("{{query}}", query)
        try:
            text = tokenizer.apply_chat_template(
                [{"role": "user", "content": content}], tokenize=False,
                add_generation_prompt=True, enable_thinking=False)
        except TypeError:
            text = tokenizer.apply_chat_template(
                [{"role": "user", "content": content}], tokenize=False,
                add_generation_prompt=True)
        return tokenizer.encode(text)

    work = []  # (item, k_index, prompt_ids)
    for it in todo:
        ids = encode(it["query"])
        for k in range(a.k):
            work.append((it, ids))

    group = max(1, a.batch // a.k)  # prompts per batch_generate call
    with open(a.out, "a") as fout:
        for start in range(0, len(todo), group):
            chunk = todo[start:start + group]
            prompts = []
            for it in chunk:
                prompts += [encode(it["query"])] * a.k
            resp = batch_generate(model, tokenizer, prompts, max_tokens=max_tokens,
                                  sampler=sampler, return_token_ids=True)
            for idx, it in enumerate(chunk):
                samples = []
                for k in range(a.k):
                    j = idx * a.k + k
                    toks = resp.token_ids[j]
                    fin = "length" if len(toks) >= max_tokens else "stop"
                    ok = bool(rw.is_correct(resp.texts[j] or "", it["expected"],
                                            it["expected_type"], it["query"])["pass_"])
                    samples.append({"ok": ok, "finish": fin, "tokens": len(toks)})
                row = summarise(samples)
                row.update({k: it[k] for k in ("id", "category", "query", "expected", "expected_type")})
                fout.write(json.dumps(row) + "\n")
                print(f"  {min(start + idx + 1, len(todo))}/{len(todo)} {it['id']} "
                      f"pass_rate={row['pass_rate']} capped={row['capped']}", flush=True)
            fout.flush()
    rows = [json.loads(l) for l in open(a.out) if l.strip()]
    if rows:
        ratio = sum(r.get("capped", 0) for r in rows) / max(1, sum(r["n_samples"] for r in rows))
        if ratio > 0.20:
            print(f"WARNING: {ratio:.0%} of samples hit the cap — max_tokens={max_tokens} too small for this template; recalibrate with a larger cap", flush=True)
            return 2
    print("done", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
