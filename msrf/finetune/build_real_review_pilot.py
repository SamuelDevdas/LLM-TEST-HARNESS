#!/usr/bin/env python3
"""Build a 30-item real-repo executable patch-review pilot.

Functions are read from actual repository files (not authored micro-functions). Each
function has a hidden probe suite; original vs patched outputs on all probes determine
PASS/FAIL exactly (exception counts as output). PASS variants are behavior-preserving
transforms (local rename / return materialization / reversed equality); FAIL variants are
single AST edits with a concrete witness. Output frozen eval JSONL + meta + audit.

usage: python build_real_review_pilot.py --out /tmp/pi/real-review-pilot --seed 20270104
"""
import argparse
import ast
import copy
import hashlib
import json
import random
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
NS_BASE = {'__builtins__': __builtins__}
import re as _re, ast as _ast, json as _json, html as _html, difflib as _difflib, math as _math
import hashlib as _hashlib, heapq as _heapq, itertools as _itertools, signal as _signal
from collections import deque as _deque
from fractions import Fraction as _Fraction
from itertools import combinations as _combinations
NS_BASE.update({'re': _re, 'ast': _ast, 'json': _json, 'html': _html, 'difflib': _difflib,
                'math': _math, 'hashlib': _hashlib, 'Fraction': _Fraction,
                'combinations': _combinations, 'heapq': _heapq, 'deque': _deque,
                'itertools': _itertools,
                'PAIR_FIELDS': ('model_id', 'runner', 'dataset_sha256', 'grader_sha256',
                                'chat_template_sha256', 'sampler', 'max_tokens', 'thinking',
                                'prompt_role', 'batch_size'),
                'OPTION_RE': _re.compile(r'^([A-J])[.)]\\s+(.*)$', _re.M),
                'KNOWN_TAGS': {'fp8', 'reasoning', 'agentic', 'qwen4-moe', 'exl3', '2-bit',
                               'license:apache-2.0', 'region:us', 'base_model:quantized:', 'distill',
                               'basalt', 'omlx', 'moe', 'transformers', 'unsloth', '3-bit',
                               'conversational', 'llama.cpp', '8-bit', 'mlx-community', '6-bit',
                               'mixture-of-experts', 'mlx', 'qwen4-35b-a3b', 'image-text-to-text',
                               'imatrix', 'mxfp4', 'text-generation', 'coding', 'nvfp4', 'qat',
                               'quantized', 'mistral', 'license:other', 'dflash2', '4-bit',
                               'bfloat16', 'gguf', 'bf16', 'en', 'qwen4', 'apple-silicon',
                               'safetensors', 'endpoints_compatible'}})


class _EvalTimeout(Exception):
    pass


def _alarm(signum, frame):
    raise _EvalTimeout()


_signal.signal(_signal.SIGALRM, _alarm)

