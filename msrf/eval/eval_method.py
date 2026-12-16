#!/usr/bin/env python3
"""Aligned method-prompt screen: val-24, thinking OFF, temp 0, temperature-matched baseline.

usage: eval_method.py <tag> [max_new] [prompt_file]
Prompt defaults to REPO/msrf/prompts/msrf-v4.1.md (only variable vs baseline = the method text).
Writes /tmp/pi/msrf-build/evalr-<tag>.json incrementally (resumable by item id).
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

TAG = sys.argv[1] if len(sys.argv) > 1 else 'v41off'
_EVAL_CFG = json.load(open(f'{REPO}/msrf/eval/eval_config.json'))
MAX_NEW = int(sys.argv[2]) if len(sys.argv) > 2 else int(os.environ.get('MSRF_MAX_TOKENS', _EVAL_CFG.get('screen_max_tokens', _EVAL_CFG['max_tokens'])))
MODEL = '/Users/samue/.omlx/models/unsloth/Qwen3.5-4B'
EVAL_SET = os.environ.get('MSRF_EVAL_SET', '/tmp/pi/msrf-build/val-24.json')
OUT = f'/tmp/pi/msrf-build/evalr-{TAG}.json'
items = json.load(open(EVAL_SET))
PROMPT_FILE = sys.argv[3] if len(sys.argv) > 3 else f'{REPO}/msrf/prompts/msrf-v4.1.md'
PROMPT_ROLE = os.environ.get('MSRF_PROMPT_ROLE', 'user')
if PROMPT_ROLE not in ('user', 'system'):
    raise SystemExit('MSRF_PROMPT_ROLE must be user or system')
v41 = open(PROMPT_FILE).read()
if is_reserved_holdout(EVAL_SET):
    print(f'[{TAG}] RESERVED HOLDOUT: confirmation only, never calibration/training', flush=True)
TOKENIZER_CONFIG = Path(MODEL) / 'tokenizer_config.json'
manifest = build_manifest(
    model_id=MODEL, adapter=None, runner='mlx_lm.generate.serial',
    dataset_path=EVAL_SET, grader_path=f'{REPO}/msrf/rl/rewards.py',
    prompt_path=PROMPT_FILE, prompt_text=v41,
    chat_template=TOKENIZER_CONFIG.read_text() if TOKENIZER_CONFIG.exists() else 'unknown',
    sampler={'temperature': 0.0, 'top_p': 0.0, 'top_k': 0},
    max_tokens=MAX_NEW, thinking=False, prompt_role=PROMPT_ROLE, batch_size=1)

done = {}
if os.path.exists(OUT):
    try:
        prev = json.load(open(OUT))
        if (prev.get('run_manifest', {}).get('compatibility_sha256') == manifest['compatibility_sha256']
                and prev.get('run_manifest', {}).get('prompt_sha256') == manifest['prompt_sha256']):
            done = {r['id']: r for r in prev.get('rows', [])}
        else:
            print(f'[{TAG}] run manifest changed/missing -> discarding old rows', flush=True)
    except Exception:
        done = {}
todo = [it for it in items if it['id'] not in done]
print(f'[{TAG}] n={len(items)} done={len(done)} todo={len(todo)} max_new={MAX_NEW}', flush=True)

SAMPLER = make_sampler(temp=0.0)
model, tokenizer = load(MODEL)
for it in todo:
    if PROMPT_ROLE == 'system':
        msgs = [{'role': 'system', 'content': v41}, {'role': 'user', 'content': it['query']}]
    else:
        msgs = [{'role': 'user', 'content': v41.replace('{{query}}', it['query'])}]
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
           'out_tokens': len(tokenizer.encode(out)) if out else 0,
           'capped': bool(out and len(tokenizer.encode(out)) >= MAX_NEW), 'out': out}
    done[it['id']] = row
    rows = list(done.values()); acc = sum(x['correct'] for x in rows) / len(rows)
    json.dump({'tag': TAG, 'mode': 'method', 'eval_set': EVAL_SET, 'run_manifest': manifest,
               'partial': len(rows) < len(items),
               'summary': {'n': len(rows), 'accuracy': round(acc, 4),
                           'mean_out_tokens': round(sum(x['out_tokens'] for x in rows) / len(rows), 1),
                           'mean_time_s': round(sum(x['time_s'] for x in rows) / len(rows), 1)},
               'rows': rows}, open(OUT, 'w'))
    print(f'  [{TAG}] {len(rows)}/{len(items)} {it["id"]} {"PASS" if row["correct"] else "FAIL"} {dt:.1f}s acc={acc:.3f}', flush=True)
print('DONE', TAG, flush=True)
