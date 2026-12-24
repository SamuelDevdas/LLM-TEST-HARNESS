#!/usr/bin/env python3
"""Build function-disjoint SFT train/valid data for PatchReview witness tasks.

Train functions come from prior v2/v3 train/valid sets; sealed v4 functions are excluded.
Targets: 'PASS' or 'FAIL <json args>' using verified witness from builder.
"""
import argparse
import ast
import json
import random
from pathlib import Path

from build_patchreview import FUNCTIONS, mutated_children, safe_transforms, domain_eval
from build_patchreview_v3 import FUNCTIONS3, SEALED as V3_SEALED

V2_TRAIN = ['sum_even', 'retry_delay', 'ledger_total', 'page_offset', 'next_index',
            'safe_floor_div', 'clamp_score', 'count_true', 'valid_username']
V2_VALID = ['clamp_rate', 'chunk_count', 'dedupe_keep_order', 'format_bytes', 'rotate_left']
V3_TRAIN = ['apply_commands', 'score_candidate']
V3_VALID = ['find_first_duplicate', 'classify_score']


def make_prompt(row, spec):
    tree = ast.parse(row['original']).body[0]
    params = [a.arg for a in tree.args.args]
    if len(params) == 1:
        fmt_example = 'FAIL [[1, 2]]' if spec.get('one_arg') else 'FAIL [3]'
        shape = f'one positional argument {params[0]}; wrap its value in a one-element JSON list (a list argument is nested: FAIL [[...]])'
    else:
        fmt_example = 'FAIL [' + ', '.join(['3', '"timeout"', '1'][:len(params)]) + ']'
        shape = f"{len(params)} positional arguments " + ', '.join(params) + '; provide exactly one JSON value per argument in order'
    return (
        'Review this proposed patch to a small Python function.\n'
        f"Contract: {spec['contract']}\n"
        f"Valid inputs: {spec['domain_desc']}\n"
        'If the patched function is identical to the original on EVERY valid input, reply exactly PASS.\n'
        'Otherwise reply exactly: FAIL <json-list-of-positional-arguments>\n'
        f'Format: {shape}. Example: {fmt_example}.\n'
        'The witness must be a valid input from the stated domain where the patched result differs '
        'from the original (an exception counts as different).\n\n'
        f"Original:\n```python\n{row['original'].strip()}\n```\n\n"
        f"Patched:\n```python\n{row['patched'].strip()}\n```\n"
    )


def make_rows(spec, rng, max_pass=60):
    fn_name = spec['name']; one_arg = spec.get('one_arg', False)
    orig_tree = ast.parse(spec['source']).body[0]
    orig_src = ast.unparse(orig_tree) + '\n'
    base_out = domain_eval(orig_src, fn_name, spec['domain'], one_arg)
    trees = list(mutated_children(orig_tree)) + list(safe_transforms(orig_tree))
    rng.shuffle(trees)
    second = []
    for t in trees[:60]:
        try:
            secs = list(mutated_children(t))
        except Exception:
            continue
        rng.shuffle(secs); second.extend(secs[:3])
    trees.extend(second)
    candidates = []; seen = {orig_src}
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
        witness = None
        if label == 'FAIL':
            for args, b, m in zip(spec['domain'], base_out, out):
                if b != m:
                    witness = args[0] if one_arg else list(args)
                    break
        if label == 'PASS' and "'reviewed'" in code:
            continue
        candidates.append({'code': code, 'label': label, 'witness': witness})
    fails = [c for c in candidates if c['label'] == 'FAIL']
    passes = [c for c in candidates if c['label'] == 'PASS']
    rng.shuffle(fails); rng.shuffle(passes)
    n_pass = min(len(passes), max_pass)
    n_fail = min(len(fails), max_pass, max(5, n_pass))
    chosen = fails[:n_fail] + passes[:n_pass]
    rng.shuffle(chosen)
    rows = []
    for i, c in enumerate(chosen):
        row = {'function': fn_name, 'expected': c['label'], 'original': orig_src,
               'patched': c['code']}
        prompt = make_prompt(row, spec)
        if c['label'] == 'PASS':
            target = 'PASS'
        else:
            args = [c['witness']] if one_arg else c['witness']
            target = 'FAIL ' + json.dumps(args)
        rows.append({'id': f'sft_{fn_name}_{i:03d}', 'function': fn_name,
                     'expected': c['label'], 'prompt': prompt, 'target': target,
                     'original': orig_src, 'patched': c['code']})
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', required=True)
    ap.add_argument('--seed', type=int, default=20270103)
    args = ap.parse_args()
    out = Path(args.out); out.mkdir(parents=True, exist_ok=True)
    rng = random.Random(args.seed)
    byname = {s['name']: s for s in FUNCTIONS + FUNCTIONS3}
    assert set(V3_SEALED).isdisjoint(V2_TRAIN + V2_VALID + V3_TRAIN + V3_VALID)
    train_rows = []; valid_rows = []
    stats = []
    for fn in V2_TRAIN + V3_TRAIN:
        rows = make_rows(byname[fn], rng)
        train_rows.extend(rows); stats.append((fn, 'train', len(rows), sum(1 for r in rows if r['expected'] == 'FAIL')))
    for fn in V2_VALID + V3_VALID:
        rows = make_rows(byname[fn], rng)
        valid_rows.extend(rows); stats.append((fn, 'valid', len(rows), sum(1 for r in rows if r['expected'] == 'FAIL')))
    for name, rows in (('train', train_rows), ('valid', valid_rows)):
        path = out / f'{name}.jsonl'
        with open(path, 'w') as f:
            for r in rows:
                chat = {'messages': [{'role': 'user', 'content': r['prompt']},
                                     {'role': 'assistant', 'content': r['target']}]}
                f.write(json.dumps(chat) + '\n')
    # mlx_lm requires a test file; use valid as test symlink-copy
    (out / 'test.jsonl').write_text((out / 'valid.jsonl').read_text())
    (out / 'split_meta.json').write_text(json.dumps({
        'seed': args.seed, 'train_fns': V2_TRAIN + V3_TRAIN, 'valid_fns': V2_VALID + V3_VALID,
        'sealed_excluded_fns': V3_SEALED, 'stats': stats}, indent=1) + '\n')
    print('train', len(train_rows), 'FAIL', sum(1 for r in train_rows if r['expected'] == 'FAIL'))
    print('valid', len(valid_rows), 'FAIL', sum(1 for r in valid_rows if r['expected'] == 'FAIL'))


if __name__ == '__main__':
    main()