CASES = [
    {
        'file': 'msrf/eval/build_holdout.py', 'name': 'norm',
        'probes': [('',), (None,), ('  Hello\tWorld\n',), ('A  B',), ('UPPER',), ('  x  y ',), ('ÄÖ',), ('a\nb',)],
    },
    {
        'file': 'msrf/eval/build_holdout.py', 'name': 'boxed_answer',
        'probes': [('\\boxed{42}',), ('no answer',), ('x \\boxed{a{b}c} tail',), ('\\boxed{unclosed',), ('\\boxed{  }',), ('\\boxed{1}\\boxed{2}',), ('\\boxed{}',), ('a \\boxed{{}}',)],
    },
    {
        'file': 'msrf/eval/build_holdout.py', 'name': 'bbh_answer',
        'probes': [('(A)',), ('(J)',), (' (B) ',), ('123',), ('-5',), ('hello',), ('(K)',), ('',)],
    },
    {
        'file': 'msrf/finetune/eval_qwen35.py', 'name': 'normalize',
        'probes': [('  hi  ',), ('<think>secret</think>answer',), ('```python\n1\n```',), ('`code`',), ('  ```\nx\n```  ',), ('no fence',), ('``a``',), ('',)],
    },
    {
        'file': 'msrf/review-bench/rb3/cruxeval_run.py', 'name': 'normalize_pred',
        'probes': [('  hi  ',), ('```python\n1\n```',), ('`code`',), ('no fence',), ('``a``',), ('',)],
    },
    {
        'file': 'msrf/finetune/make_ft_review.py', 'name': 'out_type',
        'probes': [('True',), ('False',), ("'abc'",), ('"x"',), ('[1, 2]',), ('(1,)',), ("{'a': 1}",), ('set()',), ('3.14',), ('-2',), ('NaN',), ('abc',)],
    },
    {
        'file': 'msrf/reports/make_review.py', 'name': 'chip',
        'probes': [(True, 'ok'), (False, 'bad'), (True, 'a<b'), (False, ''), (True, '✓'), (False, '"q"')],
    },
    {
        'file': 'msrf/eval/visual/visual_grade.py', 'name': 'close_enough',
        'probes': [([10, 20, 30], [10, 20, 30]), ([10, 20, 30], [70, 80, 90]), ([0, 0, 0], [61, 0, 0]), ([0, 0, 0], [60, 0, 0]), ([1, 2], [1, 2]), ([0, 0, 0], [0, 0, 0], 0), ([0, 0, 0], [10, 0, 0], 5)],
    },
    {
        'file': 'msrf/review-bench/rb3/cruxeval_run.py', 'name': 'parse_reply',
        'probes': [('C1 PASS 000 | a\nC2 FAIL 111 | b', ['C1', 'C2']), ('C2: PASS', ['C1', 'C2']), ('nope', ['C1']), ('  C1 |  x  ', ['C1']), ('C1 PASS\nC1 FAIL', ['C1']), ('', ['C1'])],
    },
    {
        'file': 'msrf/rl/rewards.py', 'name': 'clean',
        'probes': [(None,), ('',), ('  **bold**  ',), ('`x`',), ('"quoted"',), ('(a)',), ('[1]',), ('text...',), ('  .  ',), ('under_score',)],
    },
]

FRESH_CASES = [
    {'file': 'msrf/rl/rewards.py', 'name': 'normalise_text',
     'probes': [(None,), ('',), ('Hello, World!',), ('  A--B  ',), ('ABC123',), ('a_b/c',), ('MiXeD 42',), ('é',)]},
    {'file': 'msrf/eval/visual/visual_grade.py', 'name': 'code_block',
     'probes': [('```html\n<div>x</div>\n```',), ('```svg\n<svg/>\n```',), ('plain',), ('```\ncode\n```',), ('prefix ```python\nx=1\n``` suffix',), ('',)]},
    {'file': 'msrf/eval/build_dataset.py', 'name': 'yaml_block',
     'probes': [('a\nb',), ('',), ('  x',), ('a\n\nb',), ('one line',), ('a\nb', '  ')]},
    {'file': 'msrf/reports/make_review.py', 'name': 'diff_html',
     'probes': [('a\nb\nc', 'a\nc'), ('x', 'x'), ('a\nb', 'a\nc\nd'), ('', ''), ('l1\nl2', 'l1\nl2\nl3'), ('A\nB', 'B\nA')]},
    {'file': 'msrf/finetune/audit_split.py', 'name': 'row_code_and_input',
     'probes': [({'code': 'def f(): pass', 'input': '1'},), ({'messages': [{'role': 'user', 'content': '```python\ndef f(x):\n    return x\n```'}]},), ({'messages': [{'role': 'user', 'content': '```python\ndef f(x):\n    return x\n```\nassert f(1) == ?'}]},), ({'code': 'x=1'},)]},
    {'file': 'msrf/finetune/post_run_audit.py', 'name': 'mcnemar',
     'probes': [({'a': True, 'b': False}, {'a': True, 'b': True}, ['a', 'b']), ({'a': True}, {'a': True}, ['a']), ({'a': True, 'b': False}, {'a': False, 'b': True}, ['a', 'b']), ({'a': True, 'b': True}, {'a': False, 'b': False}, ['a', 'b']), ({'a': True, 'b': True}, {'a': True, 'b': True}, ['a']), ({'a': True, 'b': False, 'c': False}, {'a': False, 'b': True, 'c': True}, ['a', 'b', 'c'])]},
    {'file': 'msrf/eval/stats.py', 'name': 'exact_mcnemar',
     'probes': [({'a': True, 'b': False}, {'a': True, 'b': True}), ({'a': True}, {'a': True}), ({'a': True, 'b': False}, {'a': False, 'b': True}), ({'a': True, 'b': True}, {'a': False, 'b': False}), ({'a': True, 'b': False, 'c': False}, {'a': False, 'b': True, 'c': True}), ({}, {})]},
    {'file': 'msrf/eval/visual/visual_grade.py', 'name': 'wrap',
     'probes': [('<html>x</html>',), ('<svg><g/></svg>',), ('<div>hi</div>',), ('',), ('<HTML>',), ('<p>',)]},
    {'file': 'msrf/rl/calib_pool.py', 'name': 'build_prompt',
     'probes': [('Q: {{query}}', 'hi'), ('no template', 'x'), ('{{query}}{{query}}', 'a'), ('', 'q'), ('T {{query}}', '{{query}}')]},
    {'file': 'msrf/finetune/post_run_audit.py', 'name': 'wilson',
     'probes': [(0, 10), (5, 10), (10, 10), (1, 1), (2, 3), (59, 100), (1, 10, 1.0)]},
]

