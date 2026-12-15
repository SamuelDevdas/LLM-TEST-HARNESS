#!/usr/bin/env python3
"""Create a train/val split of the 269 kept traces for fast iteration.
- val-24.json  : 24 items in eval_dataset.json schema (id, category, query, expected, expected_type)
- train-245.jsonl : the remaining 245 train rows
"""
import json, random

rows = [json.loads(l) for l in open('/tmp/pi/msrf-build/train.jsonl')]
grader = {json.loads(l)['id']: json.loads(l) for l in open('/tmp/pi/msrf-build/grader.jsonl')}
rng = random.Random(42)
val_ids = set(rng.sample([r['id'] for r in rows], 24))
train = [r for r in rows if r['id'] not in val_ids]
val = [grader[i] for i in sorted(val_ids)]
with open('/tmp/pi/msrf-build/train-245.jsonl', 'w') as f:
    for r in train: f.write(json.dumps(r, ensure_ascii=False) + '\n')
json.dump(val, open('/tmp/pi/msrf-build/val-24.json', 'w'))
print('train', len(train), 'val', len(val))
