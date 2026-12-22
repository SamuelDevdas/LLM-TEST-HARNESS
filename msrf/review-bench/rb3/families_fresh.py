"""Fresh unseen-family replication set (new mechanisms, disjoint from families_hard/sealed)."""

FAMILIES = [
    {
        "id": "concurrency_sharded_counter",
        "domain": "concurrency",
        "single_arg": True,
        "policy": ("Process ops in order: ['inc', shard] adds 1 to that shard's PENDING "
                   "count; ['flush'] commits all pending counts into committed and resets "
                   "pending. Only committed counts count toward the total. Return True iff "
                   "committed total == target (probe is [ops, target])."),
        "probes": [
            [[["inc", "a"], ["flush"]], 1],
            [[["inc", "a"]], 1],
            [[["inc", "a"], ["inc", "b"], ["flush"], ["inc", "a"]], 2],
            [[["flush"]], 0],
            [[["inc", "a"], ["inc", "a"], ["flush"]], 2],
            [[["inc", "b"]], 0],
        ],
        "variants": [
            {"fn": "matches", "code": (
                "def matches(p):\n"
                "    ops, target = p\n"
                "    total = 0\n"
                "    for o in ops:\n"
                "        if o[0] == 'inc': total += 1\n"
                "    return total == target\n")},
            {"fn": "matches", "code": (
                "def matches(p):\n"
                "    ops, target = p\n"
                "    committed = 0; pending = {}\n"
                "    for o in ops:\n"
                "        if o[0] == 'inc': pending[o[1]] = pending.get(o[1], 0) + 1\n"
                "        else: committed = 0\n"
                "    return committed == target\n")},
            {"fn": "matches", "code": (
                "def matches(p):\n"
                "    ops, target = p\n"
                "    committed = 0; pending = {}\n"
                "    for o in ops:\n"
                "        if o[0] == 'inc': pending[o[1]] = pending.get(o[1], 0) + 1\n"
                "        else:\n"
                "            committed += sum(pending.values()); pending = {}\n"
                "    return committed == target\n")},
        ],
    },
    {
        "id": "distributed_raft_vote",
        "domain": "distributed_state",
        "single_arg": True,
        "policy": ("Probe is [cand_term, current_term, voted_for, candidate_id]. Grant a "
                   "vote iff cand_term > current_term OR (cand_term == current_term AND "
                   "(voted_for is None OR voted_for == candidate_id)). Return True iff "
                   "vote granted."),
        "probes": [
            [2, 2, None, "A"], [1, 2, None, "A"], [2, 2, "B", "A"],
            [2, 2, "A", "A"], [3, 2, "A", "B"], [2, 3, None, "A"],
        ],
        "variants": [
            {"fn": "grant", "code": (
                "def grant(p):\n"
                "    ct, cur, vf, cid = p\n"
                "    return vf is None or vf == cid\n")},
            {"fn": "grant", "code": (
                "def grant(p):\n"
                "    ct, cur, vf, cid = p\n"
                "    return ct > cur\n")},
            {"fn": "grant", "code": (
                "def grant(p):\n"
                "    ct, cur, vf, cid = p\n"
                "    return ct > cur or (ct == cur and (vf is None or vf == cid))\n")},
        ],
    },
    {
        "id": "crash_recovery_outbox",
        "domain": "crash_recovery",
        "single_arg": True,
        "policy": ("Process ops ['add',id] | ['ack',id] | ['crash']. add succeeds iff id "
                   "was never seen (not pending and not acked); ack succeeds iff id is "
                   "pending (then moves to acked); crash keeps pending, succeeds iff at "
                   "least one item is pending. Return True iff the FINAL op succeeded."),
        "probes": [
            [["add", "x"], ["ack", "x"], ["ack", "x"]],
            [["add", "x"], ["ack", "x"], ["add", "x"]],
            [["add", "a"], ["add", "a"]],
            [["add", "a"], ["ack", "a"], ["crash"]],
            [["add", "a"], ["crash"]],
            [["ack", "z"]],
        ],
        "variants": [
            {"fn": "last_ok", "code": (
                "def last_ok(ops):\n"
                "    pending = set(); acked = set(); ok = True\n"
                "    for o in ops:\n"
                "        op = o[0]; i = o[1] if len(o) > 1 else None\n"
                "        if op == 'add':\n"
                "            ok = i not in pending\n"
                "            if ok: pending.add(i)\n"
                "        elif op == 'ack':\n"
                "            ok = i in pending\n"
                "            if ok: pending.remove(i); acked.add(i)\n"
                "        else: ok = len(pending) > 0\n"
                "    return ok\n")},
            {"fn": "last_ok", "code": (
                "def last_ok(ops):\n"
                "    pending = set(); acked = set(); ok = True\n"
                "    for o in ops:\n"
                "        op = o[0]; i = o[1] if len(o) > 1 else None\n"
                "        if op == 'add':\n"
                "            ok = i not in pending and i not in acked\n"
                "            if ok: pending.add(i)\n"
                "        elif op == 'ack':\n"
                "            ok = True\n"
                "            if i in pending: pending.remove(i); acked.add(i)\n"
                "        else:\n"
                "            pending = set(); ok = True\n"
                "    return ok\n")},
            {"fn": "last_ok", "code": (
                "def last_ok(ops):\n"
                "    pending = set(); acked = set(); ok = True\n"
                "    for o in ops:\n"
                "        op = o[0]; i = o[1] if len(o) > 1 else None\n"
                "        if op == 'add':\n"
                "            ok = i not in pending and i not in acked\n"
                "            if ok: pending.add(i)\n"
                "        elif op == 'ack':\n"
                "            ok = i in pending\n"
                "            if ok: pending.remove(i); acked.add(i)\n"
                "        else: ok = len(pending) > 0\n"
                "    return ok\n")},
        ],
    },
    {
        "id": "parsing_percent_path",
        "domain": "parsing_and_bounds",
        "single_arg": True,
        "policy": ("Probe is a path string. Percent-decode it once (only valid %HH escapes "
                   "allowed; invalid escape fails). Path is accepted iff it starts with "
                   "'/data/' and no decoded segment equals '..'. Return True iff accepted."),
        "probes": [
            "/data/file", "/data/a%2fb", "/data/../x",
            "/data/x%2e%2e/y", "/data/%2e%2e/y", "/data/bad%zz",
        ],
        "variants": [
            {"fn": "accept", "code": (
                "import re, urllib.parse\n"
                "def accept(s):\n"
                "    if not s.startswith('/data/'): return False\n"
                "    if '%' in s: return False\n"
                "    return '..' not in s.split('/')\n")},
            {"fn": "accept", "code": (
                "import re, urllib.parse\n"
                "def accept(s):\n"
                "    if not s.startswith('/data/'): return False\n"
                "    if re.search(r'%(?![0-9A-Fa-f]{2})', s): return False\n"
                "    return True\n")},
            {"fn": "accept", "code": (
                "import re, urllib.parse\n"
                "def accept(s):\n"
                "    if not s.startswith('/data/'): return False\n"
                "    if re.search(r'%(?![0-9A-Fa-f]{2})', s): return False\n"
                "    d = urllib.parse.unquote(s)\n"
                "    return '..' not in d.split('/')\n")},
        ],
    },
]