REF_ROOT = '/Users/samue/Desktop/1-QUICK REFERENCE/reference_projects/SD-PersonalToolbox/'
CONFIRM_CASES = [
    {'file': REF_ROOT + 'utils/local-model-serving/hard_quality_tests.py', 'name': '_raft_ref',
     'probes': [([1, 2, 3], [[1, 2, 3], [1, 2, 3]]), ([1, 2], [[1, 3], [1, 2]]), ([1], [[1, 2, 3]]), ([1, 2, 3], [[1, 2], [1, 2, 3]]), ([], [[], []]), ([5, 6], [[5, 7], [5, 6], [5, 6]])]},
    {'file': REF_ROOT + 'utils/local-model-serving/hard_quality_tests.py', 'name': '_cron_field',
     'probes': [('*/5', 0, 10), ('1-3', 0, 10), ('1,3,5', 0, 10), ('2', 0, 10), ('10-2', 0, 10), ('*/2', 0, 6)]},
    {'file': REF_ROOT + 'utils/local-model-serving/hard_quality_tests.py', 'name': '_ws_ref',
     'probes': [([],), ([(1, 3, 5)],), ([(1, 3, 5), (3, 5, 2)],), ([(1, 3, 5), (2, 4, 6)],), ([(1, 2, 1), (2, 3, 2), (3, 4, 3)],), ([(1, 5, 1), (0, 1, 2)],)]},
    {'file': REF_ROOT + 'utils/local-model-serving/extreme_quality_tests.py', 'name': '_mc_ref',
     'probes': [([2, 3, 4],), ([1, 2, 3, 4],), ([5, 2, 3],), ([1, 2],), ([2, 2, 2, 2],)]},
    {'file': REF_ROOT + 'utils/local-model-serving/extreme_quality_tests.py', 'name': '_components',
     'probes': [(3, []), (3, [(0, 1)]), (4, [(0, 1), (1, 2)]), (4, [(0, 1), (2, 3)]), (5, [(0, 1), (1, 2), (3, 4)]), (1, [])]},
    {'file': REF_ROOT + 'utils/local-model-serving/extreme_quality_tests.py', 'name': '_inv_ref',
     'probes': [([1, 2, 3],), ([3, 1, 2],), ([2, 2, 2],), ([],), ([5],), ([3, 2, 1],)]},
    {'file': REF_ROOT + 'utils/local-model-serving/visual_quality_run.py', 'name': 'extract_html',
     'probes': [('```html\n<b>x</b>\n```',), ('prefix\n<!DOCTYPE html><p>',), ('<html>x</html>',), ('plain',), ('',), ('```\nx\n```',)]},
    {'file': REF_ROOT + 'utils/review-bench/cases.py', 'name': 'digest',
     'probes': [('',), ('a',), ('abc',), ('hello world',), ('PASS',), ('0' * 10,)]},
    {'file': REF_ROOT + 'utils/local-model-serving/hard_quality_run.py', 'name': 'norm_answer',
     'probes': [('42',), ('1/2',), ('  3 ',), ('3.5',), ('1/0',), ('abc',), ('',)]},
    {'file': 'msrf/eval/build_dataset.py', 'name': 'yaml_scalar',
     'probes': [('abc',), ('"x"',), ('a\nb',), ('',), ('123',), ('é',)]},
]

