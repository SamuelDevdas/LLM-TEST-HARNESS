#!/usr/bin/env python3
"""PatchReview pilot: executable-oracle code-review tasks on private authored functions.

Each task shows a function's contract and a proposed patch. Label PASS iff the patched
function returns the same output as the original on the ENTIRE finite valid-input domain
(exception counts as different). Mutants are generated from AST edits and kept only after
exact domain evaluation (so labels are executable, not judged).

usage: python build_patchreview.py --out /tmp/pi/patchreview-pilot --seed 20261229
"""
import argparse
import ast
import copy
import json
import random
import re
from pathlib import Path


# ---- private base functions with finite, documented valid-input domains ----

FUNCTIONS = [
    {
        'name': 'clamp_rate',
        'contract': 'clamp_rate(x) takes an integer percentage x (valid: int 0..100) and returns x clamped to 0..100.',
        'domain_desc': 'integer x in 0..100',
        'domain': [(x,) for x in range(0, 101)],
        'source': 'def clamp_rate(x):\n    return max(0, min(100, x))\n',
    },
    {
        'name': 'is_retryable',
        'contract': 'is_retryable(status, attempts) is True only for status "timeout" or "error" with attempts < 3, else False.',
        'domain_desc': 'status in {"ok","timeout","error","cancelled"}, attempts int 0..4',
        'domain': [(s, a) for s in ('ok', 'timeout', 'error', 'cancelled') for a in range(0, 5)],
        'source': 'def is_retryable(status, attempts):\n    return status in ("timeout", "error") and attempts < 3\n',
    },
    {
        'name': 'chunk_count',
        'contract': 'chunk_count(total, per_page) returns the number of pages needed to cover total items (ceiling division); total is int 0..20 and per_page is int 1..5.',
        'domain_desc': 'total int 0..20, per_page int 1..5',
        'domain': [(t, p) for t in range(0, 21) for p in range(1, 6)],
        'source': 'def chunk_count(total, per_page):\n    return (total + per_page - 1) // per_page\n',
    },
    {
        'name': 'dedupe_keep_order',
        'contract': 'dedupe_keep_order(items) returns a new list with duplicates removed, preserving first occurrence order; items is a list of length 0..3 of ints in 0..2.',
        'domain_desc': 'list of ints in {0,1,2}, length 0..3',
        'domain': [([],)] + [([a],) for a in range(3)] + [([a, b],) for a in range(3) for b in range(3)]
                  + [([a, b, c],) for a in range(3) for b in range(3) for c in range(3)],
        'source': 'def dedupe_keep_order(items):\n    seen = set()\n    out = []\n    for item in items:\n        if item not in seen:\n            seen.add(item)\n            out.append(item)\n    return out\n',
        'one_arg': True,
    },
    {
        'name': 'normalize_flag',
        'contract': 'normalize_flag(text) strips whitespace and lowercases text, returning True iff the result is exactly "y" or "yes"; text is a string of length 1..3 over characters "y","n"," ".',
        'domain_desc': 'string of length 1..3 over {"y","n"," "}',
        'domain': [(''.join(p),) for n in range(1, 4) for p in __import__('itertools').product('yn ', repeat=n)],
        'source': 'def normalize_flag(text):\n    return text.strip().lower() in ("y", "yes")\n',
    },
    {
        'name': 'sum_even',
        'contract': 'sum_even(values) returns the sum of the even integers in values; values is a list of length 0..3 of ints in 0..3.',
        'domain_desc': 'list of ints in {0,1,2,3}, length 0..3',
        'domain': [([],)] + [([a],) for a in range(4)] + [([a, b],) for a in range(4) for b in range(4)]
                  + [([a, b, c],) for a in range(4) for b in range(4) for c in range(4)],
        'source': 'def sum_even(values):\n    return sum(v for v in values if v % 2 == 0)\n',
        'one_arg': True,
    },
    {
        'name': 'retry_delay',
        'contract': 'retry_delay(attempt) returns exponential backoff min(30, 2**attempt); attempt is int 0..6.',
        'domain_desc': 'integer attempt in 0..6',
        'domain': [(a,) for a in range(0, 7)],
        'source': 'def retry_delay(attempt):\n    return min(30, 2 ** attempt)\n',
    },
    {
        'name': 'parse_port',
        'contract': 'parse_port(text) strips text, parses an integer port, and returns it only if 0 < port < 65536, else None; text is one of a fixed set of test strings.',
        'domain_desc': 'text in {"80","443","0","65535","65536","-1","abc"," 80 "}',
        'domain': [(s,) for s in ('80', '443', '0', '65535', '65536', '-1', 'abc', ' 80 ')],
        'source': 'def parse_port(text):\n    try:\n        port = int(text.strip())\n    except ValueError:\n        return None\n    return port if 0 < port < 65536 else None\n',
    },
    {
        'name': 'ledger_total',
        'contract': 'ledger_total(entries) returns the sum of integer entries; entries is a list of length 0..2 of ints in -2..2.',
        'domain_desc': 'list of ints in {-2,-1,0,1,2}, length 0..2',
        'domain': [([],)] + [([a],) for a in range(-2, 3)] + [([a, b],) for a in range(-2, 3) for b in range(-2, 3)],
        'source': 'def ledger_total(entries):\n    total = 0\n    for entry in entries:\n        total += entry\n    return total\n',
        'one_arg': True,
    },
    {
        'name': 'allowed',
        'contract': 'allowed(role, action) is True iff action is "read", or role is "admin", or (role is "editor" and action is "write"); roles are admin/editor/guest, actions are read/write/delete.',
        'domain_desc': 'role in {"admin","editor","guest"}, action in {"read","write","delete"}',
        'domain': [(r, a) for r in ('admin', 'editor', 'guest') for a in ('read', 'write', 'delete')],
        'source': 'def allowed(role, action):\n    return action == "read" or role == "admin" or (role == "editor" and action == "write")\n',
    },
    {
        'name': 'page_offset',
        'contract': 'page_offset(page, size) returns the zero-based start offset for a page (page 0..4), clamped at 0, using zero-based page numbers: page * size; size is int 1..4.',
        'domain_desc': 'page int 0..4, size int 1..4',
        'domain': [(p, s) for p in range(0, 5) for s in range(1, 5)],
        'source': 'def page_offset(page, size):\n    return max(0, page) * size\n',
    },
    {
        'name': 'next_index',
        'contract': 'next_index(current, size) returns (current + 1) % size; current is int 0..4, size is int 1..4.',
        'domain_desc': 'current int 0..4, size int 1..4',
        'domain': [(c, s) for c in range(0, 5) for s in range(1, 5)],
        'source': 'def next_index(current, size):\n    return (current + 1) % size\n',
    },
    {
        'name': 'safe_floor_div',
        'contract': 'safe_floor_div(a, b) returns a // b for integers a in -2..2 and b in -2..2 with b != 0.',
        'domain_desc': 'a int -2..2, b int -2..2, b != 0',
        'domain': [(a, b) for a in range(-2, 3) for b in range(-2, 3) if b != 0],
        'source': 'def safe_floor_div(a, b):\n    return a // b\n',
    },
    {
        'name': 'escape_xml',
        'contract': 'escape_xml(text) replaces & with &amp; first, then < with &lt;; text is a string of length 0..2 over characters "&","<","a".',
        'domain_desc': 'string of length 0..2 over {"&","<","a"}',
        'domain': [(''.join(p),) for n in range(0, 3) for p in __import__('itertools').product('&<a', repeat=n)],
        'source': 'def escape_xml(text):\n    return text.replace("&", "&amp;").replace("<", "&lt;")\n',
    },
    {
        'name': 'parse_bool',
        'contract': 'parse_bool(text) strips and lowercases text, returning True iff the result is "true", "1", or "yes"; text is in a fixed set of strings.',
        'domain_desc': 'text in {"true","TRUE","1","false","0","yes",""}',
        'domain': [(s,) for s in ('true', 'TRUE', '1', 'false', '0', 'yes', '')],
        'source': 'def parse_bool(text):\n    return text.strip().lower() in ("true", "1", "yes")\n',
    },
    {
        'name': 'clamp_score',
        'contract': 'clamp_score(score, max_score) returns min(score, max_score); score is int -2..6 and max_score is int 1..5.',
        'domain_desc': 'score int -2..6, max_score int 1..5',
        'domain': [(s, m) for s in range(-2, 7) for m in range(1, 6)],
        'source': 'def clamp_score(score, max_score):\n    return min(score, max_score)\n',
    },
    {
        'name': 'discount_price',
        'contract': 'discount_price(price, member) subtracts 2 from price iff member is True and price >= 10; price is int 0..20.',
        'domain_desc': 'price int 0..20, member bool',
        'domain': [(p, m) for p in range(0, 21) for m in (False, True)],
        'source': 'def discount_price(price, member):\n    return price - 2 if member and price >= 10 else price\n',
    },
    {
        'name': 'valid_username',
        'contract': 'valid_username(name) is True iff name is non-empty, does not start with "_", and every character is alphanumeric; name is a string of length 1..3 over "a","b","_".',
        'domain_desc': 'string of length 1..3 over {"a","b","_"}',
        'domain': [(''.join(p),) for n in range(1, 4) for p in __import__('itertools').product('ab_', repeat=n)],
        'source': 'def valid_username(name):\n    return len(name) > 0 and name[0] != "_" and all(c.isalnum() for c in name)\n',
        'one_arg': True,
    },
    {
        'name': 'rotate_left',
        'contract': 'rotate_left(items) moves the first element of a list to the end, preserving order; items is a list of length 0..3 of ints in 0..2.',
        'domain_desc': 'list of ints in {0,1,2}, length 0..3',
        'domain': [([],)] + [([a],) for a in range(3)] + [([a, b],) for a in range(3) for b in range(3)]
                  + [([a, b, c],) for a in range(3) for b in range(3) for c in range(3)],
        'source': 'def rotate_left(items):\n    return items[1:] + items[:1]\n',
        'one_arg': True,
    },
    {
        'name': 'count_true',
        'contract': 'count_true(flags) returns the number of True values in flags; flags is a list of length 0..3 of booleans.',
        'domain_desc': 'list of bools, length 0..3',
        'domain': [([],)] + [([a],) for a in (False, True)]
                  + [([a, b],) for a in (False, True) for b in (False, True)]
                  + [([a, b, c],) for a in (False, True) for b in (False, True) for c in (False, True)],
        'source': 'def count_true(flags):\n    return sum(1 for f in flags if f)\n',
        'one_arg': True,
    },
    {
        'name': 'next_state',
        'contract': 'next_state(state, event): start moves idle to running (other states unchanged); finish moves running to done (other states unchanged); reset always returns idle; other events leave state unchanged. States are idle/running/done; events are start/finish/reset.',
        'domain_desc': 'state in {"idle","running","done"}, event in {"start","finish","reset"}',
        'domain': [(s, e) for s in ('idle', 'running', 'done') for e in ('start', 'finish', 'reset')],
        'source': 'def next_state(state, event):\n    if event == "start":\n        return "running" if state == "idle" else state\n    if event == "finish":\n        return "done" if state == "running" else state\n    if event == "reset":\n        return "idle"\n    return state\n',
    },
    {
        'name': 'format_bytes',
        'contract': 'format_bytes(n) returns str(n) followed by " B"; n is int 0..4.',
        'domain_desc': 'integer n in 0..4',
        'domain': [(n,) for n in range(0, 5)],
        'source': 'def format_bytes(n):\n    return str(n) + " B"\n',
    },
    {
        'name': 'even_window',
        'contract': 'even_window(start, length) is True iff start + length is even; start is int 0..4 and length is int 1..4.',
        'domain_desc': 'start int 0..4, length int 1..4',
        'domain': [(s, l) for s in range(0, 5) for l in range(1, 5)],
        'source': 'def even_window(start, length):\n    return (start + length) % 2 == 0\n',
    },
    {
        'name': 'valid_sku',
        'contract': 'valid_sku(code) is True iff code starts with "SKU-", has length 6, and the last two characters are digits; code is one of a fixed set of test strings.',
        'domain_desc': 'code in a fixed set of 9 strings (e.g. "SKU-12", "sku-12", "SKU-1", "SKU-123")',
        'domain': [(s,) for s in ('SKU-12', 'SKU-42', 'SKU-1', 'SKU-123', 'sku-12', 'SKU-', 'AB-12', 'SKU-AB', 'SKU_12')],
        'source': 'def valid_sku(code):\n    return code.startswith("SKU-") and len(code) == 6 and code[4:].isdigit()\n',
    },
]


