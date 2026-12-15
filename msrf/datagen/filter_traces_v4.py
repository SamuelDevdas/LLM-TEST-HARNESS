#!/usr/bin/env python3
"""Gate 6-v4 filter: verify v4 traces and enforce the v4 structure."""
import importlib.util, json
from collections import defaultdict

REPO = '/Users/samue/Desktop/2-CODE-PROJECTS/Experiment-projects/Promptfoo-tests/LLM-TEST-HARNESS'
spec = importlib.util.spec_from_file_location('rewards', f'{REPO}/msrf/rl/rewards.py')
rw = importlib.util.module_from_spec(spec); spec.loader.exec_module(rw)

REQ = ['[FRAME]', '[ROUTE]', '[REASON]', '[REOPEN]', '[ANSWER]', '[Candidates]', '[Route]', 'FINAL ANSWER:']

rows = [json.loads(l) for l in open('/tmp/pi/msrf-build/datagen_v4_raw.jsonl') if l.strip()]
print('v4 raw rows:', len(rows))
train, grader, rejects = [], [], []
stats = defaultdict(lambda: {'n': 0, 'pass': 0, 'struct': 0, 'kept': 0})
sw = 0
for r in rows:
    c = stats[r['category']]; c['n'] += 1
    tr = r.get('trace') or ''
    if not tr:
        rejects.append((r['id'], 'empty')); continue
    res = rw.is_correct(tr, r['expected'], r['expected_type'], r['query'])
    struct = all(t in tr for t in REQ)
    c['pass'] += int(bool(res['pass_'])); c['struct'] += int(struct)
    if '[Switching to' in tr: sw += 1
    if res['pass_'] and struct:
        c['kept'] += 1
        train.append({'id': r['id'], 'prompt': [{'role': 'user', 'content': r['query']}],
                      'completion': [{'role': 'assistant', 'content': tr}]})
        grader.append({'id': r['id'], 'category': r['category'], 'query': r['query'],
                       'expected': r['expected'], 'expected_type': r['expected_type']})
    else:
        rejects.append((r['id'], 'wrong' if not res['pass_'] else 'structure'))

print('kept', len(train), 'of', len(rows), '| with [Switching to', sw)
for k, v in stats.items(): print(f'  {k:20s} n={v["n"]:3d} pass={v["pass"]:3d} struct={v["struct"]:3d} kept={v["kept"]:3d}')
with open('/tmp/pi/msrf-build/train-v4.jsonl', 'w') as f:
    for r in train: f.write(json.dumps(r, ensure_ascii=False) + '\n')
with open('/tmp/pi/msrf-build/grader-v4.jsonl', 'w') as f:
    for r in grader: f.write(json.dumps(r, ensure_ascii=False) + '\n')
with open('/tmp/pi/msrf-build/rejects-v4.jsonl', 'w') as f:
    for rid, why in rejects: f.write(json.dumps({'id': rid, 'reason': why}) + '\n')
print('wrote train-v4.jsonl', len(train))