NEXT_CASES = [
    {'file': REF_ROOT + 'utils/local-model-serving/hard_quality_tests.py', 'name': '_dijkstra_ref',
     'probes': [(3, [(0, 1, 2), (1, 2, 3)], 0, 2), (3, [(0, 1, 2)], 0, 2), (4, [(0, 1, 1), (0, 2, 5), (2, 1, 1), (1, 3, 1), (2, 3, 1)], 0, 3), (1, [], 0, 0), (4, [(0, 1, 4), (1, 2, 4), (2, 3, 4), (0, 3, 20)], 0, 3)]},
    {'file': REF_ROOT + 'utils/local-model-serving/hard_quality_tests.py', 'name': '_mf_ref',
     'probes': [(4, [(0, 1, 2), (1, 3, 2)], 0, 3), (4, [(0, 1, 1), (0, 2, 1), (1, 3, 1), (2, 3, 1)], 0, 3), (3, [(0, 1, 1), (0, 2, 1), (1, 2, 1)], 0, 2), (3, [], 0, 2), (5, [(0, 1, 3), (1, 4, 2), (0, 2, 1), (2, 4, 1)], 0, 4)]},
    {'file': REF_ROOT + 'utils/local-model-serving/extreme_quality_tests.py', 'name': '_dl_ref',
     'probes': [('', ''), ('a', ''), ('', 'b'), ('kitten', 'sitting'), ('abc', 'abc'), ('a', 'b')]},
    {'file': REF_ROOT + 'utils/local-model-serving/extreme_quality_tests.py', 'name': '_glob_ref',
     'probes': [('a*',), ('?',), ('[a-z]',), ('[!a-z]',), ('a\\*',), ('[abc]',)]},
    {'file': REF_ROOT + 'utils/codex-qwen/qwen_responses.py', 'name': 'parameter_value',
     'probes': [('\nhello\n', {'type': 'string'}), ('\n{"a": 1}\n', {'type': 'object'}), (' 42 ', {}), ('true', {}), ('\n[x]\n', {}), ('abc', {})]},
    {'file': 'msrf/rl/calib_batch.py', 'name': 'summarise',
     'probes': [([],), ([{'finish': 'stop', 'ok': True}],), ([{'finish': 'stop', 'ok': False}],), ([{'finish': 'length', 'ok': False}],), ([{'finish': 'stop', 'ok': True}, {'finish': 'length', 'ok': False}, {'finish': 'stop', 'ok': True}],), ([{'finish': 'stop', 'ok': True}, {'finish': 'stop', 'ok': False}],)]},
    {'file': 'msrf/finetune/make_ft_review.py', 'name': 'svg_bars',
     'probes': [([50.0, 75.0], ['a', 'b']), ([0.0], ['x']), ([100.0, 0.0, 25.0], ['a', 'b', 'c'], 300, 100)]},
    {'file': 'msrf/finetune/build_synexec_v2.py', 'name': 'prompt',
     'probes': [({'code': 'def f(x):\n    return x', 'input': '3'},), ({'code': 'x=1', 'input': '[]', 'expected': '1'},), ({'code': ' def f():\n  pass ', 'input': '0'},)]},
]

