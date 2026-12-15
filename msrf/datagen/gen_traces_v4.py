#!/usr/bin/env python3
"""Gate 6-v4 — generate teacher traces with the v4 adaptive-reasoning prompt (300 train prompts).

system = msrf-v4.md (without the QUERY line), user = query, teacher = deepseek-v4.1-flash-1214.
Writes /tmp/pi/msrf-build/datagen_v4_raw.jsonl (resumable).
"""
import concurrent.futures as cf
import json, os, time, urllib.request

KEY = os.environ.get('OPENROUTER_API_KEY')
REPO = '/Users/samue/Desktop/2-CODE-PROJECTS/Experiment-projects/Promptfoo-tests/LLM-TEST-HARNESS'
v4 = open(f'{REPO}/msrf/prompts/msrf-v4.md').read()
SYSTEM = v4.split('QUERY:')[0].rstrip()
MODEL = 'deepseek/deepseek-v4.1-flash-1214'
items = json.load(open('/tmp/pi/msrf-build/train_prompts.json'))
OUT = '/tmp/pi/msrf-build/datagen_v4_raw.jsonl'

def call(it):
    body = {'model': MODEL,
            'messages': [{'role': 'system', 'content': SYSTEM}, {'role': 'user', 'content': it['query']}],
            'max_tokens': 6144, 'temperature': 0.3}
    data = json.dumps(body).encode()
    for attempt in range(5):
        try:
            req = urllib.request.Request('https://openrouter.ai/api/v1/chat/completions', data=data,
                                         headers={'Authorization': 'Bearer ' + KEY, 'Content-Type': 'application/json'})
            with urllib.request.urlopen(req, timeout=400) as r:
                d = json.loads(r.read())
            ch = d['choices'][0]; m = ch.get('message') or {}
            return dict(id=it['id'], category=it['category'], query=it['query'], expected=it['expected'],
                        expected_type=it['expected_type'], trace=m.get('content') or '',
                        finish_reason=ch.get('finish_reason'), usage=d.get('usage'))
        except Exception as e:
            print('retry', it['id'], attempt, str(e)[:160], flush=True)
            time.sleep(3 + attempt * 4)
    return dict(id=it['id'], error='failed', query=it['query'], expected=it['expected'],
                expected_type=it['expected_type'], category=it['category'])

def main():
    done = set()
    if os.path.exists(OUT):
        for l in open(OUT):
            try:
                r = json.loads(l)
                if not r.get('error'): done.add(r['id'])
            except Exception: pass
    todo = [it for it in items if it['id'] not in done]
    print(f'v4 items {len(items)} todo {len(todo)} (done {len(done)})', flush=True)
    with open(OUT, 'a') as f, cf.ThreadPoolExecutor(max_workers=12) as ex:
        futs = {ex.submit(call, it): it for it in todo}
        n = 0
        for fut in cf.as_completed(futs):
            r = fut.result(); f.write(json.dumps(r) + '\n'); f.flush(); n += 1
            if n % 25 == 0: print(f'  {n}/{len(todo)}', flush=True)
    print('v4 generation done', flush=True)

if __name__ == '__main__':
    main()
