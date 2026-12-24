"""Evaluate base or QLoRA-tuned Qwen3.5-4B on the held-out CRUXEval eval split."""
import argparse
import ast
import json
import os
from pathlib import Path
import re
import time

os.environ.setdefault('HF_HOME', '/tmp/pi/hf-cache')
from mlx_lm import load
from mlx_lm.generate import batch_generate
from mlx_lm.sample_utils import make_sampler


def normalize(text):
    s = text.strip()
    # strip empty/any think block content
    s = re.sub(r'<think>.*?</think>', '', s, flags=re.S).strip()
    s = re.sub(r'^```[a-zA-Z]*\s*|```$', '', s).strip()
    s = s.strip('`').strip()
    return s


def same(pred, expected):
    p = normalize(pred)
    e = expected.strip()
    if not p:
        return False
    try:
        return ast.literal_eval(p) == ast.literal_eval(e)
    except Exception:
        return re.sub(r'\s+', '', p) == re.sub(r'\s+', '', e)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='/tmp/pi/qwen35-4b')
    ap.add_argument('--adapter', default=None)
    ap.add_argument('--eval', default='/tmp/pi/ft-crux-data/eval.jsonl')
    ap.add_argument('--out', required=True)
    ap.add_argument('--batch-size', type=int, default=8)
    ap.add_argument('--max-tokens', type=int, default=48)
    args = ap.parse_args()
    rows = [json.loads(l) for l in Path(args.eval).read_text().splitlines() if l.strip()]
    model, tokenizer = load(args.model, adapter_path=args.adapter)
    print('[eval] loaded', args.adapter, flush=True)
    prompts = []
    for r in rows:
        text = tokenizer.apply_chat_template(
            [{"role": "user", "content": r['prompt']}],
            add_generation_prompt=True, tokenize=False, enable_thinking=False)
        prompts.append(tokenizer.encode(text))
    sampler = make_sampler(temp=0.0)
    t0 = time.time()
    responses = []
    for i in range(0, len(prompts), args.batch_size):
        chunk = prompts[i:i + args.batch_size]
        resp = batch_generate(model, tokenizer, chunk,
                              max_tokens=args.max_tokens, sampler=sampler,
                              return_token_ids=True)
        responses.extend(resp.texts)
    elapsed = time.time() - t0
    results = []
    exact = parsed = 0
    for r, text in zip(rows, responses):
        text = text or ''
        ok = same(text, r['expected'])
        exact += int(ok)
        parsed += int(bool(normalize(text)))
        results.append({'id': r['id'],
                        'expected': r['expected'], 'response': text,
                        'normalized': normalize(text), 'exact': ok})
    out = {'model': args.model, 'adapter': args.adapter, 'n': len(rows),
           'exact': exact, 'parsed': parsed, 'accuracy': exact / len(rows),
           'seconds': round(elapsed, 2), 's_per_item': round(elapsed / len(rows), 3),
           'batch_size': args.batch_size, 'max_tokens': args.max_tokens,
           'rows': results}
    Path(args.out).write_text(json.dumps(out, indent=1) + '\n')
    print({k: out[k] for k in ('n', 'exact', 'parsed', 'accuracy', 'seconds', 's_per_item')})
    print('wrote', args.out)


if __name__ == '__main__':
    main()
