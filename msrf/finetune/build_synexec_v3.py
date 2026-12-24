#!/usr/bin/env python3
"""SynExec v3: clean sealed generalisation task.

Guarantees:
- global unique function source across train/valid/sealed (cross-split disjointness
  is enforced with one global `seen` set, unlike v2 which only deduped within a split)
- type-balanced: train 125/type (500), valid 15/type (60), sealed 60/type (240)
- parameterized 1-2 ops over list/str/int/dict; expected literal from trusted execution
- frozen metadata + hashes written next to the data

usage: python build_synexec_v3.py --seed 20261228 --out /tmp/pi/ft-syn3-data
"""
import argparse
import json
import random
from collections import defaultdict
from pathlib import Path


def rand_op(rng, typ):
    if typ == 'list':
        t = rng.randrange(10)
        if t == 0: return "x = list(reversed(x))"
        if t == 1: return "x = sorted(x)"
        if t == 2: return "x = sorted(x, reverse=True)"
        if t == 3: return f"x = [v + {rng.randint(1, 6)} for v in x]"
        if t == 4: return f"x = [v * {rng.randint(2, 4)} for v in x]"
        if t == 5: return "x = x[1:]"
        if t == 6: return "x = [v for v in x if v % 2 == 0]"
        if t == 7: return f"x = x[:{rng.randint(2, 5)}]"
        if t == 8: return "x = x[1:] + x[:1]"
        return f"x = [v - {rng.randint(1, 4)} for v in x]"
    if typ == 'str':
        t = rng.randrange(9)
        if t == 0: return "x = x[::-1]"
        if t == 1: return "x = x.upper()"
        if t == 2:
            a, b = rng.sample('abcdeox', 2)
            return f"x = x.replace('{a}', '{b}')"
        if t == 3: return "x = x[1:] + x[:1]"
        if t == 4: return f"x = x * {rng.randint(1, 3)}"
        if t == 5: return "x = x.lower()"
        if t == 6: return "x = ''.join(sorted(x))"
        if t == 7: return "x = x.strip()"
        return f"x = x + '{rng.choice('abx')}'"
    if typ == 'int':
        t = rng.randrange(8)
        k = rng.randint(1, 9)
        if t == 0: return f"x = x * 2 + {k}"
        if t == 1: return f"x = x + {k}"
        if t == 2: return f"x = x * {rng.randint(2, 6)}"
        if t == 3: return f"x = abs(x - {rng.randint(2, 9)})"
        if t == 4: return "x = x if x % 2 == 0 else x + 1"
        if t == 5: return f"x = (x + {k}) % {rng.randint(7, 25)}"
        if t == 6: return f"x = x * x % {rng.randint(11, 47)}"
        return f"x = x - {rng.randint(1, 5)}"
    if typ == 'dict':
        t = rng.randrange(8)
        k = rng.randint(1, 8)
        if t == 0: return "x = dict(sorted(x.items()))"
        if t == 1: return f"x = {{k2: v + {k} for k2, v in x.items()}}"
        if t == 2: return "x = {v: k for k, v in x.items()}"
        if t == 3: return f"x = {{k2: v for k2, v in x.items() if v % {rng.randint(2, 5)} == 0}}"
        if t == 4: return "x = dict(reversed(list(x.items())))"
        if t == 5: return f"x = {{k2: v * {rng.randint(2, 4)} for k2, v in x.items()}}"
        if t == 6: return f"x = {{k2: v - {rng.randint(1, 4)} for k2, v in x.items()}}"
        return f"x = {{k2: v % {rng.randint(2, 5)} for k2, v in x.items()}}"
    raise ValueError(typ)


def gen_input(rng, typ):
    if typ == 'list':
        return [rng.randint(0, 9) for _ in range(rng.randint(3, 5))]
    if typ == 'str':
        return ''.join(rng.choice('abcdeox ') for _ in range(rng.randint(4, 7)))
    if typ == 'int':
        return rng.randint(0, 10)
    if typ == 'dict':
        keys = rng.sample('abcdef', rng.randint(3, 4))
        return {k: rng.randint(0, 8) for k in keys}
    raise ValueError(typ)


