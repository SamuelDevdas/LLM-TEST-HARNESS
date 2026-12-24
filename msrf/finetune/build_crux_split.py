"""Build disjoint CRUXEval train/valid/test chat splits for Qwen3.5-4B QLoRA e2e demo."""
import json
import random
from pathlib import Path

DATA = Path('/tmp/pi/cruxeval/cruxeval.jsonl')
OUT = Path('/tmp/pi/ft-crux-data')
OUT.mkdir(parents=True, exist_ok=True)
items = [json.loads(l) for l in DATA.read_text().splitlines() if l.strip()]
# Exclude ThinkingCap prompt-tested hard subset (77 items) from demo eval/train.
hard_idx = set(json.loads(Path(
    '/Users/samue/Desktop/2-CODE-PROJECTS/Experiment-projects/Promptfoo-tests/'
    'LLM-TEST-HARNESS/msrf/review-bench/evidence/cruxeval/hard_subset_indices.json').read_text()))
pool = [i for i in range(len(items)) if i not in hard_idx]
rng = random.Random(123)
rng.shuffle(pool)
eval_idx = pool[:120]
valid_idx = pool[120:180]
train_idx = pool[180:680]


def prompt(it):
    return ("Compute the exact output of this Python function on the given input. "
            "Reply with only the literal output, no explanation.\n\n"
            "```python\n" + it['code'].strip() + "\n```\n"
            f"assert f({it['input']}) == ?")


def chat(it):
    return {"messages": [{"role": "user", "content": prompt(it)},
                         {"role": "assistant", "content": it['output'].strip()}]}


train = [chat(items[i]) for i in train_idx]
valid = [chat(items[i]) for i in valid_idx]
eval_rows = [{"id": items[i]['id'], "idx": i, "prompt": prompt(items[i]),
              "expected": items[i]['output'], "code": items[i]['code'],
              "input": items[i]['input']} for i in eval_idx]
for name, rows in (('train', train), ('valid', valid)):
    with open(OUT / f'{name}.jsonl', 'w') as f:
        for r in rows:
            f.write(json.dumps(r) + "\n")
(OUT / 'eval.jsonl').write_text('\n'.join(json.dumps(r) for r in eval_rows) + '\n')
# empty test file for mlx_lm.lora data dir compatibility
(OUT / 'test.jsonl').write_text('\n'.join(json.dumps(r) for r in eval_rows[:5]) + '\n')
(OUT / 'split_meta.json').write_text(json.dumps({
    'train': len(train), 'valid': len(valid), 'eval': len(eval_rows),
    'excluded_hard_subset': sorted(hard_idx), 'seed': 123,
    'train_idx': train_idx, 'valid_idx': valid_idx, 'eval_idx': eval_idx}, indent=1) + '\n')
print('wrote', len(train), 'train', len(valid), 'valid', len(eval_rows), 'eval')
