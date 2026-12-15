#!/usr/bin/env python3
"""Gate 6 filter: verify teacher traces with the shared verifier + structure compliance,
write train.jsonl (prompt=user query -> completion=assistant trace), grader.jsonl, and stats."""
import importlib.util, json
from collections import defaultdict

spec = importlib.util.spec_from_file_location(
    'rewards', '/Users/samue/Desktop/2-CODE-PROJECTS/Experiment-projects/Promptfoo-tests/LLM-TEST-HARNESS/msrf/rl/rewards.py')
rw = importlib.util.module_from_spec(spec); spec.loader.exec_module(rw)

TAGS = ('[UNDERSTAND]', '[PLAN]', '[SOLVE]', '[VERIFY]', '[ANSWER]')

rows = [json.loads(l) for l in open('/tmp/pi/msrf-build/datagen_raw.jsonl') if l.strip()]
print('raw rows:', len(rows))

train, grader, rejects = [], [], []
stats = defaultdict(lambda: {'n': 0, 'pass': 0, 'compliant': 0, 'kept': 0})
for r in rows:
    c = stats[r['category']]
    c['n'] += 1
    if r.get('error') or not r.get('trace'):
        rejects.append((r['id'], 'empty')); continue
    res = rw.is_correct(r['trace'], r['expected'], r['expected_type'], r['query'])
    compliant = all(t in r['trace'] for t in TAGS) and ('FINAL ANSWER:' in r['trace'].upper())
    c['pass'] += int(bool(res['pass_']))
    c['compliant'] += int(compliant)
    if res['pass_'] and compliant:
        c['kept'] += 1
        train.append({
            'id': r['id'],
            'prompt': [{'role': 'user', 'content': r['query']}],
            'completion': [{'role': 'assistant', 'content': r['trace']}],
        })
        grader.append({'id': r['id'], 'category': r['category'], 'query': r['query'],
                       'expected': r['expected'], 'expected_type': r['expected_type']})
    else:
        rejects.append((r['id'], 'wrong' if not res['pass_'] else 'noncompliant'))

print('kept', len(train), 'of', len(rows))
for k, v in stats.items():
    print(f'  {k:20s} n={v["n"]:3d} pass={v["pass"]:3d} compliant={v["compliant"]:3d} kept={v["kept"]:3d}')

with open('/tmp/pi/msrf-build/train.jsonl', 'w') as f:
    for r in train: f.write(json.dumps(r, ensure_ascii=False) + '\n')
with open('/tmp/pi/msrf-build/grader.jsonl', 'w') as f:
    for r in grader: f.write(json.dumps(r, ensure_ascii=False) + '\n')
with open('/tmp/pi/msrf-build/rejects.jsonl', 'w') as f:
    for rid, why in rejects: f.write(json.dumps({'id': rid, 'reason': why}) + '\n')
print('wrote train.jsonl', len(train), '| grader.jsonl', len(grader), '| rejects', len(rejects))