FINAL_CASES = [
    {'file': REF_ROOT + 'utils/local-model-serving/extreme_quality_tests.py', 'name': '_mcmf_ref',
     'probes': [(2, [(0, 1, 1, 5)], 0, 1), (2, [], 0, 1), (3, [(0, 1, 2, 1), (1, 2, 2, 1), (0, 2, 1, 10)], 0, 2), (4, [(0, 1, 1, 1), (1, 3, 1, 1), (0, 2, 1, 5), (2, 3, 1, 5)], 0, 3), (3, [(0, 1, 1, 2), (1, 2, 1, 2), (0, 2, 1, 9)], 0, 2)]},
    {'file': REF_ROOT + 'utils/codex-qwen/qwen_responses.py', 'name': 'tool_registry',
     'probes': [([],), ([{'type': 'function', 'name': 'a'}],), ([{'type': 'namespace', 'name': 'ns', 'tools': [{'type': 'function', 'name': 'a'}]}],), ([{'type': 'custom', 'name': 'c'}],), ([{'type': 'function', 'name': 'a'}, {'type': 'namespace', 'name': 'n', 'tools': [{'type': 'function', 'name': 'b'}]}],)]},
    {'file': 'msrf/datagen/audit_traces.py', 'name': 'text_of',
     'probes': [([{'content': 'a'}, {'content': 'b'}],), ('hello',), (None,), ([],), ([{'x': 1}],), ('',)]},
    {'file': 'msrf/reports/make_story.py', 'name': 'bar',
     'probes': [('a', 50.0, '50%'), ('b', 0.0, '0%', 'hot'), ('c', 100.0, '100%'), ('d', 33.3, '33%')]},
    {'file': 'msrf/finetune/build_patchreview_v3.py', 'name': 'seqs',
     'probes': [(['a', 'b'], 0), (['a', 'b'], 1), (['a', 'b'], 2), ([], 2), ([1, 2], 1), (['x'], 3)]},
    {'file': 'msrf/finetune/record_experiment.py', 'name': 'compact_runs',
     'probes': [(None,), ({},), ({'s0': {'exact': 1, 'n': 2, 'junk': 9}},), ({'a': {'wins': 1}},), ({'s0': {'p_mcnemar': 0.5, 'accuracy': 0.9}, 's1': {'exact': 4}},)]},
    {'file': 'msrf/finetune/eval_patchreview_witness.py', 'name': 'parse_response',
     'probes': [('PASS', {}), ('FAIL [1, 2]', {}), ('```\nPASS\n```', {}), ('FAIL\n[3]', {}), ('FAIL abc', {}), ('', {})]},
]

CONFIRM27_CASES = [
    {'file': 'msrf/datagen/audit_traces.py', 'name': 'check',
     'probes': [({'n': 1, 'missing_stage': {'s': 0}, 'no_final': 0, 'switch_rate': 0.2, 'mean_chars': 100, 'confirm': 1}, 0.1, 200), ({'n': 0, 'missing_stage': {}, 'no_final': 0, 'switch_rate': 0.0, 'mean_chars': 0, 'confirm': 0}, 0.0, None), ({'n': 2, 'missing_stage': {'s': 1}, 'no_final': 1, 'switch_rate': 0.5, 'mean_chars': 500, 'confirm': 1}, 0.1, 100), ({'n': 2, 'missing_stage': {'s': 0}, 'no_final': 0, 'switch_rate': 0.1, 'mean_chars': 300, 'confirm': 1}, 0.2, 400), ({'n': 2, 'missing_stage': {'s': 0}, 'no_final': 0, 'switch_rate': 0.5, 'mean_chars': 150, 'confirm': 1}, 0.5, 100)]},
    {'file': 'msrf/eval/provenance.py', 'name': 'check_pair',
     'probes': [({'model_id': 'm', 'runner': 'r'}, {'model_id': 'm', 'runner': 'r'}), ({'model_id': 'm'}, {'model_id': 'n'}), (None, {'model_id': 'm'}), ({}, {}), ({'model_id': 'm', 'batch_size': 8}, {'model_id': 'm', 'batch_size': 4})]},
    {'file': 'msrf/rl/rewards.py', 'name': '_options_from_query',
     'probes': [('A) foo\nB) bar',), ('1. no',), ('',), ('C) x\nC) y',), (None,), ('J. last',)]},
    {'file': REF_ROOT + 'utils/local-model-serving/frontier_scan.py', 'name': 'extra_tags',
     'probes': [(['mlx', 'custom', 'qwen4', 'Data_Set:1', 'license:MIT', 'foo', 'foo'],), (None,), ([],), (['base_model:x', 'README', 'en', 'new_tag', 'NEW_TAG'],), (['4-bit', 'bf16', 'abc'],)]},
]

