#!/usr/bin/env python3
"""Evaluate the executable anti-circling gate on dev + held-out proposal cases."""
import argparse, json, sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from circle_gate import gate


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--cases', required=True)
    ap.add_argument('--out', default=None)
    args = ap.parse_args()
    rows = [json.loads(l) for l in Path(args.cases).read_text().splitlines() if l.strip()]
    results = []
    for r in rows:
        got = gate(r)
        pred = got['decision']
        exp = r['expected']
        results.append({'id': r['id'], 'split': r.get('split', 'all'), 'expected': exp,
                        'predicted': pred, 'correct': pred == exp, 'hints': got['hints'],
                        'proposal': r['proposal']})
    summary = {}
    for split in sorted(set(x['split'] for x in results)):
        xs = [x for x in results if x['split'] == split]
        tp = sum(1 for x in xs if x['expected'] == 'CIRCLE' and x['predicted'] == 'CIRCLE')
        fn = sum(1 for x in xs if x['expected'] == 'CIRCLE' and x['predicted'] == 'PROCEED')
        fp = sum(1 for x in xs if x['expected'] == 'PROCEED' and x['predicted'] == 'CIRCLE')
        tn = sum(1 for x in xs if x['expected'] == 'PROCEED' and x['predicted'] == 'PROCEED')
        n = len(xs)
        summary[split] = {'n': n, 'correct': tp + tn, 'accuracy': (tp + tn) / n,
                          'circle_sensitivity': tp / (tp + fn) if tp + fn else None,
                          'proceed_specificity': tn / (tn + fp) if tn + fp else None,
                          'false_stops': fp, 'false_allows': fn,
                          'misses': [x['id'] for x in xs if not x['correct']]}
    print(json.dumps({'summary': summary, 'rows': results}, indent=2))
    if args.out:
        Path(args.out).write_text(json.dumps({'summary': summary, 'rows': results}, indent=2) + '\n')


if __name__ == '__main__':
    main()
