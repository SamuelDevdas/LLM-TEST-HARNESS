#!/usr/bin/env python3
"""Aligned method-prompt screen: val-24, thinking OFF, temp 0, temperature-matched baseline.

usage: eval_method.py <tag> [max_new] [prompt_file]
Prompt defaults to REPO/msrf/prompts/msrf-v4.1.md (only variable vs baseline = the method text).
Writes /tmp/pi/msrf-build/evalr-<tag>.json incrementally (resumable by item id).
"""
import importlib.util, json, os, sys, time

os.environ.setdefault('HF_HOME', '/tmp/pi/hf-cache')
os.environ.setdefault('HF_HUB_CACHE', '/tmp/pi/hf-cache/hub')
REPO = '/Users/samue/Desktop/2-CODE-PROJECTS/Experiment-projects/Promptfoo-tests/LLM-TEST-HARNESS'
spec = importlib.util.spec_from_file_location('rewards', f'{REPO}/msrf/rl/rewards.py')
rw = importlib.util.module_from_spec(spec); spec.loader.exec_module(rw)
from mlx_lm import load, generate
from mlx_lm.sample_utils import make_sampler

TAG = sys.argv[1] if len(sys.argv) > 1 else 'v41off'
MAX_NEW = int(sys.argv[2]) if len(sys.argv) > 2 else int(os.environ.get('MSRF_MAX_TOKENS', '3072'))
MODEL = '/Users/samue/.omlx/models/unsloth/Qwen3.5-4B'
EVAL_SET = os.environ.get('MSRF_EVAL_SET', '/tmp/pi/msrf-build/val-24.json')
OUT = f'/tmp/pi/msrf-build/evalr-{TAG}.json'
items = json.load(open(EVAL_SET))
PROMPT_FILE = sys.argv[3] if len(sys.argv) > 3 else f'{REPO}/msrf/prompts/msrf-v4.1.md'
v41 = open(PROMPT_FILE).read()

done = {}
if os.path.exists(OUT):
    try:
        prev = json.load(open(OUT))
        if prev.get('eval_set') == EVAL_SET:
            done = {r['id']: r for r in prev.get('rows', [])}
    except Exception:
        done = {}
todo = [it for it in items if it['id'] not in done]
print(f'[{TAG}] n={len(items)} done={len(done)} todo={len(todo)} max_new={MAX_NEW}', flush=True)

SAMPLER = make_sampler(temp=0.0)
model, tokenizer = load(MODEL)
for it in todo:
    text = v41.replace('{{query}}', it['query'])
    msgs = [{'role': 'user', 'content': text}]
    try:
        prompt = tokenizer.apply_chat_template(msgs, tokenize=False, add_generation_prompt=True, enable_thinking=False)
    except TypeError:
        prompt = tokenizer.apply_chat_template(msgs, tokenize=False, add_generation_prompt=True)
    t1 = time.time()
    try:
        out = generate(model, tokenizer, prompt=prompt, max_tokens=MAX_NEW, sampler=SAMPLER)
    except Exception as e:
        print('gen err', it['id'], str(e)[:200], flush=True); out = ''
    dt = time.time() - t1
    r = rw.is_correct(out, it['expected'], it['expected_type'], it['query'])
    row = {'id': it['id'], 'category': it.get('category'), 'expected': it['expected'],
           'expected_type': it['expected_type'], 'correct': bool(r['pass_']), 'extracted': r['extracted'],
           'via': r['via'], 'time_s': round(dt, 2),
           'out_tokens': len(tokenizer.encode(out)) if out else 0, 'out': out}
    done[it['id']] = row
    rows = list(done.values()); acc = sum(x['correct'] for x in rows) / len(rows)
    json.dump({'tag': TAG, 'mode': 'V41', 'eval_set': EVAL_SET, 'partial': len(rows) < len(items),
               'summary': {'n': len(rows), 'accuracy': round(acc, 4),
                           'mean_out_tokens': round(sum(x['out_tokens'] for x in rows) / len(rows), 1),
                           'mean_time_s': round(sum(x['time_s'] for x in rows) / len(rows), 1)},
               'rows': rows}, open(OUT, 'w'))
    print(f'  [{TAG}] {len(rows)}/{len(items)} {it["id"]} {"PASS" if row["correct"] else "FAIL"} {dt:.1f}s acc={acc:.3f}', flush=True)
print('DONE', TAG, flush=True)
