#!/usr/bin/env python3
"""Gate 9 — evaluate base or SFT adapter on the sealed eval v2 (48 items), condition A (query only).

usage: eval_adapter.py <tag> [adapter_path]
Runs via the process tool (Metal GPU). Writes /tmp/pi/msrf-build/eval-<tag>.json
"""
import importlib.util, json, os, sys, time

os.environ.setdefault('HF_HOME', '/tmp/pi/hf-cache')
os.environ.setdefault('HF_HUB_CACHE', '/tmp/pi/hf-cache/hub')

REPO = '/Users/samue/Desktop/2-CODE-PROJECTS/Experiment-projects/Promptfoo-tests/LLM-TEST-HARNESS'
spec = importlib.util.spec_from_file_location('rewards', f'{REPO}/msrf/rl/rewards.py')
rw = importlib.util.module_from_spec(spec); spec.loader.exec_module(rw)

from mlx_lm import load, generate
from mlx_lm.sample_utils import make_sampler

MODEL = '/Users/samue/.omlx/models/unsloth/Qwen3.5-4B'
TAG = sys.argv[1] if len(sys.argv) > 1 else 'base'
ADAPTER = None if TAG == 'base' else (sys.argv[2] if len(sys.argv) > 2 else None)
MAX_NEW = int(os.environ.get('MSRF_MAX_TOKENS', '3072'))
items = json.load(open('/tmp/pi/msrf-build/eval_dataset.json'))
tmpl = open(f'{REPO}/msrf/eval/prompts/A_baseline.txt').read()

SAMPLER = make_sampler(temp=0.0)
t0 = time.time()
model, tokenizer = load(MODEL, adapter_path=ADAPTER)
print(f'[{TAG}] loaded in {time.time()-t0:.1f}s adapter={ADAPTER}', flush=True)

rows = []
for i, it in enumerate(items):
    prompt_text = tmpl.replace('{{query}}', it['query'])
    messages = [{'role': 'user', 'content': prompt_text}]
    try:
        prompt = tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True, enable_thinking=False)
    except TypeError:
        prompt = tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
    t1 = time.time()
    try:
        out = generate(model, tokenizer, prompt=prompt, max_tokens=MAX_NEW, sampler=SAMPLER)
    except Exception as e:
        print('gen err', it['id'], str(e)[:200], flush=True)
        out = ''
    dt = time.time() - t1
    r = rw.is_correct(out, it['expected'], it['expected_type'], it['query'])
    rows.append({'id': it['id'], 'category': it['category'], 'expected': it['expected'],
                 'expected_type': it['expected_type'], 'correct': bool(r['pass_']),
                 'extracted': r['extracted'], 'via': r['via'], 'time_s': round(dt, 2),
                 'out_tokens': len(tokenizer.encode(out)) if out else 0,
                 'out': out})
    if (i + 1) % 8 == 0:
        acc = sum(x['correct'] for x in rows) / len(rows)
        print(f'  [{TAG}] {i+1}/{len(items)} acc={acc:.3f} last={dt:.1f}s', flush=True)

acc = sum(x['correct'] for x in rows) / len(rows)
times = [x['time_s'] for x in rows]
toks = [x['out_tokens'] for x in rows]
summary = {'tag': TAG, 'adapter': ADAPTER, 'n': len(rows), 'accuracy': round(acc, 4),
           'mean_time_s': round(sum(times)/len(times), 1), 'median_time_s': sorted(times)[len(times)//2],
           'mean_out_tokens': round(sum(toks)/len(toks), 1)}
json.dump({'summary': summary, 'rows': rows}, open(f'/tmp/pi/msrf-build/eval-{TAG}.json', 'w'))
print('SUMMARY', json.dumps(summary), flush=True)
