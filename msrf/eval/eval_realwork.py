#!/usr/bin/env python3
"""Evaluate base or SFT adapter on the real-work tasks (rw_tasks.json), prompt = query as given.

usage: eval_realwork.py <tag> [adapter_path]
writes /tmp/pi/msrf-build/rw-resp-<tag>.json  ({id: output}) and /tmp/pi/msrf-build/rw-meta-<tag>.json
"""
import json, os, sys, time
os.environ.setdefault('HF_HOME', '/tmp/pi/hf-cache')
os.environ.setdefault('HF_HUB_CACHE', '/tmp/pi/hf-cache/hub')
from mlx_lm import load, generate
from mlx_lm.sample_utils import make_sampler

MODEL = '/Users/samue/.omlx/models/unsloth/Qwen3.5-4B'
TAG = sys.argv[1] if len(sys.argv) > 1 else 'base'
ADAPTER = None if TAG == 'base' else (sys.argv[2] if len(sys.argv) > 2 else None)
MAX_NEW = int(os.environ.get('MSRF_MAX_TOKENS', '3072'))
tasks = json.load(open('/tmp/pi/msrf-build/rw_tasks.json'))

SAMPLER = make_sampler(temp=0.0)
t0 = time.time()
model, tokenizer = load(MODEL, adapter_path=ADAPTER)
print(f'[{TAG}] loaded in {time.time()-t0:.1f}s adap={ADAPTER}', flush=True)

resp = {}; meta = {}
for i, t in enumerate(tasks):
    messages = [{'role': 'user', 'content': t['query']}]
    try:
        prompt = tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True, enable_thinking=False)
    except TypeError:
        prompt = tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
    t1 = time.time()
    try:
        out = generate(model, tokenizer, prompt=prompt, max_tokens=MAX_NEW, sampler=SAMPLER)
    except Exception as e:
        print('gen err', t['id'], str(e)[:200], flush=True); out = ''
    dt = time.time() - t1
    resp[t['id']] = out
    meta[t['id']] = {'time_s': round(dt, 2), 'out_tokens': len(tokenizer.encode(out)) if out else 0}
    print(f'  [{TAG}] {t["id"]} {dt:.1f}s', flush=True)

json.dump(resp, open(f'/tmp/pi/msrf-build/rw-resp-{TAG}.json', 'w'))
json.dump(meta, open(f'/tmp/pi/msrf-build/rw-meta-{TAG}.json', 'w'))
print('done', TAG, flush=True)
