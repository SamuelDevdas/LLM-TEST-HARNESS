#!/usr/bin/env python3
"""Audit teacher traces: stage coverage, route switching, length, finishers.

Gates the trace dataset before it is used for SFT/RL so a "method-shaped"
dataset that never demonstrates adaptation cannot pass silently.

usage: audit_traces.py [train.jsonl ...] [--min-switch FLOAT] [--max-mean-chars INT]
exit 0 clean; exit 1 if a gate fails.
"""
from __future__ import annotations

import argparse
import json
import statistics
import sys
from pathlib import Path

STAGES = ("[FRAME]", "[ROUTE]", "[REASON]", "[REOPEN]", "[ANSWER]")
SWITCH = "[Switching to"
CONFIRM = "[Route confirmed"
FINAL = "FINAL ANSWER:"


def text_of(value) -> str:
    if isinstance(value, list):
        return "\n".join(str(x.get("content", "")) for x in value if isinstance(x, dict))
    return str(value or "")


def audit(rows: list[dict]) -> dict:
    texts = [text_of(r.get("completion", r.get("trace", ""))) for r in rows]
    lengths = [len(t) for t in texts]
    n = len(texts)
    stats = {
        "n": n,
        "missing_stage": {s: sum(s not in t for t in texts) for s in STAGES},
        "no_final": sum(FINAL not in t for t in texts),
        "switch": sum(SWITCH in t for t in texts),
        "confirm": sum(CONFIRM in t for t in texts),
        "mean_chars": round(statistics.mean(lengths), 1) if lengths else 0,
        "median_chars": statistics.median(lengths) if lengths else 0,
    }
    stats["switch_rate"] = round(stats["switch"] / n, 3) if n else 0.0
    return stats


def check(stats: dict, min_switch: float, max_mean_chars: int | None) -> list[str]:
    errors = []
    if stats["n"] == 0:
        errors.append("empty trace set")
    if any(stats["missing_stage"].values()):
        errors.append(f"missing stage: {stats['missing_stage']}")
    if stats["no_final"]:
        errors.append(f"{stats['no_final']} traces lack FINAL ANSWER")
    if stats["switch_rate"] < min_switch:
        errors.append(
            f"switch rate {stats['switch_rate']:.3f} < {min_switch:.3f} "
            f"(route-confirm {stats['confirm']}/{stats['n']}) — traces show ritual, not adaptation"
        )
    if max_mean_chars is not None and stats["mean_chars"] > max_mean_chars:
        errors.append(f"mean trace length {stats['mean_chars']} > {max_mean_chars} chars")
    return errors


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("files", nargs="*", default=["msrf/datagen/data/train-v41.jsonl"])
    ap.add_argument("--min-switch", type=float, default=0.0)
    ap.add_argument("--max-mean-chars", type=int, default=None)
    a = ap.parse_args()
    failed = False
    for path in a.files:
        rows = [json.loads(line) for line in open(path) if line.strip()]
        stats = audit(rows)
        print(f"{path}: n={stats['n']} switch={stats['switch']} ({stats['switch_rate']:.1%}) "
              f"confirm={stats['confirm']} no_final={stats['no_final']} "
              f"mean_chars={stats['mean_chars']} median_chars={stats['median_chars']} "
              f"missing_stage={stats['missing_stage']}")
        for err in check(stats, a.min_switch, a.max_mean_chars):
            print(f"  ✗ {err}")
            failed = True
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
