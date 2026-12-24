#!/usr/bin/env python3
"""Audit an executable-task split for leakage and balance.

Checks:
- zero duplicate source code across train/valid/sealed (and within each split)
- zero duplicate (source, input) pairs across splits
- type distribution (balanced prose tasks should be balanced)
- SHA-256 of every split file; optionally write JSON report

usage:
  python audit_split.py --train train.jsonl --valid valid.jsonl --sealed eval.jsonl \
      --out audit.json
Exit code 1 if any cross-split source overlap is found.
"""
import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path


def row_code_and_input(row):
    if 'messages' in row:
        txt = row['messages'][0]['content']
        if '```python' not in txt or '\n```' not in txt:
            raise ValueError('chat row has no python code block')
        code = txt.split('```python\n', 1)[1].split('\n```', 1)[0]
        inp = None
        if 'assert f(' in txt:
            try:
                inp = txt.rsplit('assert f(', 1)[1].split(') ==', 1)[0]
            except Exception:
                inp = None
        return code, inp
    return row['code'], row.get('input')


def load(path):
    rows = [json.loads(l) for l in Path(path).read_text().splitlines() if l.strip()]
    task_mode = bool(rows) and all('original' in r and 'patched' in r for r in rows)
    codes = []
    pairs = []
    types = []
    ids = []
    for r in rows:
        if task_mode:
            fn = r.get('function', '')
            codes.append('FAMILY:' + fn + '\n' + r['original'])
            pairs.append((fn, r['original'], r['patched']))
            types.append(r.get('expected'))
            ids.append(r.get('id'))
        else:
            c, i = row_code_and_input(r)
            codes.append(c)
            pairs.append((c, i))
            if 'type' in r:
                types.append(r['type'])
    return rows, codes, pairs, types, ids


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--train', required=True)
    ap.add_argument('--valid', required=True)
    ap.add_argument('--sealed', required=True)
    ap.add_argument('--out', default=None)
    args = ap.parse_args()
    names = ['train', 'valid', 'sealed']
    paths = [args.train, args.valid, args.sealed]
    sets = {}
    report = {'files': {}, 'duplicates_within': {}, 'overlap_codes': {}, 'overlap_pairs': {}}
    for name, path in zip(names, paths):
        rows, codes, pairs, types, ids = load(path)
        task_mode = bool(rows) and all('original' in r and 'patched' in r for r in rows)
        report['files'][name] = {
            'path': path, 'n': len(rows),
            'sha256': hashlib.sha256(Path(path).read_bytes()).hexdigest(),
            'unique_codes': len(set(codes)),
            'mode': 'task' if task_mode else 'code',
            'types': dict(Counter(types)),
        }
        if task_mode:
            report['duplicates_within'][name] = len(ids) - len(set(ids))
        else:
            report['duplicates_within'][name] = len(codes) - len(set(codes))
        sets[name] = {'codes': set(codes), 'pairs': set(pairs)}
    for a, b in [('train', 'valid'), ('train', 'sealed'), ('valid', 'sealed')]:
        report['overlap_codes'][f'{a}&{b}'] = len(sets[a]['codes'] & sets[b]['codes'])
        report['overlap_pairs'][f'{a}&{b}'] = len(sets[a]['pairs'] & sets[b]['pairs'])
    report['ok'] = (all(v == 0 for v in report['duplicates_within'].values())
                    and all(v == 0 for v in report['overlap_codes'].values())
                    and all(v == 0 for v in report['overlap_pairs'].values()))
    print(json.dumps(report, indent=2))
    if args.out:
        Path(args.out).write_text(json.dumps(report, indent=2) + '\n')
    if not report['ok']:
        raise SystemExit(2)


if __name__ == '__main__':
    main()
