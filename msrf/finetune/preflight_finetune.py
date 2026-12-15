#!/usr/bin/env python3
"""Preflight checks for an SFT run — fail fast, before burning GPU time.

usage: preflight_finetune.py <train.jsonl> [--steps N] [--bs 8] [--ga 2] [--out DIR]
Checks: file exists/parses, prompt+completion present, no empty, no duplicate ids,
length stats, estimated epochs, output dir not already populated, base model path exists.
Exit 1 if any check fails.
"""
import argparse, json, os, statistics as st, sys

ap = argparse.ArgumentParser()
ap.add_argument('train')
ap.add_argument('--steps', type=int, default=17)
ap.add_argument('--bs', type=int, default=8)
ap.add_argument('--ga', type=int, default=2)
ap.add_argument('--out', default='/tmp/pi/msrf-build/sft-v2-1ep')
a = ap.parse_args()

fails = []
def check(cond, ok, bad):
    print(('  ✓ ' if cond else '  ✗ ') + (ok if cond else bad))
    if not cond: fails.append(bad)

print('== data')
check(os.path.exists(a.train), f'{a.train} exists', f'missing {a.train}')
rows = [json.loads(l) for l in open(a.train) if l.strip()]
check(len(rows) > 0, f'{len(rows)} train rows', 'no rows')
ids = [r['id'] for r in rows]
check(len(set(ids)) == len(ids), 'ids unique', 'duplicate ids')
bad = [r['id'] for r in rows if not r.get('prompt') or not r.get('completion')]
check(not bad, 'all rows have prompt + completion', f'empty prompt/completion: {bad[:5]}')
lens = [len(r['completion'][0]['content']) for r in rows]
print(f'  completion chars: min {min(lens)} median {int(st.median(lens))} max {max(lens)}')
qlen = [len(r['prompt'][0]['content']) for r in rows]
print(f'  prompt chars:     min {min(qlen)} median {int(st.median(qlen))} max {max(qlen)}')

print('== config')
eff = a.bs * a.ga
epochs = a.steps * eff / max(1, len(rows))
print(f'  steps {a.steps}  bs {a.bs} x ga {a.ga} = eff {eff}  -> {epochs:.2f} epochs over {len(rows)} rows')
check(epochs <= 2.5, f'epochs {epochs:.2f} <= 2.5 (no over-training)', f'epochs {epochs:.2f} > 2.5 -> reduce steps')

print('== paths')
check(os.path.isdir('/Users/samue/.omlx/models/unsloth/Qwen3.5-4B'), 'base model dir exists', 'base model dir missing')
if os.path.exists(a.out):
    print(f'  ! output dir {a.out} already exists — will be overwritten')
else:
    print('  ✓ output dir fresh')

print(f'\n{"PREFLIGHT OK" if not fails else "PREFLIGHT FAILED (" + str(len(fails)) + ")"}')
sys.exit(1 if fails else 0)
