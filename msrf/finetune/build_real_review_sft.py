#!/usr/bin/env python3
"""Build function-disjoint real-repo SFT train/valid data for PASS/FAIL patch review.

Train/valid functions come from the exposed real-repo pools (pilot/fresh/confirm), with
exact prior eval patches excluded; sealed functions from `NEXT_CASES` are never used here.
Targets are strict PASS/FAIL labels from the hidden probe oracle.
"""
import argparse, ast, json, random
from pathlib import Path

from build_real_review_pilot import (
    REPO, CASES, FRESH_CASES, CONFIRM_CASES, extract, mutated_children, safe_transforms,
    eval_on,
)


def build_rows(case, rng, excluded_codes, max_fail=40, max_pass=40):
    fn = case['name']; orig_src, _ = extract(case['file'], fn)
    tree = ast.parse(orig_src).body[0]
    base_out = eval_on(orig_src, fn, case['probes'])
    if any(t == 'exc' for t, _ in base_out):
        return []
    seen = {ast.unparse(tree) + '\n'}; cands = []
    sources = [('mutation', list(mutated_children(tree))),
               ('safe', list(safe_transforms(tree)))]
    for origin, ts in sources:
        for t in ts:
            try:
                t = ast.fix_missing_locations(t)
                code = ast.unparse(t) + '\n'
                if code in seen or code in excluded_codes:
                    continue
                chk = ast.parse(code).body[0]
                if getattr(chk, 'name', None) != fn:
                    continue
                seen.add(code)
                out = eval_on(code, fn, case['probes'])
            except Exception:
                continue
            if out == base_out:
                if origin != 'safe':
                    continue  # undocumented mutation escaping probes is not PASS
                label = 'PASS'
            else:
                label = 'FAIL'
            if label == 'PASS' and "'reviewed'" in code:
                continue
            diff = sum(1 for b, m in zip(base_out, out) if b != m)
            cands.append((label, diff, code))
    fails = [c for c in cands if c[0] == 'FAIL']
    passes = [c for c in cands if c[0] == 'PASS']
    rng.shuffle(fails); fails.sort(key=lambda c: c[1])
    rng.shuffle(passes)
    chosen = fails[:max_fail] + passes[:max_pass]
    rng.shuffle(chosen)
    rows = []
    for i, (label, diff, code) in enumerate(chosen):
        prompt = (
            'Review this proposed patch to a repository Python function.\n'
            f'Function: {fn} from {case["file"]}\n'
            'Decide whether the patched function behaves identically to the original '
            'on the hidden regression probes for this repository function '
            '(an exception counts as a difference). Reply exactly PASS or FAIL.\n\n'
            f'Original:\n```python\n{orig_src.strip()}\n```\n\n'
            f'Patched:\n```python\n{code.strip()}\n```\n'
        )
        rows.append({'id': f'realsft_{fn}_{i:03d}', 'function': fn,
                     'messages': [{'role': 'user', 'content': prompt},
                                  {'role': 'assistant', 'content': label}]})
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', required=True)
    ap.add_argument('--seed', type=int, default=20270108)
    ap.add_argument('--valid-funcs', type=int, default=5)
    ap.add_argument('--max-fail', type=int, default=40)
    ap.add_argument('--max-pass', type=int, default=40)
    args = ap.parse_args()
    out = Path(args.out); out.mkdir(parents=True, exist_ok=True)
    rng = random.Random(args.seed)
    # exclude exact patched code from prior real eval files if available
    excluded = set()
    for pat in list(Path('/tmp/pi').glob('real-review-*/sealed.jsonl')) + list(Path('/tmp/pi').glob('real-review-*/*.jsonl')):
        try:
            for l in pat.read_text().splitlines():
                if l.strip():
                    r = json.loads(l)
                    if r.get('patched'):
                        excluded.add(r['patched'])
        except Exception:
            pass
    byname = {}
    for c in CASES + FRESH_CASES + CONFIRM_CASES:
        byname[(c['file'], c['name'])] = c
    cases = list(byname.values())
    # ensure disijoint from next sealed functions
    next_rows_p = Path('/tmp/pi/real-review-next/sealed.jsonl')
    next_fns = {json.loads(l)['function'] for l in next_rows_p.read_text().splitlines() if l.strip()} if next_rows_p.exists() else set()
    cases = [c for c in cases if c['name'] not in next_fns]
    rng.shuffle(cases)
    valid = cases[:args.valid_funcs]; train = cases[args.valid_funcs:]
    tr = []; va = []
    for c in train:
        rows = build_rows(c, rng, excluded, args.max_fail, args.max_pass)
        tr.extend(rows)
        if rows: print('train', c['name'], len(rows))
    for c in valid:
        rows = build_rows(c, rng, excluded, args.max_fail, args.max_pass)
        va.extend(rows)
        if rows: print('valid', c['name'], len(rows))
    # fallback if a split empty (should not happen)
    assert tr and va
    for name, rows in (('train', tr), ('valid', va), ('test', va[:10])):
        with open(out / f'{name}.jsonl', 'w') as f:
            for r in rows:
                f.write(json.dumps({'messages': r['messages']}) + '\n')
    meta = {'seed': args.seed, 'train_functions': sorted(set(r['function'] for r in tr)),
            'valid_functions': sorted(set(r['function'] for r in va)),
            'sealed_excluded': sorted(next_fns),
            'train_n': len(tr), 'valid_n': len(va),
            'train_labels': {lab: sum(1 for r in tr if r['messages'][1]['content'] == lab) for lab in ('FAIL', 'PASS')},
            'valid_labels': {lab: sum(1 for r in va if r['messages'][1]['content'] == lab) for lab in ('FAIL', 'PASS')}}
    (out / 'split_meta.json').write_text(json.dumps(meta, indent=1) + '\n')
    print('wrote', meta)


if __name__ == '__main__':
    main()
