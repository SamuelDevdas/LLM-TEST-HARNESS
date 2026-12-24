#!/usr/bin/env python3
"""PatchReview v3: harder stateful/multi-branch private functions, function-disjoint splits.

Reuses the AST-mutation + exact finite-domain oracle from build_patchreview.py.
usage: python build_patchreview_v3.py --out /tmp/pi/patchreview-v3 --seed 20270101
"""
import argparse
import itertools
import json
import random
from pathlib import Path

from build_patchreview import build_function


def seqs(items, max_len):
    return [list(p) for n in range(0, max_len + 1) for p in itertools.product(items, repeat=n)]


FUNCTIONS3 = [
    {
        'name': 'pipeline_ok',
        'contract': 'pipeline_ok(steps) processes step names sequentially: "load" marks loaded; "validate" fails if nothing was loaded; "save" fails unless validated; "fail" always fails; other steps do nothing. Return True iff processing never fails. steps is a list of length 0..3 over {"load","validate","save","fail"}.',
        'domain_desc': 'list of step names, length 0..3 over {"load","validate","save","fail"}',
        'domain': [(s,) for s in seqs(['load', 'validate', 'save', 'fail'], 3)],
        'source': 'def pipeline_ok(steps):\n    loaded = False\n    validated = False\n    for step in steps:\n        if step == "load":\n            loaded = True\n        elif step == "validate":\n            if not loaded:\n                return False\n            validated = True\n        elif step == "save":\n            if not validated:\n                return False\n        elif step == "fail":\n            return False\n    return True\n',
        'one_arg': True,
    },
    {
        'name': 'apply_commands',
        'contract': 'apply_commands(start, commands) starts at value=start, applies each command in order (inc: +1, double: *2, reset: 0), then caps the value at 5 after each command. start is int 0..2; commands is a list of length 0..2 over {"inc","double","reset"}.',
        'domain_desc': 'start int 0..2; commands list length 0..2 over {"inc","double","reset"}',
        'domain': [(s, c) for s in range(0, 3) for c in seqs(['inc', 'double', 'reset'], 2)],
        'source': 'def apply_commands(start, commands):\n    value = start\n    for cmd in commands:\n        if cmd == "inc":\n            value += 1\n        elif cmd == "double":\n            value *= 2\n        elif cmd == "reset":\n            value = 0\n        if value > 5:\n            value = 5\n    return value\n',
    },
    {
        'name': 'route_path',
        'contract': 'route_path(path) maps "/health" to "health"; paths starting "/api/" ending "/users" to "users"; ending "/orders" to "orders"; other "/api/" paths to "api"; "/static/" paths to "static"; everything else to "not_found". path is one of a fixed set of test strings.',
        'domain_desc': 'path in {"/health","/api/users","/api/orders","/api/x","/api/","/static/a","/static/","/","/other"}',
        'domain': [(p,) for p in ('/health', '/api/users', '/api/orders', '/api/x', '/api/', '/static/a', '/static/', '/', '/other')],
        'source': 'def route_path(path):\n    if path == "/health":\n        return "health"\n    if path.startswith("/api/"):\n        if path.endswith("/users"):\n            return "users"\n        if path.endswith("/orders"):\n            return "orders"\n        return "api"\n    if path.startswith("/static/"):\n        return "static"\n    return "not_found"\n',
    },
    {
        'name': 'merge_config',
        'contract': 'merge_config(defaults, overrides) returns a new dict with defaults updated by only the non-None entries of overrides; inputs are small fixed dicts.',
        'domain_desc': 'defaults in {a:0, a:0+b:1, b:1}; overrides in {{}, {a:2}, {b:2,c:3}, {a:None}}',
        'domain': [(d, o) for d in ({'a': 0}, {'a': 0, 'b': 1}, {'b': 1})
                   for o in ({}, {'a': 2}, {'b': 2, 'c': 3}, {'a': None})],
        'source': 'def merge_config(defaults, overrides):\n    merged = dict(defaults)\n    for key, value in overrides.items():\n        if value is not None:\n            merged[key] = value\n    return merged\n',
    },
    {
        'name': 'retry_action',
        'contract': 'retry_action(attempt, error, budget_left): "auth" always stops; budget_left <= 0 stops; "timeout" retries if attempt < 3; "server" retries if attempt < 2; otherwise returns "fail". attempt is int 0..3, error in {timeout,auth,server}, budget_left int 0..2.',
        'domain_desc': 'attempt int 0..3, error in {"timeout","auth","server"}, budget_left int 0..2',
        'domain': [(a, e, b) for a in range(0, 4) for e in ('timeout', 'auth', 'server') for b in range(0, 3)],
        'source': 'def retry_action(attempt, error, budget_left):\n    if error == "auth":\n        return "stop"\n    if budget_left <= 0:\n        return "stop"\n    if error == "timeout" and attempt < 3:\n        return "retry"\n    if error == "server" and attempt < 2:\n        return "retry"\n    return "fail"\n',
    },
    {
        'name': 'score_candidate',
        'contract': 'score_candidate(skills, years, referrer): python +2, sql +1, go +2; years >=3 gives +3, elif years >=1 gives +1; referrer +1; cap final score at 7. skills is any subset of {python,sql,go}; years is int 0..4; referrer is bool.',
        'domain_desc': 'skills any subset of {python,sql,go}; years 0..4; referrer bool',
        'domain': [([s for s, keep in zip(('python', 'sql', 'go'), mask) if keep], y, r)
                   for mask in itertools.product((False, True), repeat=3)
                   for y in range(0, 5) for r in (False, True)],
        'source': 'def score_candidate(skills, years, referrer):\n    score = 0\n    if "python" in skills:\n        score += 2\n    if "sql" in skills:\n        score += 1\n    if "go" in skills:\n        score += 2\n    if years >= 3:\n        score += 3\n    elif years >= 1:\n        score += 1\n    if referrer:\n        score += 1\n    if score > 7:\n        score = 7\n    return score\n',
    },
    {
        'name': 'decode_frames',
        'contract': 'decode_frames(frames) maps tokens sequentially: H appends "head" and sets pending=True; D appends "data" if pending else "skip", and clears pending; X appends "end" and clears pending. frames is a list of length 0..3 over {"H","D","X"}.',
        'domain_desc': 'list of tokens length 0..3 over {"H","D","X"}',
        'domain': [(f,) for f in seqs(['H', 'D', 'X'], 3)],
        'source': 'def decode_frames(frames):\n    out = []\n    pending = False\n    for token in frames:\n        if token == "H":\n            out.append("head")\n            pending = True\n        elif token == "D":\n            if pending:\n                out.append("data")\n            else:\n                out.append("skip")\n            pending = False\n        elif token == "X":\n            out.append("end")\n            pending = False\n    return out\n',
        'one_arg': True,
    },
    {
        'name': 'window_sum',
        'contract': 'window_sum(values, width) sums the sums of all contiguous windows of length width; returns 0 if width <= 0 or width > len(values). values is a list of length 1..3 of ints in 0..2; width is int 1..4.',
        'domain_desc': 'values list length 1..3 of ints in {0,1,2}; width int 1..4',
        'domain': [(list(v), w) for v in ([(a,) for a in range(3)] + [(a, b) for a in range(3) for b in range(3)]
                                           + [(a, b, c) for a in range(3) for b in range(3) for c in range(3)])
                   for w in range(1, 5)],
        'source': 'def window_sum(values, width):\n    if width <= 0 or width > len(values):\n        return 0\n    total = 0\n    for i in range(len(values) - width + 1):\n        total += sum(values[i:i + width])\n    return total\n',
    },
    {
        'name': 'summarize_orders',
        'contract': 'summarize_orders(orders) returns (count_paid_positive, net_total): each ("paid", amount>0) increments count and adds amount; each "refund" subtracts amount; other orders ignored. orders is a list of length 0..2 of tuples from a fixed order set.',
        'domain_desc': 'list length 0..2 of order tuples from {("paid",5),("paid",0),("refund",3),("pending",2)}',
        'domain': [([],)] + [([o],) for o in (('paid', 5), ('paid', 0), ('refund', 3), ('pending', 2))]
                  + [([a, b],) for a in (('paid', 5), ('paid', 0), ('refund', 3), ('pending', 2))
                     for b in (('paid', 5), ('paid', 0), ('refund', 3), ('pending', 2))],
        'source': 'def summarize_orders(orders):\n    total = 0\n    count = 0\n    for status, amount in orders:\n        if status == "paid" and amount > 0:\n            total += amount\n            count += 1\n        elif status == "refund":\n            total -= amount\n    return (count, total)\n',
        'one_arg': True,
    },
    {
        'name': 'find_first_duplicate',
        'contract': 'find_first_duplicate(items) returns the index of the first item that has already appeared, or -1 if none; items is a list of length 0..4 of ints in 0..2.',
        'domain_desc': 'list of ints in {0,1,2}, length 0..4',
        'domain': [(list(v),) for n in range(0, 5) for v in itertools.product(range(3), repeat=n)],
        'source': 'def find_first_duplicate(items):\n    seen = set()\n    for idx, item in enumerate(items):\n        if item in seen:\n            return idx\n        seen.add(item)\n    return -1\n',
        'one_arg': True,
    },
    {
        'name': 'classify_score',
        'contract': 'classify_score(score, bonus): total = score + bonus; returns "A" if total >= 12, "B" if total >= 9, "C" if total >= 6, else "D". score is int 0..10; bonus is int 0..3.',
        'domain_desc': 'score int 0..10, bonus int 0..3',
        'domain': [(s, b) for s in range(0, 11) for b in range(0, 4)],
        'source': 'def classify_score(score, bonus):\n    total = score + bonus\n    if total >= 12:\n        return "A"\n    if total >= 9:\n        return "B"\n    if total >= 6:\n        return "C"\n    return "D"\n',
    },
    {
        'name': 'clean_names',
        'contract': 'clean_names(names) returns a new list of trimmed lowercased non-empty names with duplicates removed preserving first occurrence order; names is a list of length 0..2 over {"A","a"," b ",""}.',
        'domain_desc': 'list length 0..2 over {"A","a"," b ",""}',
        'domain': [([],)] + [(["A"],), (["a"],), ([" b "],), ([""],)]
                  + [([a, b],) for a in ("A", "a", " b ", "") for b in ("A", "a", " b ", "")],
        'source': 'def clean_names(names):\n    out = []\n    for name in names:\n        cleaned = name.strip().lower()\n        if cleaned and cleaned not in out:\n            out.append(cleaned)\n    return out\n',
        'one_arg': True,
    },
]

