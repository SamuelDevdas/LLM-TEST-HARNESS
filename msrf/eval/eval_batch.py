#!/usr/bin/env python3
"""Batched eval runner using mlx_lm continuous batching (batch_generate).

Accelerates eval/calibration sweeps by generating B prompts per step instead of one
serial stream. Same output format as eval_robust.py, resumable by item id.

usage: eval_batch.py <tag> [adapter_path]
env: MSRF_EVAL_SET (default val-24.json), MSRF_MAX_TOKENS (3072), MSRF_BATCH (8),
     MSRF_LIMIT (0=all), MSRF_TMPL (prompt template path, default A_baseline.txt)
output: /tmp/pi/msrf-build/evalr-<tag>.json
time_s in rows is amortized per item (batch wall time / batch size); batch_seconds
is stored for transparency.
"""
import importlib.util, json, os, sys, time

os.environ.setdefault('HF_HOME', '/tmp/pi/hf-cache')
os.environ.setdefault('HF_HUB_CACHE', '/tmp/pi/hf-cache/hub')
REPO = '/Users/samue/Desktop/2-CODE-PROJECTS/Experiment-projects/Promptfoo-tests/LLM-TEST-HARNESS'
spec = importlib.util.spec_from_file_location('rewards', f'{REPO}/msrf/rl/rewards.py')
rw = importlib.util.module_from_spec(spec); spec.loader.exec_module(rw)
from mlx_lm import load
from mlx_lm.generate import batch_generate
from mlx_lm.sample_utils import make_sampler

MODEL = '/Users/samue/.omlx/models/unsloth/Qwen3.5-4B'
TAG = sys.argv[1] if len(sys.argv) > 1 else 'base'
ADAPTER = sys.argv[2] if len(sys.argv) > 2 else None
EVAL_SET = os.environ.get('MSRF_EVAL_SET', '/tmp/pi/msrf-build/val-24.json')
MAX_NEW = int(os.environ.get('MSRF_MAX_TOKENS', '3072'))
BATCH = int(os.environ.get('MSRF_BATCH', '8'))
LIMIT = int(os.environ.get('MSRF_LIMIT', '0'))
TMPL_PATH = os.environ.get('MSRF_TMPL', f'{REPO}/msrf/eval/prompts/A_baseline.txt')
OUT = f'/tmp/pi/msrf-build/evalr-{TAG}.json'

TMPL = open(TMPL_PATH).read()
items = json.load(open(EVAL_SET))
if LIMIT:
    items = items[:LIMIT]
done = {}
if os.path.exists(OUT):
    try:
        prev = json.load(open(OUT))
        if prev.get('eval_set') == EVAL_SET:
            done = {r['id']: r for r in prev.get('rows', [])}
        else:
            print(f'[{TAG}] eval_set changed -> discarding old rows', flush=True)
    except Exception:
        done = {}
todo = [it for it in items if it['id'] not in done]
print(f'[{TAG}] eval_set={EVAL_SET} tmpl={TMPL_PATH} n={len(items)} done={len(done)} todo={len(todo)} batch={BATCH}', flush=True)

if todo:
    SAMPLER = make_sampler(temp=0.0)
    model, tokenizer = load(MODEL, adapter_path=ADAPTER)
    print(f'[{TAG}] model loaded', flush=True)
    for start in range(0, len(todo), BATCH):
        chunk = todo[start:start + BATCH]
        prompts = []
        for it in chunk:
            content = TMPL.replace('{{query}}', it['query'])
            try:
                text = tokenizer.apply_chat_template(
                    [{'role': 'user', 'content': content}], tokenize=False,
                    add_generation_prompt=True, enable_thinking=False)
            except TypeError:
                text = tokenizer.apply_chat_template(
                    [{'role': 'user', 'content': content}], tokenize=False,
                    add_generation_prompt=True)
            prompts.append(tokenizer.encode(text))
        t1 = time.time()
        try:
            resp = batch_generate(model, tokenizer, prompts, max_tokens=MAX_NEW,
                                  sampler=SAMPLER, return_token_ids=True)
            texts = resp.texts
            token_ids = resp.token_ids
        except Exception as e:
            print('  batch error', [it['id'] for it in chunk], str(e)[:200], flush=True)
            texts = [''] * len(chunk)
            token_ids = [[] for _ in chunk]
        dt = time.time() - t1
        for i, it in enumerate(chunk):
            out = texts[i] or ''
            r = rw.is_correct(out, it['expected'], it['expected_type'], it['query'])
            row = {'id': it['id'], 'category': it.get('category'), 'query': it['query'],
                   'expected': it['expected'], 'expected_type': it['expected_type'],
                   'correct': bool(r['pass_']), 'extracted': r['extracted'], 'via': r['via'],
                   'time_s': round(dt / len(chunk), 2), 'batch_seconds': round(dt, 2),
                   'batch_size': len(chunk),
                   'out_tokens': len(token_ids[i]) if token_ids and i < len(token_ids) else 0,
                   'capped': bool(token_ids and i < len(token_ids) and len(token_ids[i]) >= MAX_NEW),
                   'out': out}
            done[it['id']] = row
            rows = list(done.values())
            acc = sum(x['correct'] for x in rows) / len(rows)
            json.dump({'tag': TAG, 'adapter': ADAPTER, 'eval_set': EVAL_SET,
                       'partial': len(rows) < len(items),
                       'summary': {'n': len(rows), 'accuracy': round(acc, 4)},
                       'rows': rows}, open(OUT, 'w'))
            print(f"  [{TAG}] {len(rows)}/{len(items)} {it['id']} {'PASS' if row['correct'] else 'FAIL'} "
                  f"{row['time_s']:.1f}s acc={acc:.3f}", flush=True)

rows = list(done.values())
acc = sum(x['correct'] for x in rows) / len(rows) if rows else 0
times = [x['time_s'] for x in rows]; toks = [x['out_tokens'] for x in rows]
summary = {'tag': TAG, 'adapter': ADAPTER, 'eval_set': EVAL_SET, 'n': len(rows),
           'partial': len(rows) < len(items), 'accuracy': round(acc, 4),
           'mean_time_s': round(sum(times) / len(times), 1) if times else None,
           'mean_out_tokens': round(sum(toks) / len(toks), 1) if toks else None}
json.dump({'tag': TAG, 'adapter': ADAPTER, 'eval_set': EVAL_SET, 'partial': summary['partial'],
           'summary': summary, 'rows': rows}, open(OUT, 'w'))
print('SUMMARY', json.dumps(summary), flush=True)
