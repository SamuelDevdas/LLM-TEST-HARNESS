#!/usr/bin/env python3
"""Regrade raw MSRF outputs with the current verifier, then report stats.

Never trusts cached ``rows[].correct`` flags: they may have been produced by an
older grader. Dataset IDs supply canonical query/expected values.

Examples:
  python stats.py --dataset /tmp/pi/msrf-build/val-24.json evalr-base.json
  python stats.py --dataset /tmp/pi/msrf-build/val-24.json --compare evalr-base.json eval-grpo-band-fixed.json
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from msrf.eval.provenance import check_pair


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    if n == 0:
        return 0.0, 0.0
    p = k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return max(0.0, (c - h) / d), min(1.0, (c + h) / d)


def exact_mcnemar(a: dict[str, bool], b: dict[str, bool]) -> tuple[int, int, float]:
    """Return A-only, B-only, and two-sided exact binomial p-value."""
    ids = sorted(set(a) & set(b))
    a_only = sum(a[i] and not b[i] for i in ids)
    b_only = sum(not a[i] and b[i] for i in ids)
    discordant = a_only + b_only
    if discordant == 0:
        return a_only, b_only, 1.0
    k = min(a_only, b_only)
    p = min(1.0, 2 * sum(math.comb(discordant, i) for i in range(k + 1)) / (2**discordant))
    return a_only, b_only, p


def load_verifier():
    path = Path(__file__).resolve().parents[1] / "rl" / "rewards.py"
    spec = importlib.util.spec_from_file_location("msrf_rewards", path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Cannot load verifier: {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def regrade(result_path: str, dataset: dict[str, dict], verifier, max_tokens: int | None = None) -> dict[str, bool]:
    data = json.loads(Path(result_path).read_text())
    rows = data.get("rows", [])
    manifest = data.get("run_manifest") or {}
    cap = max_tokens or manifest.get("max_tokens")
    if not rows:
        raise ValueError(f"No result rows in {result_path}")
    scored: dict[str, bool] = {}
    for row in rows:
        item_id = row["id"]
        if item_id not in dataset:
            raise ValueError(f"{result_path}: id {item_id!r} is absent from the supplied dataset")
        if "out" not in row:
            raise ValueError(f"{result_path}: row {item_id!r} has no raw output to regrade")
        item = dataset[item_id]
        for field in ("expected", "expected_type"):
            if field in row and str(row[field]) != str(item[field]):
                raise ValueError(
                    f"{result_path}: {item_id} {field} differs from dataset; refusing comparison"
                )
        if item_id in scored:
            raise ValueError(f"{result_path}: duplicate result id {item_id!r}")
        is_capped = bool(row.get("capped") or row.get("finish_reason") == "length"
                         or (cap and int(row.get("out_tokens", 0)) >= int(cap)))
        grade = verifier.is_correct(row["out"], item["expected"], item["expected_type"], item["query"])
        # If a capped output has no explicit final/boxed answer, never let a lucky
        # number/letter in unfinished reasoning count as success. A clear final answer
        # emitted before the cap can still be graded; cap status is reported separately.
        explicit = str(grade.get("via", "")).startswith(("final_answer", "boxed"))
        scored[item_id] = bool(grade["pass_"]) and not (is_capped and not explicit)
    return scored


def print_score(label: str, scores: dict[str, bool], capped: int = 0) -> None:
    n = len(scores)
    k = sum(scores.values())
    lo, hi = wilson(k, n)
    print(f"{label}: {k}/{n} = {k/n:.3f}; Wilson 95% CI {lo:.3f}-{hi:.3f} (regraded; capped={capped}, counted as no answer)")


def count_capped(path: str, max_tokens: int | None = None) -> int:
    d = json.loads(Path(path).read_text()); m = d.get('run_manifest') or {}; cap = max_tokens or m.get('max_tokens')
    return sum(1 for r in d.get('rows', []) if r.get('capped') or r.get('finish_reason') == 'length'
               or (cap and int(r.get('out_tokens', 0)) >= int(cap)))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", required=True, help="Canonical JSON eval dataset used for these outputs")
    parser.add_argument("--compare", nargs=2, metavar=("A.json", "B.json"), help="Paired exact McNemar comparison")
    parser.add_argument("--max-tokens", type=int, default=None, help="cap for legacy result files without manifests")
    parser.add_argument("--allow-legacy", action="store_true", help="allow compare when manifests are missing (prints warning)")
    parser.add_argument("--allow-diff", action="append", default=[], help="explicitly allow one manifest field to differ (e.g. prompt_role for a role ablation)")
    parser.add_argument("results", nargs="*", help="One or more result JSON files, unless --compare is used")
    args = parser.parse_args()

    raw = json.loads(Path(args.dataset).read_text())
    dataset_rows = raw.get("rows", raw) if isinstance(raw, dict) else raw
    dataset = {row["id"]: row for row in dataset_rows}
    if len(dataset) != len(dataset_rows):
        raise ValueError("Dataset contains duplicate IDs")
    verifier = load_verifier()

    if args.compare:
        path_a, path_b = args.compare
        da, db = json.loads(Path(path_a).read_text()), json.loads(Path(path_b).read_text())
        mismatches = check_pair(da.get('run_manifest'), db.get('run_manifest'), allow_legacy=args.allow_legacy,
                                allow_differences=tuple(args.allow_diff))
        if mismatches and not args.allow_legacy:
            raise SystemExit('REFUSE COMPARISON: ' + '; '.join(mismatches))
        if mismatches:
            print('WARNING:', '; '.join(mismatches))
        a = regrade(path_a, dataset, verifier, args.max_tokens)
        b = regrade(path_b, dataset, verifier, args.max_tokens)
        ids = sorted(set(a) & set(b))
        if not ids:
            raise ValueError("Compared result files have no shared item IDs")
        aa = {i: a[i] for i in ids}
        bb = {i: b[i] for i in ids}
        print_score(path_a, aa, count_capped(path_a, args.max_tokens))
        print_score(path_b, bb, count_capped(path_b, args.max_tokens))
        a_only, b_only, p = exact_mcnemar(aa, bb)
        delta = (sum(bb.values()) - sum(aa.values())) / len(ids)
        print(f"paired delta B-A: {delta:+.3f}; A-only {a_only}; B-only {b_only}; exact McNemar p={p:.4f}")
        return 0

    if not args.results:
        parser.error("provide result files or --compare A.json B.json")
    for path in args.results:
        print_score(path, regrade(path, dataset, verifier, args.max_tokens), count_capped(path, args.max_tokens))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