SEALED = ['pipeline_ok', 'route_path', 'merge_config', 'retry_action',
          'decode_frames', 'window_sum', 'summarize_orders', 'clean_names']
VALID = ['find_first_duplicate', 'classify_score']
TRAIN = ['apply_commands', 'score_candidate']


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', required=True)
    ap.add_argument('--seed', type=int, default=20270101)
    args = ap.parse_args()
    out = Path(args.out); out.mkdir(parents=True, exist_ok=True)
    rng = random.Random(args.seed)
    rows = []
    stats = []
    for spec in FUNCTIONS3:
        r, st = build_function(spec, rng)
        rows.extend(r); stats.append(st); print(st)
    splits = {'train': [r for r in rows if r['function'] in TRAIN],
              'valid': [r for r in rows if r['function'] in VALID],
              'sealed': [r for r in rows if r['function'] in SEALED]}
    assert set(TRAIN).isdisjoint(SEALED) and set(VALID).isdisjoint(SEALED) and set(TRAIN).isdisjoint(VALID)
    for name, rs in splits.items():
        (out / f'{name}.jsonl').write_text('\n'.join(json.dumps(r) for r in rs) + ('\n' if rs else ''))
    meta = {'name': 'PatchReview v3', 'seed': args.seed,
            'train_fns': TRAIN, 'valid_fns': VALID, 'sealed_fns': SEALED,
            'counts': {k: {'n': len(v), 'FAIL': sum(1 for r in v if r['expected'] == 'FAIL'),
                           'PASS': sum(1 for r in v if r['expected'] == 'PASS')} for k, v in splits.items()},
            'functions': stats}
    (out / 'split_meta.json').write_text(json.dumps(meta, indent=1) + '\n')
    print('splits', meta['counts'])
    print('wrote', len(rows), 'tasks')


if __name__ == '__main__':
    main()
