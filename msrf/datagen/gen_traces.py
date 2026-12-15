#!/usr/bin/env python3
"""Gate 6 — generate teacher traces for the 300-prompt train pool.

Teacher: deepseek/deepseek-v4.1-flash-1214 (OpenRouter) with the frozen MSRF v3.0 system prompt.
Output: /tmp/pi/msrf-build/datagen_raw.jsonl (one record per prompt).
"""
import concurrent.futures as cf
import json, os, sys, time, urllib.request

KEY = os.environ.get('OPENROUTER_API_KEY')
if not KEY:
    raise SystemExit('OPENROUTER_API_KEY missing')

items = json.load(open('/tmp/pi/msrf-build/train_prompts.json'))
msgs = json.load(open('/tmp/pi/msrf-build/C_msrf_chat.json'))
SYSTEM = msgs[0]['content']
MODEL = 'deepseek/deepseek-v4.1-flash-1214'
OUT = '/tmp/pi/msrf-build/datagen_raw.jsonl'

def call(it):
    body = {'model': MODEL,
            'messages': [{'role': 'system', 'content': SYSTEM}, {'role': 'user', 'content': it['query']}],
            'max_tokens': 3072, 'temperature': 0.3}
    data = json.dumps(body).encode()
    for attempt in range(5):
        try:
            req = urllib.request.Request('https://openrouter.ai/api/v1/chat/completions', data=data,
                                         headers={'Authorization': 'Bearer ' + KEY, 'Content-Type': 'application/json'})
            with urllib.request.urlopen(req, timeout=300) as r:
                d = json.loads(r.read())
            ch = d['choices'][0]
            m = ch.get('message') or {}
            content = m.get('content') or ''
            return dict(id=it['id'], category=it['category'], query=it['query'], expected=it['expected'],
                        expected_type=it['expected_type'], trace=content,
                        reasoning=m.get('reasoning') or '', finish_reason=ch.get('finish_reason'),
                        usage=d.get('usage'))
        except Exception as e:
            msg = str(e)[:200]
            print('retry', it['id'], attempt, msg, flush=True)
            time.sleep(3 + attempt * 4)
    return dict(id=it['id'], error='failed', query=it['query'], expected=it['expected'],
                expected_type=it['expected_type'], category=it['category'])

def main():
    done = set()
    if os.path.exists(OUT):
        for line in open(OUT):
            try: done.add(json.loads(line)['id'])
            except Exception: pass
    todo = [it for it in items if it['id'] not in done]
    print(f'items {len(items)} todo {len(todo)} (done {len(done)})', flush=True)
    with open(OUT, 'a') as f, cf.ThreadPoolExecutor(max_workers=12) as ex:
        futs = {ex.submit(call, it): it for it in todo}
        n = 0
        for fut in cf.as_completed(futs):
            r = fut.result()
            f.write(json.dumps(r) + '\n'); f.flush()
            n += 1
            if n % 25 == 0:
                print(f'  {n}/{len(todo)}', flush=True)
    print('generation done', flush=True)

if __name__ == '__main__':
    main()
