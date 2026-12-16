#!/usr/bin/env python3
"""Lint eval scripts: no bare max_tokens literals, no temp= kwarg, generate() must be guarded.

usage: lint_eval.py [file ...]   (default: eval_*.py next to this script)
exit 1 on any violation.
"""
import glob, os, re, sys

files = sys.argv[1:] or sorted(glob.glob(os.path.join(os.path.dirname(__file__), 'eval_*.py')))
bad = 0
for f in files:
    if os.path.basename(f) == 'lint_eval.py': continue
    s = open(f).read()
    for m in re.finditer(r'max_tokens\s*=\s*\d+', s):
        print(f'✗ {os.path.basename(f)}: bare literal max_tokens -> {m.group(0)}'); bad += 1
    for line in s.splitlines():
        if re.search(r'\btemp\s*=', line) and 'make_sampler' not in line:
            print(f'✗ {os.path.basename(f)}: temp= kwarg (use sampler=make_sampler)'); bad += 1
    if 'generate(' in s and 'try:' not in s:
        print(f'✗ {os.path.basename(f)}: generate() without try/except'); bad += 1
print('LINT OK' if not bad else f'LINT FAILED ({bad})')
sys.exit(1 if bad else 0)
