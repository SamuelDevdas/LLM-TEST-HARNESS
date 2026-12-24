#!/usr/bin/env python3
"""Stage-0 pre-flight gate: audit split + baseline calibration BEFORE any training.

Runs (or reuses) base-model eval on the exact sealed split, checks:
- split audit passes (zero cross-split code/pair overlap, no within-split duplicates)
- sealed type balance (min/max type count >= --min-type-ratio when types exist)
- base result IDs/expected values match the sealed eval set
- base accuracy is inside [--min-acc, --max-acc] (default 0.40-0.70)
Exit 2 and decision STOP if any critical check fails; exit 0 only if PREFLIGHT PASS.

usage:
  python3 msrf/finetune/preflight_split.py \
    --train /tmp/pi/ft-syn3-data/train.jsonl \
    --valid /tmp/pi/ft-syn3-data/valid.jsonl \
    --sealed /tmp/pi/ft-syn3-data/eval.jsonl \
    --base-result /tmp/pi/syn3-base.json \
    --out msrf/finetune/results/syn3-preflight.json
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


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--train', required=True)
    ap.add_argument('--valid', required=True)
    ap.add_argument('--sealed', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--base-result', default=None,
                    help='existing base eval JSON; if missing, eval is run automatically')
    ap.add_argument('--model', default='/tmp/pi/qwen35-4b')
    ap.add_argument('--adapter', default=None, help='optional adapter for baseline (usually none)')
    ap.add_argument('--python', default='/tmp/pi/qwen-ft-venv/bin/python')
    ap.add_argument('--eval-script', default=str(HERE / 'eval_qwen35.py'))
    ap.add_argument('--batch-size', type=int, default=8)
    ap.add_argument('--max-tokens', type=int, default=48)
    ap.add_argument('--min-acc', type=float, default=0.40)
    ap.add_argument('--max-acc', type=float, default=0.70)
    ap.add_argument('--min-type-ratio', type=float, default=0.5)
    args = ap.parse_args()

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    base_path = Path(args.base_result) if args.base_result else out.parent / (out.stem + '-base.json')
    warnings = []

    # 1. Split integrity gate
    audit_cmd = [sys.executable, str(HERE / 'audit_split.py'),
                 '--train', args.train, '--valid', args.valid, '--sealed', args.sealed]
    ap_proc = subprocess.run(audit_cmd, capture_output=True, text=True)
    try:
        audit = json.loads(ap_proc.stdout)
    except Exception:
        audit = {'ok': False, 'raw_stdout': ap_proc.stdout[-1000:], 'raw_stderr': ap_proc.stderr[-1000:]}
    split_ok = ap_proc.returncode == 0 and audit.get('ok') is True
    if not split_ok:
        warnings.append('SPLIT_AUDIT_FAILED')

    # 2. Sealed type balance
    sealed_types = (audit.get('files', {}).get('sealed', {}) or {}).get('types') or {}
    type_ratio = None
    balance_ok = True
    if len(sealed_types) >= 2 and max(sealed_types.values()) > 0:
        type_ratio = round(min(sealed_types.values()) / max(sealed_types.values()), 3)
        if type_ratio < args.min_type_ratio:
            balance_ok = False
            warnings.append(f'TYPE_IMBALANCE: sealed min/max ratio {type_ratio} < {args.min_type_ratio}')

    # 3. Load sealed rows to verify base result alignment
    sealed_rows = [json.loads(l) for l in Path(args.sealed).read_text().splitlines() if l.strip()]
    sealed_expected = {r['id']: r['expected'] for r in sealed_rows}
    sealed_sha = hashlib.sha256(Path(args.sealed).read_bytes()).hexdigest()

    # 4. Run base eval if no base result exists
    if not base_path.exists():
        cmd = [args.python, args.eval_script, '--model', args.model, '--eval', args.sealed,
               '--out', str(base_path), '--batch-size', str(args.batch_size),
               '--max-tokens', str(args.max_tokens)]
        if args.adapter:
            cmd += ['--adapter', args.adapter]
        ev = subprocess.run(cmd, text=True)
        if ev.returncode != 0:
            raise SystemExit(f'baseline eval failed (exit {ev.returncode})')

    base = json.loads(base_path.read_text())
    rows = base.get('rows', [])
    n = len(sealed_rows)
    ids_match = (len(rows) == n
                 and {r['id'] for r in rows} == set(sealed_expected)
                 and all(r.get('expected') == sealed_expected.get(r['id']) for r in rows))
    if not ids_match:
        warnings.append('BASE_RESULT_MISMATCH: rows/ids/expected do not match sealed eval')
    exact = int(base.get('exact', sum(1 for r in rows if r.get('exact'))))
    acc = exact / n if n else 0.0
    parsed = int(base.get('parsed', 0))
    parse_rate = parsed / n if n else 0.0
    range_ok = args.min_acc <= acc <= args.max_acc
    if not range_ok:
        warnings.append(f'BASE_OUT_OF_RANGE: accuracy {acc:.1%} outside {args.min_acc:.0%}-{args.max_acc:.0%}')
    if parse_rate < 1.0:
        warnings.append(f'BASE_PARSE_INCOMPLETE: {parse_rate:.1%} parsed')

    ok = split_ok and balance_ok and ids_match and range_ok
    report = {
        'ok': ok,
        'decision': 'PREFLIGHT PASS' if ok else 'STOP — fix before training',
        'sealed_sha256': sealed_sha,
        'split_audit_ok': split_ok,
        'type_balance_ok': balance_ok,
        'sealed_types': sealed_types,
        'sealed_type_min_max_ratio': type_ratio,
        'base_result': str(base_path),
        'base_result_ids_match': ids_match,
        'baseline': {'exact': exact, 'n': n, 'accuracy': round(acc, 4),
                     'wilson95': wilson(exact, n), 'parsed': parsed,
                     'parse_rate': round(parse_rate, 4)},
        'range_check': {'min_acc': args.min_acc, 'max_acc': args.max_acc, 'in_range': range_ok},
        'warnings': warnings,
        'commands': {'audit': ' '.join(audit_cmd)},
    }
    text = json.dumps(report, indent=2)
    print(text)
    out.write_text(text + '\n')
    if not ok:
        raise SystemExit(2)


if __name__ == '__main__':
    main()
