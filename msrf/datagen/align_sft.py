#!/usr/bin/env python3
"""Gate 7b corrective — align the SFT rows with the eval contract.

Fixes (from the RCCA):
  1) prompt = EXACTLY the eval prompt (A_baseline: query + FINAL ANSWER instruction line)
  2) trace canonicalised: FINAL ANSWER line == expected, '[Confidence]:' label normalised
  3) same 245 train ids as the E1 split (val-24 stays held out)

usage: align_sft.py  -> /tmp/pi/msrf-build/train-aligned.jsonl
"""
import json, re

REPO = '/Users/samue/Desktop/2-CODE-PROJECTS/Experiment-projects/Promptfoo-tests/LLM-TEST-HARNESS'
tmpl = open(f'{REPO}/msrf/eval/prompts/A_baseline.txt').read()
grader = {json.loads(l)['id']: json.loads(l) for l in open('/tmp/pi/msrf-build/grader.jsonl')}
rows = [json.loads(l) for l in open('/tmp/pi/msrf-build/train-245.jsonl')]

out = []
changed_answer = 0
for r in rows:
    g = grader[r['id']]
    q = r['prompt'][0]['content']
    trace = r['completion'][0]['content']
    exp = str(g['expected'])
    # force FINAL ANSWER line to canonical expected (teacher trace was verified, so usually already equal)
    new_trace, n = re.subn(r'(?im)^\s*FINAL\s*ANSWER\s*:[^\n]*$', f'FINAL ANSWER: {exp}', trace)
    if n == 0:
        new_trace = trace.rstrip() + f'\n\nFINAL ANSWER: {exp}'
    changed_answer += (new_trace != trace)
    # normalise Confidence label
    new_trace = re.sub(r'(?im)^\s*Confidence\s*:', '[Confidence]:', new_trace)
    prompt = tmpl.replace('{{query}}', q)
    out.append({'id': r['id'], 'prompt': [{'role': 'user', 'content': prompt}],
                'completion': [{'role': 'assistant', 'content': new_trace}]})

with open('/tmp/pi/msrf-build/train-aligned.jsonl', 'w') as f:
    for r in out:
        f.write(json.dumps(r, ensure_ascii=False) + '\n')
print('wrote', len(out), 'aligned rows; FINAL ANSWER changed:', changed_answer)
