#!/usr/bin/env python3
"""Evaluate a PASS/FAIL task JSONL on the running oMLX model via HTTP chat completions."""
import argparse, json, re, time, urllib.request
from pathlib import Path


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', required=True)
    ap.add_argument('--eval', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--max-tokens', type=int, default=8)
    ap.add_argument('--timeout', type=float, default=60.0)
    args = ap.parse_args()
    key = json.load(open('/Users/samue/.omlx/settings.json'))['auth']['api_key']
    rows = [json.loads(l) for l in Path(args.eval).read_text().splitlines() if l.strip()]
    results = []
    t0 = time.time()
    for r in rows:
        body = {'model': args.model,
                'messages': [{'role': 'user', 'content': r['prompt']}],
                'max_tokens': args.max_tokens, 'temperature': 0, 'enable_thinking': False}
        req = urllib.request.Request('http://127.0.0.1:8000/v1/chat/completions',
                                     data=json.dumps(body).encode(),
                                     headers={'Authorization': 'Bearer ' + key,
                                              'Content-Type': 'application/json'})
        try:
            resp = json.load(urllib.request.urlopen(req, timeout=args.timeout))
            text = (resp['choices'][0]['message'].get('content') or '').strip()
            usage = resp.get('usage', {})
            finish = resp['choices'][0].get('finish_reason')
        except Exception as e:
            text = f'__ERROR__ {type(e).__name__}: {e}'
            usage = {}; finish = 'error'
        norm = re.sub(r'^```[a-zA-Z]*\s*|```$', '', text).strip().strip('`').strip()
        exact = norm == r['expected']
        results.append({'id': r['id'], 'expected': r['expected'], 'response': text,
                        'normalized': norm, 'exact': exact, 'finish_reason': finish,
                        'usage': usage})
    elapsed = time.time() - t0
    n = len(rows); exact = sum(1 for x in results if x['exact'])
    by = {lab: {'n': sum(1 for r in rows if r['expected'] == lab),
                'correct': sum(1 for x in results if x['expected'] == lab and x['exact'])}
          for lab in ('PASS', 'FAIL')}
    # false approvals: expected FAIL but predicted PASS
    false_approvals = sum(1 for x in results if x['expected'] == 'FAIL' and x['normalized'] == 'PASS')
    out = {'model': args.model, 'n': n, 'exact': exact, 'accuracy': exact / n,
           'by_label': by, 'false_approvals': false_approvals,
           'false_approval_rate': false_approvals / max(1, by['FAIL']['n']),
           'seconds': round(elapsed, 2), 'rows': results}
    Path(args.out).write_text(json.dumps(out, indent=1) + '\n')
    print({k: out[k] for k in ('model', 'n', 'exact', 'accuracy', 'by_label',
                               'false_approvals', 'false_approval_rate', 'seconds')})
    print('wrote', args.out)


if __name__ == '__main__':
    main()
