#!/usr/bin/env python3
"""Build fresh non-public synthetic code-execution task (SynExec): disjoint train/valid/sealed.

Each item: a small generated Python function f(x) composed from random operations,
one literal input x, and target = exact literal output computed by running our own
trusted generator in-process. Unique function source across splits; seed-frozen.
"""
import json
import random
from pathlib import Path

OUT = Path('/tmp/pi/ft-syn-exec-data')
OUT.mkdir(parents=True, exist_ok=True)

LIST_OPS = [
    "x = list(reversed(x))",
    "x = sorted(x)",
    "x = sorted(x, reverse=True)",
    "x = x + x[:2]",
    "x = [v + 1 for v in x]",
    "x = x[1:]",
    "x = [v for v in x if v % 2 == 0]",
    "x = x + [len(x)]",
    "x = [v * 2 if v % 2 else v for v in x]",
    "x = x[::2] + x[1::2]",
    "x = x[1:] + x[:1]",
    "x = [x[i] for i in range(len(x) - 1, -1, -1)]",
    "x = [v for i, v in enumerate(x) if i != 1]",
    "x = x + [sum(x)]",
]
STR_OPS = [
    "x = x[::-1]",
    "x = x.upper()",
    "x = x.replace('a', 'o')",
    "x = x[1:] + x[:1]",
    "x = ''.join(c for c in x if c != 'e')",
    "x = x * 2",
    "x = ' '.join(x.split()[::-1])",
    "x = x[::2] + x[1::2]",
    "x = x.replace(' ', '-')",
    "x = x.lower()",
    "x = x[1:]",
    "x = x + str(len(x))",
    "x = ''.join(sorted(x))",
    "x = x[:3] + x[-2:]",
]
INT_OPS = [
    "x = x * 3 + 1",
    "x = (x + 7) % 17",
    "x = x + 5",
    "x = x * 2 - 3",
    "x = abs(x - 9)",
    "x = x if x % 2 == 0 else x + 1",
    "x = x + len(str(abs(x)))",
    "x = (x * 2) % 13",
    "x = x - 3",
    "x = x * x % 23",
]
DICT_OPS = [
    "x = dict(sorted(x.items()))",
    "x = {k: v + 1 for k, v in x.items()}",
    "x = {v: k for k, v in x.items()}",
    "x = {k: v for k, v in x.items() if v % 2 == 0}",
    "x = dict(reversed(list(x.items())))",
    "x = {k: v * 2 for k, v in x.items()}",
]


def gen_input(rng, typ):
    if typ == 'list':
        n = rng.randint(3, 6)
        return [rng.randint(0, 9) for _ in range(n)]
    if typ == 'str':
        n = rng.randint(4, 8)
        return ''.join(rng.choice('abcdexo ') for _ in range(n))
    if typ == 'int':
        return rng.randint(0, 12)
    if typ == 'dict':
        keys = rng.sample('abcdef', rng.randint(3, 5))
        return {k: rng.randint(0, 8) for k in keys}
    raise ValueError(typ)


def gen_item(rng):
    typ = rng.choice(['list', 'str', 'int', 'dict'])
    ops = {'list': LIST_OPS, 'str': STR_OPS, 'int': INT_OPS, 'dict': DICT_OPS}[typ]
    # 2-3 operations; sealed uses same distribution across independent functions
    nops = rng.choice([2, 3])
    chosen = [rng.choice(ops) for _ in range(nops)]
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
    # deterministic literal representation (dict order preserved in py3.7+)
    expected = repr(out)
    if len(expected) > 140 or len(code) > 360:
        return None
    return {"code": code, "input": repr(x), "expected": expected, "type": typ}


def main():
    rng = random.Random(20261224)
    seen_codes = set()
    items = []
    while len(items) < 900:
        it = gen_item(rng)
        if not it:
            continue
        if it['code'] in seen_codes:
            continue
        seen_codes.add(it['code'])
        items.append(it)
    rng.shuffle(items)
    train, valid, sealed = items[:500], items[500:560], items[560:800]
    eval_sealed = items[560:800]

    def prompt(it):
        return ("Compute the exact output of this Python function on the given input. "
                "Reply with only the literal output, no explanation.\n\n"
                "```python\n" + it['code'].strip() + "\n```\n"
                f"assert f({it['input']}) == ?")

    def chat(it):
        return {"messages": [{"role": "user", "content": prompt(it)},
                             {"role": "assistant", "content": it['expected']}]}

    for name, rows in (('train', train), ('valid', valid)):
        with open(OUT / f'{name}.jsonl', 'w') as f:
            for it in rows:
                f.write(json.dumps(chat(it)) + "\n")
    eval_rows = []
    for i, it in enumerate(eval_sealed):
        eval_rows.append({"id": f"syn_{560+i}", "prompt": prompt(it),
                          "expected": it['expected'], "code": it['code'],
                          "input": it['input'], "type": it['type']})
    (OUT / 'eval.jsonl').write_text('\n'.join(json.dumps(r) for r in eval_rows) + '\n')
    with open(OUT / 'test.jsonl', 'w') as f:
        for it in eval_sealed[:10]:
            f.write(json.dumps(chat(it)) + "\n")
    (OUT / 'split_meta.json').write_text(json.dumps({
        'train': len(train), 'valid': len(valid), 'sealed': len(eval_sealed),
        'seed': 20261224, 'generator': 'SynExec random op-composition',
        'disjoint': 'unique function source across all splits'}, indent=1) + '\n')
    print('wrote SynExec', len(train), 'train', len(valid), 'valid', len(eval_sealed), 'sealed',
          'types', {t: sum(1 for r in eval_rows if r['type'] == t) for t in ('list', 'str', 'int', 'dict')})


if __name__ == '__main__':
    main()