CMP_SWAP = {ast.Eq: [ast.NotEq], ast.NotEq: [ast.Eq], ast.Lt: [ast.LtE], ast.LtE: [ast.Lt],
            ast.Gt: [ast.GtE], ast.GtE: [ast.Gt], ast.In: [ast.NotIn], ast.NotIn: [ast.In]}
BIN_SWAP = {ast.Add: [ast.Sub], ast.Sub: [ast.Add], ast.Mult: [ast.Add, ast.FloorDiv],
            ast.FloorDiv: [ast.Mult], ast.Mod: [ast.FloorDiv]}
ATTR_SWAP = {'lower': 'upper', 'upper': 'lower', 'strip': 'lstrip', 'lstrip': 'strip'}


def extract(path, name):
    src = Path(REPO / path).read_text()
    tree = ast.parse(src)
    for n in tree.body:
        if isinstance(n, ast.FunctionDef) and n.name == name:
            return ast.get_source_segment(src, n) + '\n', src
    raise RuntimeError(f'missing {path}:{name}')


def mutated_children(node):
    if isinstance(node, ast.Compare):
        for i, op in enumerate(node.ops):
            for alt in CMP_SWAP.get(type(op), []):
                new = copy.deepcopy(node); new.ops[i] = alt(); yield new
    if isinstance(node, ast.BinOp):
        for alt in BIN_SWAP.get(type(node.op), []):
            new = copy.deepcopy(node); new.op = alt(); yield new
    if isinstance(node, ast.BoolOp):
        new = copy.deepcopy(node); new.op = ast.Or() if isinstance(node.op, ast.And) else ast.And(); yield new
    if isinstance(node, ast.Constant):
        if isinstance(node.value, bool):
            new = copy.deepcopy(node); new.value = not node.value; yield new
        elif isinstance(node.value, int):
            for delta in (-1, 1):
                new = copy.deepcopy(node); new.value = node.value + delta; yield new
        elif isinstance(node.value, str):
            for alt in (node.value + 'x', node.value.upper(), node.value[::-1], node.value + ' '):
                if alt != node.value:
                    new = copy.deepcopy(node); new.value = alt; yield new
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.Not):
        yield copy.deepcopy(node.operand)
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
        alt = {'min': 'max', 'max': 'min', 'len': 'sum', 'set': 'list'}.get(node.func.id)
        if alt:
            new = copy.deepcopy(node); new.func = ast.Name(id=alt, ctx=ast.Load()); yield new
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
        alt = ATTR_SWAP.get(node.func.attr)
        if alt:
            new = copy.deepcopy(node); new.func.attr = alt; yield new
    if isinstance(node, ast.If):
        new = copy.deepcopy(node); new.test = ast.UnaryOp(op=ast.Not(), operand=new.test); yield new
    for field, value in ast.iter_fields(node):
        if isinstance(value, ast.AST):
            for m in mutated_children(value):
                new = copy.deepcopy(node); setattr(new, field, m); yield new
        elif isinstance(value, list):
            for idx, item in enumerate(value):
                if isinstance(item, ast.AST):
                    for m in mutated_children(item):
                        new = copy.deepcopy(node)
                        lst = getattr(new, field); lst[idx] = m
                        yield new


