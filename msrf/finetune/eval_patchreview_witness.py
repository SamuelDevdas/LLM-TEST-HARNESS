#!/usr/bin/env python3
"""Evaluate PatchReview with executable witness requirement.

Prompt: PASS if behavior identical; otherwise `FAIL <json-array-of-positional-args>`
where the witness is a valid-domain input on which original and patched outputs differ.
Score exact only when PASS task says PASS, or FAIL task gives valid witness whose
execution differs. Also reports verdict accuracy and witness-valid rate separately.

usage: python eval_patchreview_witness.py --eval sealed.jsonl --out out.json
"""
import argparse
import ast
import json
import os
import re
import sys
import time
from pathlib import Path

os.environ.setdefault('HF_HOME', '/tmp/pi/hf-cache')
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from build_patchreview_v3 import FUNCTIONS3
from mlx_lm import load
from mlx_lm.generate import batch_generate
from mlx_lm.sample_utils import make_sampler

SPECS = {s['name']: s for s in FUNCTIONS3}


def canon_out(fn, args, one_arg):
    try:
        r = fn(args[0]) if one_arg else fn(*args)
        return ('ok', repr(r))
    except Exception as e:
        return ('exc', type(e).__name__)


def make_prompt(row):
    spec = SPECS[row['function']]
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


def parse_response(text, spec):
    t = (text or '').strip()
    t = re.sub(r'^```[a-zA-Z]*\s*|```$', '', t).strip()
    first = t.splitlines()[0].strip() if t else ''
    if first.upper() == 'PASS' or re.match(r'^PASS\b', first, re.I):
        return 'PASS', None, first
    m = re.match(r'^FAIL\b\s*(.*)$', first, re.I | re.S)
    if m:
        rest = m.group(1).strip()
        if not rest and len(t.splitlines()) > 1:
            rest = t.splitlines()[1].strip()
        try:
            # accept JSON or Python literal list/tuple
            obj = json.loads(rest)
        except Exception:
            try:
                obj = ast.literal_eval(rest)
            except Exception:
                return 'FAIL', None, first
        if not isinstance(obj, (list, tuple)):
            return 'FAIL', None, first
        return 'FAIL', list(obj), first
    return 'INVALID', None, first


