#!/usr/bin/env python3
"""Robust eval runner (bulletproof): resumable, per-item checkpoint, per-item logging.

usage: eval_robust.py <tag> [adapter_path]
env:   MSRF_EVAL_SET (default /tmp/pi/msrf-build/val-24.json)
       MSRF_MAX_TOKENS (default 3072), MSRF_LIMIT (default all)
output: /tmp/pi/msrf-build/evalr-<tag>.json  ({summary, rows}) — written after every item
"""
import importlib.util, json, os, sys, time
from pathlib import Path

os.environ.setdefault('HF_HOME', '/tmp/pi/hf-cache')
os.environ.setdefault('HF_HUB_CACHE', '/tmp/pi/hf-cache/hub')
REPO = '/Users/samue/Desktop/2-CODE-PROJECTS/Experiment-projects/Promptfoo-tests/LLM-TEST-HARNESS'
sys.path.insert(0, REPO)
from msrf.eval.provenance import build_manifest, is_reserved_holdout
spec = importlib.util.spec_from_file_location('rewards', f'{REPO}/msrf/rl/rewards.py')
rw = importlib.util.module_from_spec(spec); spec.loader.exec_module(rw)
from mlx_lm import load, generate
from mlx_lm.sample_utils import make_sampler

MODEL = '/Users/samue/.omlx/models/unsloth/Qwen3.5-4B'
TAG = sys.argv[1] if len(sys.argv) > 1 else 'base'
ADAPTER = None if TAG == 'base' else (sys.argv[2] if len(sys.argv) > 2 else None)
EVAL_SET = os.environ.get('MSRF_EVAL_SET', '/tmp/pi/msrf-build/val-24.json')
_EVAL_CFG = json.load(open(f'{REPO}/msrf/eval/eval_config.json'))
MAX_NEW = int(os.environ.get('MSRF_MAX_TOKENS', _EVAL_CFG.get('screen_max_tokens', _EVAL_CFG['max_tokens'])))
LIMIT = int(os.environ.get('MSRF_LIMIT', '0'))
OUT = f'/tmp/pi/msrf-build/evalr-{TAG}.json'

TMPL_PATH = os.environ.get('MSRF_TMPL', f'{REPO}/msrf/eval/prompts/A_baseline.txt')
PROMPT_ROLE = os.environ.get('MSRF_PROMPT_ROLE', 'user')
if PROMPT_ROLE not in ('user', 'system'):
    raise SystemExit('MSRF_PROMPT_ROLE must be user or system')
TMPL = open(TMPL_PATH).read()
if is_reserved_holdout(EVAL_SET):
    print(f'[{TAG}] RESERVED HOLDOUT: confirmation only, never calibration/training', flush=True)
items = json.load(open(EVAL_SET))
TOKENIZER_CONFIG = Path(MODEL) / 'tokenizer_config.json'
manifest = build_manifest(
    model_id=MODEL, adapter=ADAPTER, runner='mlx_lm.generate.serial',
    dataset_path=EVAL_SET, grader_path=f'{REPO}/msrf/rl/rewards.py',
    prompt_path=TMPL_PATH, prompt_text=TMPL,
    chat_template=TOKENIZER_CONFIG.read_text() if TOKENIZER_CONFIG.exists() else 'unknown',
    sampler={'temperature': 0.0, 'top_p': 0.0, 'top_k': 0},
    max_tokens=MAX_NEW, thinking=False, prompt_role=PROMPT_ROLE, batch_size=1)
if LIMIT: items = items[:LIMIT]
done = {}
if os.path.exists(OUT):
    try:
        prev = json.load(open(OUT))
        if (prev.get('run_manifest', {}).get('compatibility_sha256') == manifest['compatibility_sha256']
                and prev.get('run_manifest', {}).get('prompt_sha256') == manifest['prompt_sha256']
                and prev.get('run_manifest', {}).get('adapter_sha256') == manifest['adapter_sha256']):
            done = {r['id']: r for r in prev.get('rows', [])}
        else:
            print(f'[{TAG}] run manifest changed/missing -> discarding old rows (no mixed resume)', flush=True)
    except Exception:
        done = {}
todo = [it for it in items if it['id'] not in done]
print(f'[{TAG}] eval_set={EVAL_SET} n={len(items)} done={len(done)} todo={len(todo)}', flush=True)

if todo:
    SAMPLER = make_sampler(temp=0.0)
    model, tokenizer = load(MODEL, adapter_path=ADAPTER)
    print(f'[{TAG}] model loaded', flush=True)
    for it in todo:
        if PROMPT_ROLE == 'system':
            messages = [{'role': 'system', 'content': TMPL}, {'role': 'user', 'content': it['query']}]
        else:
            messages = [{'role': 'user', 'content': TMPL.replace('{{query}}', it['query'])}]
        try:
            prompt = tokenizer.apply_chat_template(messages,
                                                   tokenize=False, add_generation_prompt=True, enable_thinking=False)
        except TypeError:
            prompt = tokenizer.apply_chat_template(messages,
                                                   tokenize=False, add_generation_prompt=True)
        t1 = time.time()
        try:
            out = generate(model, tokenizer, prompt=prompt, max_tokens=MAX_NEW, sampler=SAMPLER)
        except Exception as e:
            out = ''
            print('  gen error', it['id'], str(e)[:200], flush=True)
        dt = time.time() - t1
        r = rw.is_correct(out, it['expected'], it['expected_type'], it['query'])
        row = {'id': it['id'], 'category': it.get('category'), 'query': it['query'],
               'expected': it['expected'], 'expected_type': it['expected_type'],
               'correct': bool(r['pass_']), 'extracted': r['extracted'], 'via': r['via'],
               'time_s': round(dt, 2), 'out_tokens': len(tokenizer.encode(out)) if out else 0,
               'capped': bool(out and len(tokenizer.encode(out)) >= MAX_NEW), 'out': out}
        done[it['id']] = row
        rows = list(done.values())
        acc = sum(x['correct'] for x in rows) / len(rows)
        json.dump({'tag': TAG, 'adapter': ADAPTER, 'eval_set': EVAL_SET, 'run_manifest': manifest,
                   'partial': len(rows) < len(items),
                   'summary': {'n': len(rows), 'accuracy': round(acc, 4)},
                   'rows': rows}, open(OUT, 'w'))
        print(f"  [{TAG}] {len(rows)}/{len(items)} {it['id']} {'PASS' if row['correct'] else 'FAIL'} {dt:.1f}s acc={acc:.3f}", flush=True)

rows = list(done.values())
acc = sum(x['correct'] for x in rows) / len(rows) if rows else 0
times = [x['time_s'] for x in rows]; toks = [x['out_tokens'] for x in rows]
summary = {'tag': TAG, 'adapter': ADAPTER, 'eval_set': EVAL_SET, 'n': len(rows),
           'partial': len(rows) < len(items), 'accuracy': round(acc, 4),
           'mean_time_s': round(sum(times) / len(times), 1) if times else None,
           'median_time_s': sorted(times)[len(times) // 2] if times else None,
           'mean_out_tokens': round(sum(toks) / len(toks), 1) if toks else None}
json.dump({'tag': TAG, 'adapter': ADAPTER, 'eval_set': EVAL_SET, 'run_manifest': manifest,
           'partial': summary['partial'], 'summary': summary, 'rows': rows}, open(OUT, 'w'))
print('SUMMARY', json.dumps(summary), flush=True)
