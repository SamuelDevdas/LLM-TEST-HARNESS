#!/usr/bin/env python3
"""PatchReview v4: harder two-edit patches on the v3 stateful/multi-branch functions.

Reuses exact finite-domain oracle and AST mutations; composes a second mutation on a
sample of first-level variants, keeps rare-witness FAILs and verified PASSes, balances
labels per function, and writes function-disjoint train/valid/sealed splits.

usage: python build_patchreview_v4.py --out /tmp/pi/patchreview-v4 --seed 20270102
"""
import argparse
import ast
import copy
import json
import random
from pathlib import Path

from build_patchreview import mutated_children, safe_transforms, domain_eval
from build_patchreview_v3 import FUNCTIONS3, SEALED, VALID, TRAIN


def build_hard(spec, rng):
    src = spec['source']; fn_name = spec['name']; one_arg = spec.get('one_arg', False)
    orig_tree = ast.parse(src).body[0]
    orig_src = ast.unparse(orig_tree) + '\n'
    base_out = domain_eval(orig_src, fn_name, spec['domain'], one_arg)
    if any(tag == 'exc' for tag, _ in base_out):
        raise RuntimeError(f'{fn_name} raises on domain')
    trees = list(mutated_children(orig_tree)) + list(safe_transforms(orig_tree))
    rng.shuffle(trees)
    # sample second-level mutations to make subtle multi-edit patches
    second = []
    for t in trees[:50]:
        try:
            secs = list(mutated_children(t))
        except Exception:
            continue
        rng.shuffle(secs)
        second.extend(secs[:3])
    trees.extend(second)
    candidates = []
    seen = {orig_src}
    for tree in trees:
        try:
            code = ast.unparse(tree) + '\n'
            chk = ast.parse(code).body[0]
            if getattr(chk, 'name', None) != fn_name or code in seen:
                continue
            seen.add(code)
            out = domain_eval(code, fn_name, spec['domain'], one_arg)
        except Exception:
            continue
        label = 'PASS' if out == base_out else 'FAIL'
        diff = sum(1 for b, m in zip(base_out, out) if b != m)
        witness = None
        if label == 'FAIL':
            for args, b, m in zip(spec['domain'], base_out, out):
                if b != m:
                    witness = {'input': repr(args[0] if one_arg else list(args)),
                               'expected': b, 'patched': m}
                    break
        if label == 'PASS' and "'reviewed'" in code:
            continue
        candidates.append({'code': code, 'label': label, 'witness': witness,
                           'diff_count': diff, 'domain_n': len(base_out)})
    fails = [c for c in candidates if c['label'] == 'FAIL']
    passes = [c for c in candidates if c['label'] == 'PASS']
    fails.sort(key=lambda c: c['diff_count'] / max(1, c['domain_n']))
    rng.shuffle(passes)
    n_pass = min(len(passes), 6)
    n_fail = min(len(fails), 6, max(2, n_pass) if n_pass else 3)
    chosen = fails[:n_fail] + passes[:n_pass]
    rng.shuffle(chosen)
    rows = []
    for i, c in enumerate(chosen):
        rows.append({
            'id': f'pr4_{fn_name}_{i:02d}', 'function': fn_name, 'family': fn_name,
            'prompt': (
                'Review this proposed patch to a small Python function.\n'
                f"Contract: {spec['contract']}\n"
                f"Valid inputs: {spec['domain_desc']}\n"
                'Decide whether the patched function returns the same result as the original '
                'on EVERY valid input (an exception counts as a different result). '
                'Reply with exactly PASS or FAIL.\n\n'
                f'Original:\n```python\n{orig_src.strip()}\n```\n\n'
                f'Patched:\n```python\n{c["code"].strip()}\n```\n'
            ),
            'expected': c['label'], 'original': orig_src, 'patched': c['code'],
            'witness': c['witness'],
        })
    return rows, {'name': fn_name, 'n': len(rows), 'fails': len(fails), 'passes': len(passes),
                  'selected': len(chosen)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', required=True)
    ap.add_argument('--seed', type=int, default=20270102)
    args = ap.parse_args()
    out = Path(args.out); out.mkdir(parents=True, exist_ok=True)
    rng = random.Random(args.seed)
    rows = []; stats = []
    for spec in FUNCTIONS3:
        r, st = build_hard(spec, rng)
        rows.extend(r); stats.append(st); print(st)
    splits = {'train': [r for r in rows if r['function'] in TRAIN],
              'valid': [r for r in rows if r['function'] in VALID],
              'sealed': [r for r in rows if r['function'] in SEALED]}
    assert set(TRAIN).isdisjoint(SEALED) and set(VALID).isdisjoint(SEALED) and set(TRAIN).isdisjoint(VALID)
    for name, rs in splits.items():
        (out / f'{name}.jsonl').write_text('\n'.join(json.dumps(r) for r in rs) + ('\n' if rs else ''))
    meta = {'name': 'PatchReview v4', 'seed': args.seed,
            'train_fns': TRAIN, 'valid_fns': VALID, 'sealed_fns': SEALED,
            'counts': {k: {'n': len(v), 'FAIL': sum(1 for r in v if r['expected'] == 'FAIL'),
                           'PASS': sum(1 for r in v if r['expected'] == 'PASS')} for k, v in splits.items()},
            'functions': stats}
    (out / 'split_meta.json').write_text(json.dumps(meta, indent=1) + '\n')
    print('splits', meta['counts'])


if __name__ == '__main__':
    main()