def evaluate_pred(row, pred, witness):
    spec = SPECS[row['function']]
    label = row['expected']
    verdict = pred
    witness_valid = False
    if label == 'PASS':
        return verdict == 'PASS', witness_valid
    # FAIL task
    if verdict != 'FAIL' or witness is None:
        return False, False
    domain = spec['domain']
    one_arg = spec.get('one_arg', False)
    # canonical membership: normalize JSON lists/dicts and Python tuples recursively
    def canon_val(x):
        if isinstance(x, dict):
            return ('dict', tuple(sorted((canon_val(k), canon_val(v)) for k, v in x.items())))
        if isinstance(x, (list, tuple)):
            return ('seq', tuple(canon_val(v) for v in x))
        if isinstance(x, bool):
            return ('bool', x)
        if isinstance(x, (int, float, str)) or x is None:
            return ('val', type(x).__name__, x)
        return ('repr', repr(x))

    def canon_args(a):
        try:
            return canon_val(tuple(a))
        except Exception:
            return None
    members = {canon_args(d) for d in domain}
    if canon_args(witness) not in members:
        return False, False
    ns1, ns2 = {}, {}
    try:
        exec(row['original'], ns1); exec(row['patched'], ns2)
    except Exception:
        return False, False
    w = witness
    # rebuild exact domain tuple object for execution (lists/dicts needed)
    args_match = None
    for d in domain:
        if canon_args(d) == canon_args(w):
            args_match = d
            break
    if args_match is None:
        return False, False
    a = args_match
    out1 = canon_out(ns1[row['function']], a, one_arg)
    out2 = canon_out(ns2[row['function']], a, one_arg)
    witness_valid = (out1 != out2)
    return witness_valid, witness_valid


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--eval', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--model', default='/tmp/pi/qwen35-4b')
    ap.add_argument('--adapter', default=None)
    ap.add_argument('--batch-size', type=int, default=8)
    ap.add_argument('--max-tokens', type=int, default=40)
    ap.add_argument('--prompt-prefix', default='', help='optional shared review-checklist prefix')
    ap.add_argument('--write-prompts', default=None)
    args = ap.parse_args()
    rows = [json.loads(l) for l in Path(args.eval).read_text().splitlines() if l.strip()]
    prompts_text = [(args.prompt_prefix + make_prompt(r)) if args.prompt_prefix else make_prompt(r) for r in rows]
    if args.write_prompts:
        out_rows = []
        for r, p in zip(rows, prompts_text):
            rr = dict(r); rr['prompt'] = p; out_rows.append(rr)
        Path(args.write_prompts).write_text('\n'.join(json.dumps(r) for r in out_rows) + '\n')
    model, tokenizer = load(args.model, adapter_path=args.adapter)
    print('[eval] loaded', args.adapter, flush=True)
    prompts = []
    for text in prompts_text:
        t = tokenizer.apply_chat_template([{"role": "user", "content": text}],
                                         add_generation_prompt=True, tokenize=False,
                                         enable_thinking=False)
        prompts.append(tokenizer.encode(t))
    sampler = make_sampler(temp=0.0)
    t0 = time.time()
    responses = []
    for i in range(0, len(prompts), args.batch_size):
        chunk = prompts[i:i + args.batch_size]
        resp = batch_generate(model, tokenizer, chunk, max_tokens=args.max_tokens,
                              sampler=sampler, return_token_ids=True)
        responses.extend(resp.texts)
    elapsed = time.time() - t0
    results = []
    exact = verdict_correct = witness_valid_count = fail_total = 0
    graded_sum = 0.0
    for r, text in zip(rows, responses):
        spec = SPECS[r['function']]
        pred, witness, first = parse_response(text, spec)
        ok, wvalid = evaluate_pred(r, pred, witness)
        verdict_ok = (pred == r['expected'])
        exact += int(ok); verdict_correct += int(verdict_ok)
        if r['expected'] == 'FAIL':
            fail_total += 1; witness_valid_count += int(wvalid)
            grade = 0.5 * int(verdict_ok) + 0.5 * int(wvalid)
        else:
            grade = 1.0 if verdict_ok else 0.0
        graded_sum += grade
        results.append({'id': r['id'], 'function': r['function'], 'expected': r['expected'],
                        'response': text, 'verdict_pred': pred,
                        'witness_parsed': witness, 'verdict_correct': verdict_ok,
                        'witness_valid': wvalid, 'exact': ok, 'graded': grade})
    n = len(rows)
    out = {'model': args.model, 'adapter': args.adapter, 'n': n, 'exact': exact,
           'accuracy': exact / n, 'verdict_correct': verdict_correct,
           'verdict_accuracy': verdict_correct / n,
           'graded_score': graded_sum / n,
           'graded_rule': 'PASS task: 1 if PASS verdict else 0; FAIL task: 0.5 correct FAIL verdict + 0.5 valid executable witness',
           'fail_total': fail_total, 'witness_valid_count': witness_valid_count,
           'witness_valid_rate_of_fail': witness_valid_count / fail_total if fail_total else None,
           'seconds': round(elapsed, 2), 's_per_item': round(elapsed / n, 3),
           'batch_size': args.batch_size, 'max_tokens': args.max_tokens,
           'rows': results}
    Path(args.out).write_text(json.dumps(out, indent=1) + '\n')
    print({k: out[k] for k in ('n', 'exact', 'accuracy', 'verdict_accuracy', 'graded_score',
                               'witness_valid_count', 'fail_total', 'witness_valid_rate_of_fail',
                               'seconds')})
    print('wrote', args.out)


if __name__ == '__main__':
    main()
