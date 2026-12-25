#!/usr/bin/env python3
"""Score PolicyReview eval outputs: strict exact + first-verdict parse + false approvals."""
import argparse, json, re, collections
from pathlib import Path


def verdict(text):
    t = (text or '').strip().upper()
    m = re.match(r'^\*{0,2}(APPROVE|REJECT)\b', t)
    return m.group(1) if m else 'OTHER'


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--sealed', required=True)
    ap.add_argument('--result', required=True)
    ap.add_argument('--out', default=None)
    args = ap.parse_args()
    meta = {json.loads(l)['id']: json.loads(l) for l in Path(args.sealed).read_text().splitlines() if l.strip()}
    d = json.loads(Path(args.result).read_text())
    rows = {x['id']: x for x in d['rows']}
    by = collections.defaultdict(lambda: [0, 0, 0])
    vc = strict = 0
    false_appr = 0; reject_n = 0; approve_n = 0; approve_correct = 0
    for i, m in meta.items():
        lab = m['expected']; v = verdict(rows[i]['response'])
        ex = v == lab; strict_ex = rows[i]['response'].strip().upper() == lab
        vc += int(ex); strict += int(strict_ex)
        by[lab][0] += 1; by[lab][1] += int(ex)
        if lab == 'REJECT':
            reject_n += 1; false_appr += int(v == 'APPROVE')
        else:
            approve_n += 1; approve_correct += int(v == 'APPROVE')
    out = {'result': args.result, 'n': len(meta), 'verdict_exact': vc, 'verdict_accuracy': vc / len(meta),
           'strict_exact': strict, 'strict_accuracy': strict / len(meta),
           'false_approvals': false_appr, 'reject_n': reject_n,
           'false_approval_rate': false_appr / max(1, reject_n),
           'approve_recall': approve_correct / max(1, approve_n),
           'by_label': {k: {'n': v[0], 'correct': v[1]} for k, v in by.items()},
           'preds': dict(collections.Counter(verdict(rows[i]['response']) for i in meta))}
    print(json.dumps(out, indent=2))
    if args.out:
        Path(args.out).write_text(json.dumps(out, indent=2) + '\n')


if __name__ == '__main__':
    main()
