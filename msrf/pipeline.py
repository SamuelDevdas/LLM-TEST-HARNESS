#!/usr/bin/env python3
"""One-command MSRF pipeline — bakes in the gates and the fast paths.

usage (run via the process tool because Metal is blocked in the bash sandbox):
  python msrf/pipeline.py doctor
  python msrf/pipeline.py calib --src candidates.jsonl --out pool.jsonl [--template PATH] [--k 2] [--batch 16]
  python msrf/pipeline.py eval --set val-hard40.json --tag mytag [--template PATH] [--adapter PATH]
                               [--batch 8] [--compare-with evalr-base.json] [--title "..."]
  python msrf/pipeline.py grpo --grader pool-band.jsonl --out /tmp/pi/msrf-build/adapter \\
      --template msrf/prompts/msrf-v5.md --eval-set val-hard40.json --baseline evalr-stock-v5.json \\
      --hypothesis "v5-conditioned GRPO improves held-out hard accuracy" --criterion "+5pp or p<.05"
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
    calib_manifest_path = Path(a.out + ".manifest.json")
    if calib_manifest_path.exists():
        manifest = json.loads(calib_manifest_path.read_text())
        manifest["band_path"] = str(Path(band_out).resolve())
        manifest["band_prompts"] = len(band)
        manifest["band_sha256"] = __import__("hashlib").sha256(Path(band_out).read_bytes()).hexdigest()
        Path(band_out + ".manifest.json").write_text(json.dumps(manifest, indent=2))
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
        stat_cmd = [PY, MSRF / "eval/stats.py", "--dataset", a.set, "--compare", a.compare_with]
        for field in a.allow_diff:
            stat_cmd += ["--allow-diff", field]
        run(stat_cmd + [out_json])
        sheet = MSRF / "reports" / f"{a.tag}-vs-{Path(a.compare_with).stem.replace('evalr-', '')}.html"
        review_cmd = [PY, MSRF / "reports/make_review.py", "--a", a.compare_with, "--b", out_json,
                      "--dataset", a.set, "--max-tokens", str(a.max_tokens),
                      "--out", str(sheet), "--title", a.title or f"review {a.tag}"]
        for field in a.allow_diff:
            review_cmd += ["--allow-diff", field]
        run(review_cmd)
    print("EVAL DONE:", out_json)
    return 0


def cmd_grpo_plan(a) -> int:
    run([PY, MSRF / "rl/mem_plan.py", "--model-gib", str(a.model_gib), "--seq", str(a.seq)])
    return 0


def cmd_grpo(a) -> int:
    gates()
    band_path = Path(a.grader)
    if not band_path.exists():
        raise SystemExit(f"calibrated pool missing: {band_path}")
    rows = [json.loads(line) for line in band_path.read_text().splitlines() if line.strip()]
    if len(rows) < a.min_prompts and not a.feasibility:
        raise SystemExit(f"only {len(rows)} unique prompts; efficacy GRPO requires >= {a.min_prompts}. "
                         "Use --feasibility only for a labeled smoke/pilot, or collect more fresh prompts.")
    manifest_path = Path(str(band_path) + ".manifest.json")
    if not manifest_path.exists():
        raise SystemExit(f"calibration manifest missing: {manifest_path}; rerun pipeline.py calib")
    cm = json.loads(manifest_path.read_text())
    template = a.template or str(MSRF / "prompts/msrf-v5.md")
    import hashlib
    if cm.get("template_sha256") != hashlib.sha256(Path(template).read_bytes()).hexdigest():
        raise SystemExit("calibration template hash differs from GRPO template")
    cfg = json.loads((MSRF / "eval/eval_config.json").read_text())
    cap = a.max_completion or int(cfg.get("screen_max_tokens", cfg["max_tokens"]))
    if cap != int(cm.get("max_tokens", -1)):
        raise SystemExit(f"calibration cap {cm.get('max_tokens')} != GRPO completion cap {cap}")
    if float(cm.get("temperature", -1)) != 0.8 or float(cm.get("top_p", -1)) != 0.95 or int(cm.get("top_k", -1)) != 0:
        raise SystemExit("calibration sampler differs from GRPO sampler (expected temp=.8, top_p=.95, top_k=0)")
    run([PY, MSRF / "rl/mem_plan.py", "--model-gib", str(a.model_gib), "--seq", str(a.seq)])
    env = dict(os.environ, HF_HOME="/tmp/pi/hf-cache", HF_HUB_CACHE="/tmp/pi/hf-cache/hub",
               MSRF_TMPL=str(Path(template).resolve()), MSRF_GRADER=str(band_path),
               MSRF_CALIB_MANIFEST=str(manifest_path), MSRF_REQUIRE_CALIB_MANIFEST="1",
               MSRF_STRUCT="0", MSRF_MAX_STEPS=str(a.steps), MSRF_NUM_GEN=str(a.num_gen),
               MSRF_PROMPTS=str(len(rows)), MSRF_MAX_COMPLETION=str(cap), MSRF_EVAL_CAP=str(cap),
               MSRF_SEQ=str(a.seq), MSRF_LEN_PEN=str(a.len_pen), MSRF_BETA=str(a.beta),
               MSRF_LR=str(a.lr), MSRF_ABORT_CAP=str(a.abort_cap), MSRF_OUT=str(Path(a.out).resolve()))
    if not a.feasibility and (not a.eval_set or not a.baseline):
        raise SystemExit("efficacy GRPO requires --eval-set and --baseline so eval/review cannot be skipped")
    if not a.feasibility and (not a.hypothesis or not a.criterion):
        raise SystemExit("efficacy GRPO requires preregistered --hypothesis and --criterion")
    env['MSRF_HYPOTHESIS'] = a.hypothesis or 'feasibility smoke only'
    env['MSRF_SUCCESS_CRITERION'] = a.criterion or 'no efficacy claim'
    print(f"GRPO {'FEASIBILITY (not claim)' if a.feasibility else 'efficacy'}: prompts={len(rows)} "
          f"steps={a.steps} gen={a.num_gen} comp={cap} seq={a.seq} len_pen={a.len_pen} beta={a.beta}", flush=True)
    rc = subprocess.run([PY, MSRF / "rl/grpo_mlx.py"], env=env).returncode
    if rc != 0:
        return rc
    if a.feasibility:
        print("FEASIBILITY RUN DONE (no quality claim)", flush=True)
        return 0
    if len(a.eval_set) != len(a.baseline):
        raise SystemExit("provide one --baseline for each --eval-set")
    tag = a.tag or Path(a.out).name
    for i, (eval_set, baseline) in enumerate(zip(a.eval_set, a.baseline)):
        eval_args = argparse.Namespace(set=eval_set, tag=f"{tag}_{i+1}", template=template,
                                       adapter=str(Path(a.out).resolve()), batch=a.eval_batch,
                                       max_tokens=cap, compare_with=baseline,
                                       title=f"{tag} vs baseline — {Path(eval_set).name}", allow_diff=[])
        eval_rc = cmd_eval(eval_args)
        if eval_rc != 0:
            return eval_rc
    print("GRPO + paired evals + review sheets DONE", flush=True)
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
    p.add_argument("--allow-diff", action="append", default=[], help="declare an intentional run-manifest difference (e.g. prompt_role)")
    p.set_defaults(fn=cmd_eval)
    p = sub.add_parser("grpo-plan")
    p.add_argument("--model-gib", type=float, default=9.0); p.add_argument("--seq", type=int, default=2048)
    p.set_defaults(fn=cmd_grpo_plan)
    p = sub.add_parser("grpo")
    p.add_argument("--grader", required=True, help="calib band JSONL made by pipeline.py calib")
    p.add_argument("--template", default="")
    p.add_argument("--out", required=True)
    p.add_argument("--steps", type=int, default=32); p.add_argument("--num-gen", type=int, default=16)
    p.add_argument("--max-completion", type=int, default=0); p.add_argument("--seq", type=int, default=4096)
    p.add_argument("--len-pen", type=float, default=0.05); p.add_argument("--beta", type=float, default=0.02)
    p.add_argument("--lr", type=float, default=1e-5); p.add_argument("--abort-cap", type=float, default=0.3)
    p.add_argument("--model-gib", type=float, default=9.0); p.add_argument("--min-prompts", type=int, default=100)
    p.add_argument("--feasibility", action="store_true", help="allow <min-prompts, label run feasibility only")
    p.add_argument("--eval-set", action="append", default=[])
    p.add_argument("--baseline", action="append", default=[], help="one matching baseline result JSON per --eval-set")
    p.add_argument("--eval-batch", type=int, default=8)
    p.add_argument("--tag", default="")
    p.add_argument("--hypothesis", default="")
    p.add_argument("--criterion", default="")
    p.set_defaults(fn=cmd_grpo)
    args = ap.parse_args()
    return args.fn(args)


if __name__ == "__main__":
    raise SystemExit(main())