def safe_transforms(func_tree):
    # local variable renames
    args = {a.arg for a in func_tree.args.args}
    stores = []
    for n in ast.walk(func_tree):
        if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store) and n.id not in args and n.id not in stores:
            stores.append(n.id)
    for old in stores[:2]:
        tree = copy.deepcopy(func_tree)
        for n in ast.walk(tree):
            if isinstance(n, ast.Name) and n.id == old:
                n.id = old + '_v2'
        yield tree
    # materialize return values
    returns = [n for n in ast.walk(func_tree) if isinstance(n, ast.Return) and n.value is not None]
    for ridx, ret in enumerate(returns[:2]):
        tree = copy.deepcopy(func_tree)
        target = [n for n in ast.walk(tree) if isinstance(n, ast.Return) and n.value is not None][ridx]
        var = f'_result_{ridx}'
        assign = ast.Assign(targets=[ast.Name(id=var, ctx=ast.Store())], value=target.value)
        new_ret = ast.Return(value=ast.Name(id=var, ctx=ast.Load()))
        def repl(node):
            for field, value in ast.iter_fields(node):
                if isinstance(value, list):
                    for i, item in enumerate(value):
                        if item is target:
                            value[i:i + 1] = [assign, new_ret]
                            return True
                        if repl(item):
                            return True
            return False
        if repl(tree):
            yield tree
    # reversed equality comparisons (safe for these pure primitives)
    for cmpnode in [n for n in ast.walk(func_tree) if isinstance(n, ast.Compare) and len(n.ops) == 1 and isinstance(n.ops[0], (ast.Eq, ast.NotEq))]:
        tree = copy.deepcopy(func_tree)
        done = False
        for t in [n for n in ast.walk(tree) if isinstance(n, ast.Compare) and len(n.ops) == 1]:
            if not done and type(t.ops[0]) is type(cmpnode.ops[0]) and ast.unparse(t.left) == ast.unparse(cmpnode.left) and ast.unparse(t.comparators[0]) == ast.unparse(cmpnode.comparators[0]):
                t.left, t.comparators[0] = t.comparators[0], t.left
                done = True
        if done:
            yield tree


