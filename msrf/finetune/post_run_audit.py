#!/usr/bin/env python3
"""Mandatory post-run audit for a fine-tuning A/B experiment.

Runs the split integrity gate, verifies raw result files/IDs consistency, recomputes
paired stats + Wilson CIs, and flags missing seeds/sham/calibration. Prints a compact
JSON checklist and writes optional report. Non-zero exit if split check fails or if
result IDs do not match the sealed eval set.

usage:
  python post_run_audit.py \
    --train /tmp/pi/ft-syn3-data/train.jsonl \
    --valid /tmp/pi/ft-syn3-data/valid.jsonl \
    --sealed /tmp/pi/ft-syn3-data/eval.jsonl \
    --base /tmp/pi/syn3-base.json \
    --run s0=/tmp/pi/syn3-s0.json --run s1=/tmp/pi/syn3-s1.json \
    --run s2=/tmp/pi/syn3-s2.json --sham sham=/tmp/pi/syn3-sham.json \
    --out msrf/finetune/results/syn3-post-run-audit.json
"""
import argparse
import hashlib
import json
import math
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def wilson(k, n, z=1.96):
    if n == 0:
        return [0.0, 0.0]
    p = k / n
    den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return [round(max(0.0, c - h), 4), round(min(1.0, c + h), 4)]


def mcnemar(m1, m2, ids):
    win = sum(1 for i in ids if m2[i] and not m1[i])
    loss = sum(1 for i in ids if m1[i] and not m2[i])
    n = win + loss
    if n == 0:
        return win, loss, 1.0
    p = min(1.0, 2 * sum(math.comb(n, k) / 2 ** n for k in range(0, min(win, loss) + 1)))
    return win, loss, round(p, 5)


def load_result(path):
    d = json.loads(Path(path).read_text())
    rows = d.get('rows', [])
    return d, {r['id']: bool(r['exact']) for r in rows}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--train', required=True)
    ap.add_argument('--valid', required=True)
    ap.add_argument('--sealed', required=True)
    ap.add_argument('--base', required=True)
    ap.add_argument('--run', action='append', default=[], help='name=results.json (repeat)')
    ap.add_argument('--sham', default=None, help='name=results.json')
    ap.add_argument('--out', default=None)
    args = ap.parse_args()

    # 1. split integrity gate
    audit_cmd = [sys.executable, str(HERE / 'audit_split.py'),
                 '--train', args.train, '--valid', args.valid, '--sealed', args.sealed]
    proc = subprocess.run(audit_cmd, capture_output=True, text=True)
    try:
        split_audit = json.loads(proc.stdout)
    except Exception:
        split_audit = {'ok': False, 'raw_stdout': proc.stdout[-1000:], 'raw_stderr': proc.stderr[-1000:]}
    split_ok = (proc.returncode == 0 and split_audit.get('ok') is True)

    base, mb = load_result(args.base)
    base_rows = {r['id']: r for r in base['rows']}
    ids = sorted(mb)
    n = len(ids)
    warnings = []
    if not split_ok:
        warnings.append('SPLIT_AUDIT_FAILED: cross-split/duplicate leakage; result invalid')
    if n == 0:
        warnings.append('EMPTY_BASE_EVAL')

    runs = {}
    for spec in args.run:
        if '=' not in spec:
            raise SystemExit(f'bad --run {spec!r}; use name=path')
        name, path = spec.split('=', 1)
        d, m = load_result(path)
        ids_ok = (len(d.get('rows', [])) == n and all(r['id'] in mb for r in d.get('rows', [])))
        if not ids_ok:
            warnings.append(f'{name}: result IDs/size do not match base eval')
        w, l, p = mcnemar(mb, m, ids) if ids_ok else (None, None, None)
        runs[name] = {'exact': d['exact'], 'n': d.get('n', len(d.get('rows', []))),
                      'accuracy': round(d.get('accuracy', d['exact'] / max(1, n)), 4),
                      'delta_pp': round(100 * (d['exact'] - base['exact']) / max(1, n), 2),
                      'wilson95': wilson(d['exact'], n), 'wins': w, 'losses': l, 'p_mcnemar': p,
                      'ids_ok': ids_ok, 'path': path}

    sham = None
    if args.sham:
        if '=' not in args.sham:
            raise SystemExit('bad --sham; use name=path')
        sname, spath = args.sham.split('=', 1)
        d, m = load_result(spath)
        ids_ok = (len(d.get('rows', [])) == n and all(r['id'] in mb for r in d.get('rows', [])))
        if not ids_ok:
            warnings.append(f'{sname}: sham result IDs/size do not match base eval')
        sham = {'name': sname, 'exact': d['exact'], 'accuracy': round(d.get('accuracy', d['exact'] / max(1, n)), 4),
                'ids_ok': ids_ok, 'path': spath}
        if d['exact'] / max(1, n) > 0.05:
            warnings.append(f'{sname}: sham accuracy unusually high ({d["exact"]}/{n}); check control')

    seed_names = [k for k in runs if k.startswith('s') and k[1:].isdigit()]
    if len(seed_names) < 3:
        warnings.append(f'only {len(seed_names)} numbered seeds found (need >=3)')
    if not sham:
        warnings.append('no sham control supplied')
    base_acc = base['exact'] / max(1, n)
    if not (0.40 <= base_acc <= 0.70):
        warnings.append(f'base accuracy {base_acc:.1%} outside 40-70% target (headroom/floor risk)')

    report = {
        'split_audit_ok': split_ok,
        'split_audit': {k: split_audit.get(k) for k in ('files', 'duplicates_within', 'overlap_codes', 'overlap_pairs', 'ok')},
        'sealed_sha256': hashlib.sha256(Path(args.sealed).read_bytes()).hexdigest(),
        'base': {'exact': base['exact'], 'n': n, 'accuracy': round(base_acc, 4), 'wilson95': wilson(base['exact'], n),
                 'path': args.base},
        'runs': runs,
        'sham': sham,
        'warnings': warnings,
        'ok': split_ok and not any(w.startswith(('SPLIT', 'EMPTY')) or 'IDs/size do not match' in w for w in warnings),
    }
    text = json.dumps(report, indent=2)
    print(text)
    if args.out:
        Path(args.out).write_text(text + '\n')
    if not report['ok']:
        raise SystemExit(2)


if __name__ == '__main__':
    main()
