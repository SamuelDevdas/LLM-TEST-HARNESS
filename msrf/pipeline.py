#!/usr/bin/env python3
"""One-command MSRF pipeline — bakes in the gates and the fast paths.

usage (run via the process tool because Metal is blocked in the bash sandbox):
  python msrf/pipeline.py doctor
  python msrf/pipeline.py calib --src candidates.jsonl --out pool.jsonl [--template PATH] [--k 2] [--batch 16]
  python msrf/pipeline.py eval --set val-hard40.json --tag mytag [--template PATH] [--adapter PATH]
                               [--batch 8] [--compare-with evalr-base.json] [--title "..."]
  python msrf/pipeline.py grpo-plan --model-gib 9 --seq 2048

Every command runs the hard gates first (lint, preflight, contract, tests).
calib uses batched generation (calib_batch.py) by default — no slow serial path.
eval uses batched generation (eval_batch.py), then stats.py compare + make_review.py sheet.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MSRF = ROOT / "msrf"
PY = sys.executable


def run(cmd: list[str], check: bool = True) -> int:
    print("$", " ".join(str(c) for c in cmd), flush=True)
    r = subprocess.run([str(c) for c in cmd])
    if check and r.returncode != 0:
        raise SystemExit(f"gate failed: {' '.join(map(str, cmd))}")
    return r.returncode


def gates() -> None:
    run([PY, MSRF / "eval/lint_eval.py"])
    run(["node", MSRF / "eval/preflight.mjs"])
    run([PY, MSRF / "eval/contract_check.py"])
    run([PY, "-m", "unittest", "discover", "-s", str(MSRF / "tests"), "-p", "test_*.py"])
    print("GATES OK (lint, preflight, contract, tests)", flush=True)


def cmd_doctor(_a) -> int:
    gates()
    trail = MSRF / "datagen/data/train-v41.jsonl"
    if trail.exists():
        run([PY, MSRF / "datagen/audit_traces.py", trail, "--min-switch", "0.15"], check=False)
    print("doctor: also remember to calibrate with the SAME template you train with; "
          "use calib_batch (fast); compare with paired stats; ship a review sheet.")
    return 0


def cmd_calib(a) -> int:
    gates()
    template = a.template or str(MSRF / "prompts/msrf-v5.md")
    env = dict(os.environ)
    if a.max_tokens:
        env["MSRF_MAX_TOKENS"] = str(a.max_tokens)
    cmd = [PY, MSRF / "rl/calib_batch.py", "--src", a.src, "--out", a.out,
           "--template", template, "--k", str(a.k), "--batch", str(a.batch)]
    r = subprocess.run(cmd, env=env)
    if r.returncode != 0:
        return r.returncode
    rows = [json.loads(l) for l in open(a.out) if l.strip()]
    band = [x for x in rows if x.get("pass_rate") == 0.5]
    band_out = a.out.replace(".jsonl", "-band.jsonl")
    with open(band_out, "w") as f:
        for x in band:
            f.write(json.dumps({k: x[k] for k in ("id", "category", "query", "expected", "expected_type")}) + "\n")
    n = len(rows)
    capped = sum(x.get("capped", 0) for x in rows)
    print(f"CALIB DONE: {n} prompts, band(1/2)={len(band)} -> {band_out}; capped samples={capped}; "
          f"template={template}")
    return 0


def cmd_eval(a) -> int:
    gates()
    template = a.template or str(MSRF / "eval/prompts/A_baseline.txt")
    env = dict(os.environ, MSRF_EVAL_SET=a.set, MSRF_MAX_TOKENS=str(a.max_tokens),
               MSRF_BATCH=str(a.batch), MSRF_TMPL=template)
    cmd = [PY, MSRF / "eval/eval_batch.py", a.tag] + ([a.adapter] if a.adapter else [])
    r = subprocess.run(cmd, env=env)
    if r.returncode != 0:
        return r.returncode
    out_json = f"/tmp/pi/msrf-build/evalr-{a.tag}.json"
    if a.compare_with:
        run([PY, MSRF / "eval/stats.py", "--dataset", a.set, "--compare", a.compare_with, out_json])
        sheet = MSRF / "reports" / f"{a.tag}-vs-{Path(a.compare_with).stem.replace('evalr-', '')}.html"
        run([PY, MSRF / "reports/make_review.py", "--a", a.compare_with, "--b", out_json,
             "--dataset", a.set, "--out", str(sheet), "--title", a.title or f"review {a.tag}"])
    print("EVAL DONE:", out_json)
    return 0


def cmd_grpo_plan(a) -> int:
    run([PY, MSRF / "rl/mem_plan.py", "--model-gib", str(a.model_gib), "--seq", str(a.seq)])
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("doctor").set_defaults(fn=cmd_doctor)
    p = sub.add_parser("calib")
    p.add_argument("--src", required=True); p.add_argument("--out", required=True)
    p.add_argument("--template", default=""); p.add_argument("--k", type=int, default=2)
    p.add_argument("--batch", type=int, default=16); p.add_argument("--max-tokens", type=int, default=0)
    p.set_defaults(fn=cmd_calib)
    p = sub.add_parser("eval")
    p.add_argument("--set", required=True); p.add_argument("--tag", required=True)
    p.add_argument("--template", default=""); p.add_argument("--adapter", default="")
    p.add_argument("--batch", type=int, default=8); p.add_argument("--max-tokens", type=int, default=3072)
    p.add_argument("--compare-with", default=""); p.add_argument("--title", default="")
    p.set_defaults(fn=cmd_eval)
    p = sub.add_parser("grpo-plan")
    p.add_argument("--model-gib", type=float, default=9.0); p.add_argument("--seq", type=int, default=2048)
    p.set_defaults(fn=cmd_grpo_plan)
    args = ap.parse_args()
    return args.fn(args)


if __name__ == "__main__":
    raise SystemExit(main())
