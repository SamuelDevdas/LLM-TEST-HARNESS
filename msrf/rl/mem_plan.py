#!/usr/bin/env python3
"""Estimate safe batch / seq / num_generations from available unified memory.

Empirical model for a dense 4B with LoRA, based on our measured GRPO peak
(19.1 GB at seq 2048, num_generations 8, weights ~9 GB => ~1.25 GB per 2048-token
sequence of activations/rollouts). Treat the result as a starting point: measure
the real peak on the first run and update the constants if off.

usage:
  python msrf/rl/mem_plan.py [--total-gib 128] [--model-gib 9] [--seq 2048]
                             [--reserve-gib 8] [--fraction 0.70] [--max-batch 32]
prints a JSON recommendation for batch size / num_generations and estimated peak.
"""
from __future__ import annotations

import argparse
import json
import subprocess

# measured: 4B dense LoRA, seq 2048, batch 8 -> peak 19.1 GB (weights ~9 GB)
ACT_GIB_PER_2048_SEQ = 1.25


def detect_total_gib() -> float:
    try:
        out = subprocess.check_output(["sysctl", "-n", "hw.memsize"], text=True).strip()
        return int(out) / (1024 ** 3)
    except Exception:
        return 128.0


def act_gib_per_seq(seq: int) -> float:
    return ACT_GIB_PER_2048_SEQ * (seq / 2048.0)


def plan(total_gib: float, model_gib: float, seq: int, reserve_gib: float,
         fraction: float, max_batch: int) -> dict:
    budget = total_gib * fraction - reserve_gib
    avail = budget - model_gib
    per_seq = act_gib_per_seq(seq)
    max_batch = int(max(1, min(max_batch, avail // per_seq))) if per_seq > 0 else max_batch
    return {
        "total_gib": round(total_gib, 1),
        "budget_gib": round(budget, 1),
        "model_gib": model_gib,
        "seq": seq,
        "act_gib_per_seq": round(per_seq, 2),
        "recommended_batch": max_batch,
        "recommended_num_generations": max_batch,
        "estimated_peak_gib": round(model_gib + max_batch * per_seq, 1),
        "note": "raise batch/num_generations or seq only after measuring actual peak",
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--total-gib", type=float, default=None, help="default: detect via sysctl")
    ap.add_argument("--model-gib", type=float, default=9.0)
    ap.add_argument("--seq", type=int, default=2048)
    ap.add_argument("--reserve-gib", type=float, default=8.0)
    ap.add_argument("--fraction", type=float, default=0.70)
    ap.add_argument("--max-batch", type=int, default=32)
    a = ap.parse_args()
    total = a.total_gib if a.total_gib is not None else detect_total_gib()
    print(json.dumps(plan(total, a.model_gib, a.seq, a.reserve_gib, a.fraction, a.max_batch), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