def eval_on(fn_src, fn_name, probes):
    ns = dict(NS_BASE)
    exec(fn_src, ns)
    fn = ns[fn_name]
    out = []
    for args in probes:
        try:
            _signal.setitimer(_signal.ITIMER_REAL, 0.1)
            r = fn(*args)
            _signal.setitimer(_signal.ITIMER_REAL, 0)
            out.append(('ok', repr(r)))
        except Exception as e:
            _signal.setitimer(_signal.ITIMER_REAL, 0)
            out.append(('exc', type(e).__name__))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', required=True)
    ap.add_argument('--seed', type=int, default=20270104)
    ap.add_argument('--suite', choices=['pilot', 'fresh', 'confirm', 'next', 'final', 'confirm27'], default='pilot')
    ap.add_argument('--max-fail', type=int, default=2)
    ap.add_argument('--max-pass', type=int, default=1)
    args = ap.parse_args()
    out = Path(args.out); out.mkdir(parents=True, exist_ok=True)
    rng = random.Random(args.seed)
    rows = []; stats = []
    cases = {'pilot': CASES, 'fresh': FRESH_CASES, 'confirm': CONFIRM_CASES,
             'next': NEXT_CASES, 'final': FINAL_CASES, 'confirm27': CONFIRM27_CASES}[args.suite]
    for case in cases:
        fn_name = case['name']
        orig_src, file_src = extract(case['file'], fn_name)
        orig_tree = ast.parse(orig_src).body[0]
        base_out = eval_on(orig_src, fn_name, case['probes'])
        if any(t == 'exc' for t, _ in base_out):
            raise RuntimeError(f'{fn_name} raises on probes')
        cands = []; seen = {ast.unparse(orig_tree) + '\n'}
        sources = [('mutation', list(mutated_children(orig_tree))),
                   ('safe', list(safe_transforms(orig_tree)))]
        for origin, trees in sources:
            for tree in trees:
                try:
                    tree = ast.fix_missing_locations(tree)
                    code = ast.unparse(tree) + '\n'
                    if code in seen:
                        continue
                    chk = ast.parse(code).body[0]
                    if getattr(chk, 'name', None) != fn_name:
                        continue
                    seen.add(code)
                    outv = eval_on(code, fn_name, case['probes'])
                except Exception:
                    continue
                if outv == base_out:
                    # A mutation that merely escapes the finite probes is NOT proven
                    # behavior-preserving: never label it PASS. Only safe transform
                    # origin may produce PASS.
                    if origin != 'safe':
                        continue
                    label = 'PASS'
                else:
                    label = 'FAIL'
                witness = None
                if label == 'FAIL':
                    for p, b, m in zip(case['probes'], base_out, outv):
                        if b != m:
                            witness = {'args': list(p), 'expected': b, 'patched': m}
                            break
                    if witness is None:
                        continue
                diff = sum(1 for b, m in zip(base_out, outv) if b != m)
                cands.append({'code': code, 'label': label, 'witness': witness,
                              'origin': origin, 'diff': diff, 'nprobe': len(case['probes'])})
        fails = [c for c in cands if c['label'] == 'FAIL']
        passes = [c for c in cands if c['label'] == 'PASS' and c.get('origin') == 'safe']
        rng.shuffle(fails); fails.sort(key=lambda c: c['diff'] / max(1, c['nprobe']))
        rng.shuffle(passes)
        selected = fails[:args.max_fail] + passes[:args.max_pass]
        for c in selected:
            i = len(rows)
            rows.append({
                'id': f'real_{fn_name}_{i:02d}', 'function': fn_name,
                'file': case['file'], 'expected': c['label'],
                'prompt': (
                    'Review this proposed patch to a repository Python function.\n'
                    f'Function: {fn_name} from {case["file"]}\n'
                    'Decide whether the patched function behaves identically to the original '
                    'on the hidden regression probes for this repository function '
                    '(an exception counts as a difference). Reply exactly PASS or FAIL.\n\n'
                    f'Original:\n```python\n{orig_src.strip()}\n```\n\n'
                    f'Patched:\n```python\n{c["code"].strip()}\n```\n'
                ),
                'original': orig_src, 'patched': c['code'], 'witness': c['witness'],
                'probes': [repr(p) for p in case['probes']],
                'file_sha256': hashlib.sha256(file_src.encode()).hexdigest(),
            })
        stats.append({'function': fn_name, 'file': case['file'], 'n': len(selected),
                      'FAIL': sum(1 for c in selected if c['label'] == 'FAIL'),
                      'PASS': sum(1 for c in selected if c['label'] == 'PASS')})
        print(stats[-1])
    # freeze now; label balance stats
    out_path = out / 'sealed.jsonl'
    out_path.write_text('\n'.join(json.dumps(r) for r in rows) + '\n')
    meta = {'name': f'RealRepo PatchReview {args.suite}', 'seed': args.seed, 'n': len(rows),
            'labels': {k: sum(1 for r in rows if r['expected'] == k) for k in ('FAIL', 'PASS')},
            'functions': sorted(set(r['function'] for r in rows)),
            'sha256': hashlib.sha256(out_path.read_bytes()).hexdigest(),
            'stats': stats,
            'oracle': 'execute original vs patched on hidden repository probe suite'}
    (out / 'meta.json').write_text(json.dumps(meta, indent=1) + '\n')
    print('wrote', len(rows), meta['labels'])


if __name__ == '__main__':
    main()