# ---- AST mutation generation (private authored code; no model code executed) ----

CMP_SWAP = {ast.Eq: [ast.NotEq], ast.NotEq: [ast.Eq], ast.Lt: [ast.LtE], ast.LtE: [ast.Lt],
            ast.Gt: [ast.GtE], ast.GtE: [ast.Gt], ast.In: [ast.NotIn], ast.NotIn: [ast.In]}
BIN_SWAP = {ast.Add: [ast.Sub], ast.Sub: [ast.Add], ast.Mult: [ast.Add, ast.FloorDiv],
            ast.FloorDiv: [ast.Mult], ast.Mod: [ast.FloorDiv]}


def mutated_children(node):
    """Yield (mutated_node) copies with one AST change somewhere below node."""
    if isinstance(node, ast.Compare):
        for i, op in enumerate(node.ops):
            for alt in CMP_SWAP.get(type(op), []):
                new = copy.deepcopy(node)
                new.ops[i] = alt()
                yield new
    if isinstance(node, ast.BinOp):
        for alt in BIN_SWAP.get(type(node.op), []):
            new = copy.deepcopy(node)
            new.op = alt()
            yield new
    if isinstance(node, ast.AugAssign):
        for alt in BIN_SWAP.get(type(node.op), []):
            new = copy.deepcopy(node)
            new.op = alt()
            yield new
    if isinstance(node, ast.BoolOp):
        new = copy.deepcopy(node)
        new.op = ast.Or() if isinstance(node.op, ast.And) else ast.And()
        yield new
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
        yield copy.deepcopy(node.operand)  # remove not
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
        swaps = {'min': 'max', 'max': 'min', 'len': 'sum', 'set': 'list'}
        alt = swaps.get(node.func.id)
        if alt:
            new = copy.deepcopy(node); new.func = ast.Name(id=alt, ctx=ast.Load()); yield new
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
        swaps = {'lower': 'upper', 'upper': 'lower', 'strip': 'lstrip', 'lstrip': 'strip'}
        alt = swaps.get(node.func.attr)
        if alt:
            new = copy.deepcopy(node); new.func.attr = alt; yield new
    if isinstance(node, ast.If):
        new = copy.deepcopy(node)
        new.test = ast.UnaryOp(op=ast.Not(), operand=new.test)
        yield new
    # recurse into child fields
    for field, value in ast.iter_fields(node):
        if isinstance(value, ast.AST):
            for m in mutated_children(value):
                new = copy.deepcopy(node)
                setattr(new, field, m)
                yield new
        elif isinstance(value, list):
            for idx, item in enumerate(value):
                if isinstance(item, ast.AST):
                    for m in mutated_children(item):
                        new = copy.deepcopy(node)
                        lst = getattr(new, field)
                        lst[idx] = m
                        yield new


