#!/usr/bin/env python3
"""SynExec v2: easier calibrated random code-execution task (1-2 parameterized ops).

usage:
  python build_synexec_v2.py --seed 20261225 --calib --out /tmp/pi/syn2-calib
  python build_synexec_v2.py --seed 20261226 --out /tmp/pi/ft-syn2-data
"""
import argparse
import json
import random
from pathlib import Path


def rand_op(rng, typ):
    if typ == 'list':
        t = rng.randrange(8)
        if t == 0: return "x = list(reversed(x))"
        if t == 1: return "x = sorted(x)"
        if t == 2: return f"x = [v + {rng.randint(1, 4)} for v in x]"
        if t == 3: return f"x = [v * {rng.randint(2, 3)} for v in x]"
        if t == 4: return "x = x[1:]"
        if t == 5: return "x = [v for v in x if v % 2 == 0]"
        if t == 6: return f"x = x[:{rng.randint(2, 4)}]"
        return "x = x[1:] + x[:1]"
    if typ == 'str':
        t = rng.randrange(8)
        if t == 0: return "x = x[::-1]"
        if t == 1: return "x = x.upper()"
        if t == 2:
            a, b = rng.sample('abcdeo', 2)
            return f"x = x.replace('{a}', '{b}')"
        if t == 3: return "x = x[1:] + x[:1]"
        if t == 4: return f"x = x * {rng.randint(1, 2)}"
        if t == 5: return "x = x.lower()"
        if t == 6: return "x = ''.join(sorted(x))"
        return "x = x.strip()"
    if typ == 'int':
        t = rng.randrange(7)
        k = rng.randint(1, 5)
        if t == 0: return f"x = x * 2 + {k}"
        if t == 1: return f"x = x + {k}"
        if t == 2: return f"x = x * {k}"
        if t == 3: return f"x = abs(x - {rng.randint(2, 9)})"
        if t == 4: return "x = x if x % 2 == 0 else x + 1"
        if t == 5: return f"x = (x + {k}) % {rng.randint(7, 17)}"
        return "x = x * x % 23"
    if typ == 'dict':
        t = rng.randrange(6)
        k = rng.randint(1, 4)
        if t == 0: return "x = dict(sorted(x.items()))"
        if t == 1: return f"x = {{k2: v + {k} for k2, v in x.items()}}"
        if t == 2: return "x = {v: k for k, v in x.items()}"
        if t == 3: return "x = {k2: v for k2, v in x.items() if v % 2 == 0}"
        if t == 4: return "x = dict(reversed(list(x.items())))"
        return f"x = {{k2: v * {rng.randint(2, 3)} for k2, v in x.items()}}"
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


def gen_unique(rng, n, max_ops=2):
    seen = set()
    items = []
    tries = 0
    while len(items) < n:
        tries += 1
        if tries > 200000:
            raise SystemExit(f'could only generate {len(items)} unique items')
        it = gen_item(rng, max_ops)
        if not it or it['code'] in seen:
            continue
        seen.add(it['code'])
        items.append(it)
    return items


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
    ap.add_argument('--calib', action='store_true')
    ap.add_argument('--max-ops', type=int, default=2, choices=[1, 2])
    args = ap.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    rng = random.Random(args.seed)
    if args.calib:
        items = gen_unique(rng, 240, args.max_ops)
        rows = [{"id": f"cal_{i}", "prompt": prompt(it), "expected": it['expected'],
                 "code": it['code'], "input": it['input'], "type": it['type']}
                for i, it in enumerate(items)]
        (out / 'eval.jsonl').write_text('\n'.join(json.dumps(r) for r in rows) + '\n')
        print('wrote calib', len(rows), {t: sum(1 for r in rows if r['type'] == t) for t in ('list', 'str', 'int', 'dict')})
        return
    items = gen_unique(rng, 800, args.max_ops)
    train, valid, sealed = items[:500], items[500:560], items[560:800]
    for name, rows in (('train', train), ('valid', valid)):
        with open(out / f'{name}.jsonl', 'w') as f:
            for it in rows:
                f.write(json.dumps(chat(it)) + "\n")
    with open(out / 'test.jsonl', 'w') as f:
        for it in sealed[:10]:
            f.write(json.dumps(chat(it)) + "\n")
    eval_rows = [{"id": f"syn2_{560+i}", "prompt": prompt(it), "expected": it['expected'],
                  "code": it['code'], "input": it['input'], "type": it['type']}
                 for i, it in enumerate(sealed)]
    (out / 'eval.jsonl').write_text('\n'.join(json.dumps(r) for r in eval_rows) + '\n')
    (out / 'split_meta.json').write_text(json.dumps({
        'seed': args.seed, 'train': len(train), 'valid': len(valid), 'sealed': len(eval_rows),
        'generator': 'SynExec v2 1-2 parameterized ops', 'disjoint': 'unique function source'}, indent=1) + '\n')
    print('wrote SynExec v2', len(train), len(valid), len(eval_rows))


if __name__ == '__main__':
    main()
