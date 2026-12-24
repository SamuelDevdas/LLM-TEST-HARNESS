#!/usr/bin/env python3
"""Append a validated, explainable experiment record to the append-only registry.

Safety: refuses duplicate IDs, refuses PASS when the post-run audit failed / is missing
seeds or sham / has unacknowledged warnings, and never edits existing rows.

usage:
  python record_experiment.py --id 20261224-synexec-v3 --stage confirm \
    --hypothesis "QLoRA on oracle code outputs generalises to a fresh executable family" \
    --variable "4B QLoRA vs base on SynExec v3" \
    --criterion "primary sealed delta >= +8pp AND exact McNemar p < 0.05; sham near 0" \
    --audit msrf/finetune/results/syn3-post-run-audit.json \
    --verdict PASS --reason "all 3 seeds p<.05, +12/+8/+7.5pp; sham 1/240" \
    --artifact msrf/reports/syn-exec-v3-qlora.html
"""
import argparse
import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path


def git_commit():
    try:
        return subprocess.check_output(['git', 'rev-parse', '--short', 'HEAD'], text=True).strip()
    except Exception:
        return None


def compact_runs(runs):
    out = {}
    for name, r in (runs or {}).items():
        out[name] = {k: r.get(k) for k in (
            'exact', 'n', 'accuracy', 'delta_pp', 'wins', 'losses', 'p_mcnemar',
            'parse_rate', 'eval_seconds', 's_per_item', 'train_seconds', 'train_peak_gb')}
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--id', required=True, help='YYYYMMDD-<tag>-vN')
    ap.add_argument('--stage', choices=['screen', 'confirm', 'retract'], default='confirm')
    ap.add_argument('--hypothesis', required=True)
    ap.add_argument('--variable', required=True)
    ap.add_argument('--criterion', required=True)
    ap.add_argument('--audit', required=True, help='post_run_audit.py JSON path')
    ap.add_argument('--verdict', required=True, choices=['PASS', 'REJECT', 'FLAG', 'RETRACTED'])
    ap.add_argument('--reason', required=True)
    ap.add_argument('--artifact', action='append', default=[])
    ap.add_argument('--acknowledge-warnings', action='store_true',
                    help='required to record PASS if post-run audit emitted warnings')
    ap.add_argument('--min-seed-delta-pp', type=float, default=None,
                    help='optional PASS gate: every numbered seed delta_pp >= this')
    ap.add_argument('--max-mcnemar-p', type=float, default=None,
                    help='optional PASS gate: every numbered seed McNemar p < this')
    ap.add_argument('--registry', default='msrf/finetune/results/registry.jsonl')
    ap.add_argument('--commit', default=None)
    args = ap.parse_args()

    audit_path = Path(args.audit)
    if not audit_path.exists():
        raise SystemExit(f'audit file not found: {audit_path}')
    audit = json.loads(audit_path.read_text())
    warnings = audit.get('warnings') or []
    runs = audit.get('runs') or {}
    seed_names = [k for k in runs if k.startswith('s') and k[1:].isdigit()]
    sham = audit.get('sham')

    if args.verdict == 'PASS':
        failures = []
        if not audit.get('ok'):
            failures.append('post-run audit ok is not true')
        if not audit.get('split_audit_ok'):
            failures.append('split audit failed')
        if not sham:
            failures.append('no sham control present')
        if len(seed_names) < 3:
            failures.append(f'only {len(seed_names)} numbered seeds (need >=3)')
        if warnings and not args.acknowledge_warnings:
            failures.append(f'{len(warnings)} audit warning(s) not acknowledged')
        if args.min_seed_delta_pp is not None or args.max_mcnemar_p is not None:
            for sn in seed_names:
                r = runs.get(sn, {})
                if args.min_seed_delta_pp is not None and (r.get('delta_pp') is None or r['delta_pp'] < args.min_seed_delta_pp):
                    failures.append(f'{sn}: delta_pp {r.get("delta_pp")} < {args.min_seed_delta_pp}')
                if args.max_mcnemar_p is not None and (r.get('p_mcnemar') is None or r['p_mcnemar'] >= args.max_mcnemar_p):
                    failures.append(f'{sn}: p_mcnemar {r.get("p_mcnemar")} >= {args.max_mcnemar_p}')
        if failures:
            raise SystemExit('REFUSED PASS: ' + '; '.join(failures))

    registry = Path(args.registry)
    registry.parent.mkdir(parents=True, exist_ok=True)
    if registry.exists():
        for line in registry.read_text().splitlines():
            if line.strip() and json.loads(line).get('id') == args.id:
                raise SystemExit(f'duplicate registry id: {args.id}')

    rec = {
        'schema_version': 1,
        'id': args.id,
        'timestamp_utc': datetime.now(timezone.utc).isoformat(timespec='seconds'),
        'stage': args.stage,
        'hypothesis': args.hypothesis,
        'variable': args.variable,
        'criterion': args.criterion,
        'criterion_gates': {'min_seed_delta_pp': args.min_seed_delta_pp,
                            'max_mcnemar_p': args.max_mcnemar_p},
        'verdict': args.verdict,
        'reason': args.reason,
        'commit': args.commit or git_commit(),
        'audit_path': str(audit_path),
        'audit_ok': bool(audit.get('ok')),
        'split_audit_ok': bool(audit.get('split_audit_ok')),
        'sealed_sha256': audit.get('sealed_sha256'),
        'warnings': warnings,
        'base': audit.get('base'),
        'runs': compact_runs(runs),
        'sham': sham,
        'efficiency': audit.get('efficiency'),
        'artifacts': args.artifact,
    }
    with registry.open('a') as f:
        f.write(json.dumps(rec, ensure_ascii=False) + '\n')
    print(json.dumps({'recorded': args.id, 'registry': str(registry), 'verdict': args.verdict,
                      'audit_ok': rec['audit_ok'], 'warnings': len(warnings)}, indent=2))


if __name__ == '__main__':
    main()
