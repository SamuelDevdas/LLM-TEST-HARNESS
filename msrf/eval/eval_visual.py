#!/usr/bin/env python3
"""Render-response eval for the visual tasks (V1, V2) — base or SFT adapter.

usage: eval_visual.py <tag> [adapter_path]
writes /tmp/pi/msrf-build/vis-resp-<tag>.json ({id: output})
"""
import json, os, sys, time
os.environ.setdefault('HF_HOME', '/tmp/pi/hf-cache')
os.environ.setdefault('HF_HUB_CACHE', '/tmp/pi/hf-cache/hub')
from mlx_lm import load, generate
from mlx_lm.sample_utils import make_sampler

MODEL = '/Users/samue/.omlx/models/unsloth/Qwen3.5-4B'
TAG = sys.argv[1] if len(sys.argv) > 1 else 'base'
ADAPTER = None if TAG == 'base' else (sys.argv[2] if len(sys.argv) > 2 else None)
tasks = json.load(open('/tmp/pi/msrf-build/visual_tasks.json'))

SAMPLER = make_sampler(temp=0.0)
t0 = time.time()
model, tokenizer = load(MODEL, adapter_path=ADAPTER)
print(f'[{TAG}] loaded in {time.time()-t0:.1f}s', flush=True)
resp = {}
for t in tasks:
    try:
        prompt = tokenizer.apply_chat_template([{'role': 'user', 'content': t['query']}],
                                               tokenize=False, add_generation_prompt=True, enable_thinking=False)
    except TypeError:
        prompt = tokenizer.apply_chat_template([{'role': 'user', 'content': t['query']}],
                                               tokenize=False, add_generation_prompt=True)
    t1 = time.time()
    try:
        out = generate(model, tokenizer, prompt=prompt, max_tokens=int(os.environ.get('MSRF_MAX_TOKENS','3072')), sampler=SAMPLER)
    except Exception as e:
        print('gen err', t['id'], str(e)[:200], flush=True); out = ''
    resp[t['id']] = out
    print(f'  [{TAG}] {t["id"]} {time.time()-t1:.1f}s len={len(out)}', flush=True)
json.dump(resp, open(f'/tmp/pi/msrf-build/vis-resp-{TAG}.json', 'w'))
print('saved', f'/tmp/pi/msrf-build/vis-resp-{TAG}.json')