def rename_local(func_tree):
    """Yield behavior-preserving variants with one local variable renamed."""
    args = {a.arg for a in func_tree.args.args}
    stores = []
    for n in ast.walk(func_tree):
        if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store) and n.id not in args and n.id not in stores:
            stores.append(n.id)
    for old in stores[:2]:
        new_name = old + '_v2'
        tree = copy.deepcopy(func_tree)
        for n in ast.walk(tree):
            if isinstance(n, ast.Name) and n.id == old:
                n.id = new_name
        yield tree


def domain_eval(func_src, fn_name, domain, one_arg, timeout=None):
    ns = {}
    exec(func_src, ns)
    fn = ns[fn_name]
    out = []
    for args in domain:
        try:
            r = fn(args[0]) if one_arg else fn(*args)
            out.append(('ok', repr(r)))
        except Exception as e:
            out.append(('exc', type(e).__name__))
    return out


def safe_transforms(func_tree):
    """Generate plausible behavior-preserving-looking edits; each is kept only if the
    complete finite-domain oracle confirms equality."""
    returns = [n for n in ast.walk(func_tree) if isinstance(n, ast.Return) and n.value is not None]
    # 1) materialize each return into a result variable
    for ridx, ret in enumerate(returns[:2]):
        tree = copy.deepcopy(func_tree)
        target = [n for n in ast.walk(tree) if isinstance(n, ast.Return) and n.value is not None][ridx]
        var = f'_result_{ridx}'
        assign = ast.Assign(targets=[ast.Name(id=var, ctx=ast.Store())], value=target.value)
        new_ret = ast.Return(value=ast.Name(id=var, ctx=ast.Load()))
        # replace Return statement inside its enclosing body list
        def repl(node):
            for field, value in ast.iter_fields(node):
                if isinstance(value, list):
                    for i, item in enumerate(value):
                        if item is target:
                            value[i:i + 1] = [assign, new_ret]
                            return True
                        if repl(item):
                            return True
                elif isinstance(value, ast.AST):
                    if value is target:
                        return False
                    if repl(value):
                        return True
            return False
        if repl(tree):
            yield tree
    # 2) wrap return expr in not-not / bool
    for kind in ('bool', 'notnot'):
        tree = copy.deepcopy(func_tree)
        rets = [n for n in ast.walk(tree) if isinstance(n, ast.Return) and n.value is not None]
        if rets:
            r = rets[0]
            if kind == 'bool':
                r.value = ast.Call(func=ast.Name(id='bool', ctx=ast.Load()), args=[r.value], keywords=[])
            else:
                r.value = ast.UnaryOp(op=ast.Not(), operand=ast.UnaryOp(op=ast.Not(), operand=r.value))
            yield tree
    # 3) equivalent reversed comparisons
    for cmpnode in [n for n in ast.walk(func_tree) if isinstance(n, ast.Compare) and len(n.ops) == 1]:
        tree = copy.deepcopy(func_tree)
        targets = [n for n in ast.walk(tree) if isinstance(n, ast.Compare) and len(n.ops) == 1]
        # locate same-ish node by comparison operators/order index
        for t in targets:
            if type(t.ops[0]) is type(cmpnode.ops[0]) and ast.unparse(t.left) == ast.unparse(cmpnode.left) and ast.unparse(t.comparators[0]) == ast.unparse(cmpnode.comparators[0]):
                swap = {ast.Lt: ast.Gt, ast.Gt: ast.Lt, ast.LtE: ast.GtE, ast.GtE: ast.LtE,
                        ast.Eq: ast.Eq, ast.NotEq: ast.NotEq}.get(type(t.ops[0]))
                if swap is not None:
                    t.left, t.comparators[0] = t.comparators[0], t.left
                    t.ops = [swap()]
                break
        yield tree
    # 4) equivalent integer-boundary shifts (e.g. x < 3 -> x <= 2)
    for cmpnode in [n for n in ast.walk(func_tree) if isinstance(n, ast.Compare) and len(n.ops) == 1]:
        op = type(cmpnode.ops[0])
        rhs = cmpnode.comparators[0]
        if isinstance(rhs, ast.Constant) and isinstance(rhs.value, int) and not isinstance(rhs.value, bool):
            pair = {ast.Lt: (ast.LtE, -1), ast.LtE: (ast.Lt, 1),
                    ast.Gt: (ast.GtE, 1), ast.GtE: (ast.Gt, -1)}.get(op)
            if pair:
                tree = copy.deepcopy(func_tree)
                for t in [n for n in ast.walk(tree) if isinstance(n, ast.Compare) and len(n.ops) == 1]:
                    if type(t.ops[0]) is op and ast.unparse(t.left) == ast.unparse(cmpnode.left) and ast.unparse(t.comparators[0]) == ast.unparse(cmpnode.comparators[0]):
                        t.ops = [pair[0]()]; t.comparators = [ast.Constant(value=rhs.value + pair[1])]
                        break
                yield tree


