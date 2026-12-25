#!/usr/bin/env python3
"""Audit real-repo patch-review labels.

For every PASS row: the patched source must be a safe behavior-preserving transform of
the original (local rename / return materialization / reversed equality). Probe-escaping
mutations are NOT allowed to be PASS. For every FAIL row: witness args must execute to a
different result between original and patched. Also checks duplicate IDs and optional
function-disjointness against split_meta train/valid functions.

usage: python audit_real_labels.py --data sealed.jsonl [--split-meta meta.json] --out audit.json
Exit 2 on any failure.
"""
import argparse
import ast
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from build_real_review_pilot import safe_transforms, eval_on


def safe_codes(orig_src):
    tree = ast.parse(orig_src).body[0]
    out = set()
    for t in safe_transforms(tree):
        try:
            t = ast.fix_missing_locations(t)
            out.add(ast.unparse(t) + '\n')
        except Exception:
            pass
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--data', required=True)
    ap.add_argument('--split-meta', default=None)
    ap.add_argument('--out', default=None)
    args = ap.parse_args()
    rows = [json.loads(l) for l in Path(args.data).read_text().splitlines() if l.strip()]
    ids = [r['id'] for r in rows]
    problems = []
    if len(ids) != len(set(ids)):
        problems.append('duplicate ids')
    if args.split_meta and Path(args.split_meta).exists():
        meta = json.loads(Path(args.split_meta).read_text())
        trainf = set(meta.get('train_functions', []) + meta.get('train_fns', []))
        validf = set(meta.get('valid_functions', []) + meta.get('valid_fns', []))
        overlap = set(r['function'] for r in rows) & (trainf | validf)
        if overlap:
            problems.append(f'function overlap with train/valid: {sorted(overlap)}')
    for r in rows:
        try:
            if r['expected'] == 'PASS':
                allowed = safe_codes(r['original'])
                if r['patched'] not in allowed:
                    problems.append(f"{r['id']}: PASS not in verified safe transforms")
            elif r['expected'] == 'FAIL':
                w = r.get('witness')
                if not w or 'args' not in w:
                    problems.append(f"{r['id']}: FAIL missing witness args")
                    continue
                args_t = tuple(w['args'])
                a = eval_on(r['original'], r['function'], [args_t])
                b = eval_on(r['patched'], r['function'], [args_t])
                if a == b:
                    problems.append(f"{r['id']}: witness does not differ")
            else:
                problems.append(f"{r['id']}: unexpected label {r['expected']}")
        except Exception as e:
            problems.append(f"{r['id']}: audit error {type(e).__name__}: {e}")
    report = {'data': args.data, 'n': len(rows), 'ok': not problems, 'problems': problems}
    print(json.dumps(report, indent=2))
    if args.out:
        Path(args.out).write_text(json.dumps(report, indent=2) + '\n')
    if problems:
        raise SystemExit(2)


if __name__ == '__main__':
    main()