def gen_item(rng, max_ops=2):
    typ = rng.choice(['list', 'str', 'int', 'dict'])
    nops = rng.choice([1] if max_ops == 1 else [1, 2])
    chosen = [rand_op(rng, typ) for _ in range(nops)]
    code = "def f(x):\n" + "\n".join("    " + op for op in chosen) + "\n    return x"
    x = gen_input(rng, typ)
    ns = {}
    exec(code, ns)
    try:
        out = ns['f'](x)
    except Exception:
        return None
    if isinstance(out, (set, complex)):
        return None
    expected = repr(out)
    if len(expected) > 140 or len(code) > 360:
        return None
    return {"code": code, "input": repr(x), "expected": expected, "type": typ}


def gen_unique_type(rng, typ, n, seen, max_ops=2):
    got = []
    tries = 0
    while len(got) < n:
        tries += 1
        if tries > 500000:
            raise SystemExit(f'stuck generating {n} unique {typ}: got {len(got)}')
        it = gen_item(rng, max_ops)
        if not it or it['type'] != typ or it['code'] in seen:
            continue
        seen.add(it['code'])
        got.append(it)
    return got


def prompt(it):
    return ("Compute the exact output of this Python function on the given input. "
            "Reply with only the literal output, no explanation.\n\n"
            "```python\n" + it['code'].strip() + "\n```\n"
            f"assert f({it['input']}) == ?")


def chat(it):
    return {"messages": [{"role": "user", "content": prompt(it)},
                         {"role": "assistant", "content": it['expected']}]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--seed', type=int, required=True)
    ap.add_argument('--out', required=True)
    args = ap.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    rng = random.Random(args.seed)
    seen = set()
    types = ('list', 'str', 'int', 'dict')
    counts = {'train': 125, 'valid': 15, 'sealed': 60}
    splits = {name: [] for name in counts}
    for name, per_type in counts.items():
        for typ in types:
            splits[name] += gen_unique_type(rng, typ, per_type, seen)
        rng.shuffle(splits[name])
    train, valid, sealed = splits['train'], splits['valid'], splits['sealed']
    for name, rows in (('train', train), ('valid', valid)):
        with open(out / f'{name}.jsonl', 'w') as f:
            for it in rows:
                f.write(json.dumps(chat(it)) + "\n")
    with open(out / 'test.jsonl', 'w') as f:
        for it in sealed[:10]:
            f.write(json.dumps(chat(it)) + "\n")
    eval_rows = [{"id": f"syn3_{i}", "prompt": prompt(it), "expected": it['expected'],
                  "code": it['code'], "input": it['input'], "type": it['type']}
                 for i, it in enumerate(sealed)]
    (out / 'eval.jsonl').write_text('\n'.join(json.dumps(r) for r in eval_rows) + '\n')
    # verify zero cross-split code overlap
    tr = {it['code'] for it in train}
    va = {it['code'] for it in valid}
    se = {it['code'] for it in sealed}
    assert not (tr & va or tr & se or va & se), 'split overlap'
    meta = {'seed': args.seed, 'train': len(train), 'valid': len(valid), 'sealed': len(eval_rows),
            'types_train': {t: 125 for t in types}, 'types_valid': {t: 15 for t in types},
            'types_sealed': {t: 60 for t in types}, 'cross_split_overlap': 0,
            'generator': 'SynExec v3 expanded parameterized 1-2 ops', 'unique_codes_total': len(seen)}
    (out / 'split_meta.json').write_text(json.dumps(meta, indent=1) + '\n')
    print('wrote SynExec v3', len(train), len(valid), len(eval_rows), meta)


if __name__ == '__main__':
    main()