def build_function(fn_spec, rng):
    src = fn_spec['source']
    fn_name = fn_spec['name']
    one_arg = fn_spec.get('one_arg', False)
    orig_tree = ast.parse(src).body[0]
    orig_src = ast.unparse(orig_tree) + '\n'
    base_out = domain_eval(orig_src, fn_name, fn_spec['domain'], one_arg)
    if any(tag == 'exc' for tag, _ in base_out):
        raise RuntimeError(f'original {fn_name} raises on its domain')
    candidates = []
    all_trees = list(mutated_children(orig_tree)) + list(safe_transforms(orig_tree))
    for tree in all_trees:
        try:
            code = ast.unparse(tree) + '\n'
            # only keep functions still named fn_name; mutations may not change def
            check = ast.parse(code).body[0]
            if getattr(check, 'name', None) != fn_name:
                continue
            out = domain_eval(code, fn_name, fn_spec['domain'], one_arg)
        except Exception:
            continue
        label = 'PASS' if out == base_out else 'FAIL'
        witness = None
        diff_count = sum(1 for b, m in zip(base_out, out) if b != m)
        if label == 'FAIL':
            for args, b, m in zip(fn_spec['domain'], base_out, out):
                if b != m:
                    witness = {'input': repr(args[0] if one_arg else list(args)),
                               'expected': b, 'patched': m}
                    break
        # drop docstring-only PASS edits; keep materialized-return refactors as legitimate PASSes
        if label == 'PASS' and "'reviewed'" in code:
            continue
        candidates.append({'code': code, 'label': label, 'witness': witness,
                           'diff_count': diff_count, 'domain_n': len(base_out)})
    for tree in rename_local(orig_tree):
        code = ast.unparse(tree) + '\n'
        try:
            out = domain_eval(code, fn_name, fn_spec['domain'], one_arg)
        except Exception:
            continue
        if out == base_out:
            candidates.append({'code': code, 'label': 'PASS', 'witness': None})
    # dedupe, drop exact original
    seen = {orig_src}
    uniq = []
    for c in candidates:
        if c['code'] in seen:
            continue
        seen.add(c['code']); uniq.append(c)
    fails = [c for c in uniq if c['label'] == 'FAIL']
    passes = [c for c in uniq if c['label'] == 'PASS']
    # subtle FAILs first (rare witness), keep some diversity; up to 5 each
    rng.shuffle(fails); fails.sort(key=lambda c: c['diff_count'] / max(1, c['domain_n']))
    rng.shuffle(passes)
    n_pass = min(len(passes), 6)
    n_fail = min(len(fails), 6, max(2, n_pass) if n_pass else 3)
    chosen = fails[:n_fail] + passes[:n_pass]
    rng.shuffle(chosen)
    rows = []
    for i, c in enumerate(chosen):
        rows.append({
            'id': f'pr_{fn_name}_{i:02d}',
            'function': fn_name,
            'family': fn_name,
            'prompt': (
                'Review this proposed patch to a small Python function.\n'
                f"Contract: {fn_spec['contract']}\n"
                f"Valid inputs: {fn_spec['domain_desc']}\n"
                'Decide whether the patched function returns the same result as the original '
                'on EVERY valid input (an exception counts as a different result). '
                'Reply with exactly PASS or FAIL.\n\n'
                f'Original:\n```python\n{orig_src.strip()}\n```\n\n'
                f'Patched:\n```python\n{c["code"].strip()}\n```\n'
            ),
            'expected': c['label'],
            'original': orig_src,
            'patched': c['code'],
            'witness': c['witness'],
        })
    return rows, {'name': fn_name, 'n': len(rows), 'fails': len(fails), 'passes': len(passes),
                  'selected': len(chosen)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', required=True)
    ap.add_argument('--seed', type=int, default=20261229)
    args = ap.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    rng = random.Random(args.seed)
    all_rows = []
    stats = []
    for spec in FUNCTIONS:
        rows, st = build_function(spec, rng)
        all_rows.extend(rows)
        stats.append(st)
        print(st)
    # function-disjoint split (pre-registered by name lists)
    sealed_fns = ['is_retryable', 'normalize_flag', 'parse_port', 'allowed', 'escape_xml',
                  'next_state', 'valid_sku', 'discount_price', 'even_window', 'parse_bool']
    valid_fns = ['clamp_rate', 'chunk_count', 'dedupe_keep_order', 'format_bytes', 'rotate_left']
    train_fns = ['sum_even', 'retry_delay', 'ledger_total', 'page_offset', 'next_index',
                 'safe_floor_div', 'clamp_score', 'count_true', 'valid_username']
    splits = {'train': [r for r in all_rows if r['function'] in train_fns],
              'valid': [r for r in all_rows if r['function'] in valid_fns],
              'sealed': [r for r in all_rows if r['function'] in sealed_fns]}
    assert set(train_fns).isdisjoint(sealed_fns) and set(valid_fns).isdisjoint(sealed_fns) and set(train_fns).isdisjoint(valid_fns)
    for name, rows in splits.items():
        (out / f'{name}.jsonl').write_text('\n'.join(json.dumps(r) for r in rows) + ('\n' if rows else ''))
    (out / 'split_meta.json').write_text(json.dumps({
        'name': 'PatchReview v2', 'seed': args.seed,
        'note': 'harder/balanced authored functions; function-disjoint splits; exact finite-domain oracle',
        'train_fns': sorted(train_fns), 'valid_fns': sorted(valid_fns), 'sealed_fns': sorted(sealed_fns),
        'counts': {k: {'n': len(v), 'FAIL': sum(1 for r in v if r['expected'] == 'FAIL'),
                       'PASS': sum(1 for r in v if r['expected'] == 'PASS')} for k, v in splits.items()},
        'functions': stats}, indent=1) + '\n')
    print('splits', {k: len(v) for k, v in splits.items()}, 'sealed labels',
          {lab: sum(1 for r in splits['sealed'] if r['expected'] == lab) for lab in ('FAIL', 'PASS')})
    print('wrote', len(all_rows), 'tasks')


if __name__ == '__main__':
    main()
