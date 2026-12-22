"""Hardened RB3 dev families (multi-step state/ordering). Dev/authoring only."""

FAMILIES = [
    {
        "id": "concurrency_lock_manager",
        "single_arg": True,
        "domain": "concurrency",
        "policy": ("Process ops sequentially; op is ['acq'|'rel', thread, lock]. Locks are "
                   "globally exclusive. Acquire succeeds only if the lock is free and the "
                   "thread holds no lock >= lock (ascending order). Release succeeds only "
                   "if the thread holds that lock. Return True iff the FINAL op succeeded."),
        "probes": [
            [["acq", 1, 2], ["acq", 1, 3], ["acq", 2, 1]],
            [["acq", 1, 3], ["acq", 1, 2]],
            [["acq", 1, 2], ["acq", 2, 3], ["acq", 1, 4]],
            [["acq", 1, 2], ["rel", 2, 2]],
            [["acq", 1, 2], ["acq", 2, 2], ["rel", 1, 2], ["acq", 2, 2]],
            [["acq", 1, 5], ["rel", 1, 5], ["acq", 1, 1]],
        ],
        "variants": [
            {"fn": "final_ok", "code": (
                "def final_ok(ops):\n"
                "    held = {}\n"
                "    ok = True\n"
                "    for op, t, lk in ops:\n"
                "        hs = held.setdefault(t, set())\n"
                "        owner = any(lk in v for v in held.values())\n"
                "        if op == 'acq':\n"
                "            ok = not owner\n"
                "            if ok: hs.add(lk)\n"
                "        else:\n"
                "            ok = lk in hs\n"
                "            if ok: hs.remove(lk)\n"
                "    return ok\n")},
            {"fn": "final_ok", "code": (
                "def final_ok(ops):\n"
                "    held = {}\n"
                "    ok = True\n"
                "    for op, t, lk in ops:\n"
                "        hs = held.setdefault(t, set())\n"
                "        owner = any(lk in v for v in held.values())\n"
                "        if op == 'acq':\n"
                "            ok = (not owner) and all(lk > h for h in hs)\n"
                "            if ok: hs.add(lk)\n"
                "        else:\n"
                "            ok = False\n"
                "            for v in held.values():\n"
                "                if lk in v:\n"
                "                    v.remove(lk); ok = True\n"
                "    return ok\n")},
            {"fn": "final_ok", "code": (
                "def final_ok(ops):\n"
                "    held = {}\n"
                "    ok = True\n"
                "    for op, t, lk in ops:\n"
                "        hs = held.setdefault(t, set())\n"
                "        owner = any(lk in v for v in held.values())\n"
                "        if op == 'acq':\n"
                "            ok = (not owner) and all(lk > h for h in hs)\n"
                "            if ok: hs.add(lk)\n"
                "        else:\n"
                "            ok = lk in hs\n"
                "            if ok: hs.remove(lk)\n"
                "    return ok\n")},
        ],
    },
    {
        "id": "distributed_commit_prefix",
        "single_arg": True,
        "domain": "distributed_state",
        "policy": ("entries is a list of [term, index, acks] in log order. An entry is "
                   "committed only if acks >= 3 AND every earlier entry is committed "
                   "(prefix property); once an entry fails, later entries cannot commit. "
                   "Return True iff the LAST entry is committed."),
        "probes": [
            [[1, 1, 3]],
            [[1, 1, 2]],
            [[1, 1, 3], [1, 2, 1], [1, 3, 3]],
            [[1, 1, 3], [1, 2, 3]],
            [[1, 1, 2], [1, 2, 3]],
            [[1, 1, 3], [1, 2, 3], [2, 3, 3]],
        ],
        "variants": [
            {"fn": "last_committed", "code": (
                "def last_committed(entries):\n"
                "    last = False\n"
                "    for term, idx, acks in entries:\n"
                "        last = acks >= 3\n"
                "    return last\n")},
            {"fn": "last_committed", "code": (
                "def last_committed(entries):\n"
                "    prefix = True\n"
                "    last = False\n"
                "    for term, idx, acks in entries:\n"
                "        committed = prefix and acks >= 2\n"
                "        last = committed\n"
                "        prefix = committed\n"
                "    return last\n")},
            {"fn": "last_committed", "code": (
                "def last_committed(entries):\n"
                "    prefix = True\n"
                "    last = False\n"
                "    for term, idx, acks in entries:\n"
                "        committed = prefix and acks >= 3\n"
                "        last = committed\n"
                "        prefix = committed\n"
                "    return last\n")},
        ],
    },
    {
        "id": "crash_recovery_txn_wal",
        "domain": "crash_recovery",
        "policy": ("Replay ops in order: ['set',k,v], ['del',k], ['begin'], ['commit'], "
                   "['rollback']. Writes between begin and commit apply only on commit; "
                   "rollback discards them; writes outside a transaction apply at once. "
                   "Return True iff final state has state[k] == v for the given probe."),
        "probes": [
            [[["set", "a", 1]], "a", 1],
            [[["begin"], ["set", "a", 2], ["rollback"]], "a", 2],
            [[["set", "a", 1], ["begin"], ["set", "a", 2], ["rollback"]], "a", 1],
            [[["set", "a", 1], ["begin"], ["del", "a"], ["commit"]], "a", 1],
            [[["set", "a", 1], ["begin"], ["del", "a"]], "a", 1],
            [[["begin"], ["set", "a", 2], ["commit"], ["del", "a"]], "a", 2],
        ],
        "variants": [
            {"fn": "final_matches", "code": (
                "def final_matches(ops, key, val):\n"
                "    state = {}\n"
                "    for op in ops:\n"
                "        if op[0] == 'set': state[op[1]] = op[2]\n"
                "        elif op[0] == 'del': state.pop(op[1], None)\n"
                "    return state.get(key) == val\n")},
            {"fn": "final_matches", "code": (
                "def final_matches(ops, key, val):\n"
                "    state = {}\n"
                "    txn = None\n"
                "    for op in ops:\n"
                "        if op[0] == 'begin': txn = {}\n"
                "        elif op[0] == 'commit':\n"
                "            if txn is not None: state.update(txn)\n"
                "            txn = None\n"
                "        elif op[0] == 'rollback': txn = None\n"
                "        elif op[0] == 'set':\n"
                "            if txn is not None: txn[op[1]] = op[2]\n"
                "            else: state[op[1]] = op[2]\n"
                "        elif op[0] == 'del': state.pop(op[1], None)\n"
                "    return state.get(key) == val\n")},
            {"fn": "final_matches", "code": (
                "def final_matches(ops, key, val):\n"
                "    state = {}\n"
                "    txn = None\n"
                "    for op in ops:\n"
                "        if op[0] == 'begin': txn = {}\n"
                "        elif op[0] == 'commit':\n"
                "            if txn is not None: state.update(txn)\n"
                "            txn = None\n"
                "        elif op[0] == 'rollback': txn = None\n"
                "        elif op[0] == 'set':\n"
                "            (txn if txn is not None else state)[op[1]] = op[2]\n"
                "        elif op[0] == 'del':\n"
                "            (txn if txn is not None else state).pop(op[1], None)\n"
                "    return state.get(key) == val\n")},
        ],
    },
    {
        "id": "persistence_manifest_crash",
        "domain": "persistence",
        "policy": ("Ops: ['stage',phys,val] writes data; ['fsync',phys] marks phys durable; "
                   "['rename',logical,phys] sets manifest[logical]=phys; ['unlink',phys] "
                   "removes data. Return True iff manifest[k] exists, its physical is "
                   "fsynced, and data[physical] == v."),
        "probes": [
            [[["stage", "b1", "v1"], ["fsync", "b1"], ["rename", "a", "b1"]], "a", "v1"],
            [[["stage", "b1", "v1"], ["rename", "a", "b1"]], "a", "v1"],
            [[["stage", "b1", "v1"], ["fsync", "b1"], ["rename", "a", "b1"], ["unlink", "b1"]], "a", "v1"],
            [[["stage", "b2", "v2"], ["fsync", "b2"], ["rename", "a", "b1"]], "a", "v2"],
            [[["stage", "b1", "bad"], ["fsync", "b1"], ["stage", "b1", "good"], ["rename", "a", "b1"]], "a", "good"],
            [[["stage", "b1", "x"], ["rename", "a", "b1"], ["fsync", "b1"]], "a", "x"],
        ],
        "variants": [
            {"fn": "durable", "code": (
                "def durable(ops, key, value):\n"
                "    data, manifest = {}, {}\n"
                "    for op in ops:\n"
                "        if op[0] == 'stage': data[op[1]] = op[2]\n"
                "        elif op[0] == 'rename': manifest[op[1]] = op[2]\n"
                "        elif op[0] == 'unlink': data.pop(op[1], None)\n"
                "    p = manifest.get(key)\n"
                "    return p is not None and data.get(p) == value\n")},
            {"fn": "durable", "code": (
                "def durable(ops, key, value):\n"
                "    data, manifest = {}, {}\n"
                "    for op in ops:\n"
                "        if op[0] == 'stage': data[op[1]] = op[2]\n"
                "        elif op[0] == 'rename': manifest[op[1]] = op[2]\n"
                "    return any(x == value for x in data.values())\n")},
            {"fn": "durable", "code": (
                "def durable(ops, key, value):\n"
                "    data, manifest, synced = {}, {}, set()\n"
                "    for op in ops:\n"
                "        if op[0] == 'stage': data[op[1]] = op[2]\n"
                "        elif op[0] == 'fsync': synced.add(op[1])\n"
                "        elif op[0] == 'rename': manifest[op[1]] = op[2]\n"
                "        elif op[0] == 'unlink': data.pop(op[1], None)\n"
                "    p = manifest.get(key)\n"
                "    return p is not None and p in synced and data.get(p) == value\n")},
        ],
    },
    {
        "id": "temporal_watermark_lateness",
        "single_arg": True,
        "domain": "temporal",
        "policy": ("Process events [time, value] in order. Watermark before an event is "
                   "the max time of prior events (initially 0). The LAST event is accepted "
                   "iff 0 <= time < 10 and time >= watermark - 2 (lateness tolerance 2). "
                   "Return True iff the last event is accepted."),
        "probes": [
            [[1, 1], [5, 1]],
            [[5, 1], [3, 1]],
            [[6, 1], [3, 1]],
            [[1, 1], [10, 1]],
            [[0, 1], [0, 1]],
            [[4, 1], [9, 1]],
        ],
        "variants": [
            {"fn": "last_accepted", "code": (
                "def last_accepted(events):\n"
                "    ok = False\n"
                "    for i, (t, v) in enumerate(events):\n"
                "        if i == len(events) - 1:\n"
                "            ok = 0 <= t < 10\n"
                "    return ok\n")},
            {"fn": "last_accepted", "code": (
                "def last_accepted(events):\n"
                "    wm = 0\n"
                "    ok = False\n"
                "    for i, (t, v) in enumerate(events):\n"
                "        if i == len(events) - 1:\n"
                "            ok = (0 <= t <= 10) and (t >= wm - 2)\n"
                "        wm = max(wm, t)\n"
                "    return ok\n")},
            {"fn": "last_accepted", "code": (
                "def last_accepted(events):\n"
                "    wm = 0\n"
                "    ok = False\n"
                "    for i, (t, v) in enumerate(events):\n"
                "        if i == len(events) - 1:\n"
                "            ok = (0 <= t < 10) and (t >= wm - 2)\n"
                "        wm = max(wm, t)\n"
                "    return ok\n")},
        ],
    },
    {
        "id": "api_rate_validation",
        "domain": "api_contracts",
        "policy": ("Process requests in order: [method, path, has_body, token_ok]. A "
                   "request is accepted iff path in {'/a','/b'}, token_ok, body present "
                   "for POST/PUT, and it is not the 3rd or later POST in the sequence "
                   "(PUT is not rate-limited here). Return True iff the LAST request is "
                   "accepted."),
        "probes": [
            [[["GET", "/a", False, True]]],
            [[["POST", "/a", True, True], ["POST", "/b", True, True], ["POST", "/a", True, True]]],
            [[["POST", "/a", False, True]]],
            [[["GET", "/x", False, True]]],
            [[["POST", "/a", True, True], ["POST", "/b", True, True], ["PUT", "/a", True, True]]],
            [[["GET", "/b", False, False]]],
        ],
        "variants": [
            {"fn": "last_ok", "code": (
                "def last_ok(reqs):\n"
                "    posts = 0\n"
                "    ok = False\n"
                "    for method, path, body, token in reqs:\n"
                "        if method == 'POST': posts += 1\n"
                "        ok = (path in ('/a', '/b') and token and\n"
                "              (method == 'GET' or body))\n"
                "    return ok\n")},
            {"fn": "last_ok", "code": (
                "def last_ok(reqs):\n"
                "    posts = 0\n"
                "    ok = False\n"
                "    for method, path, body, token in reqs:\n"
                "        if method == 'POST': posts += 1\n"
                "        ok = (path in ('/a', '/b') and token and body and\n"
                "              (method != 'POST' or posts <= 2))\n"
                "    return ok\n")},
            {"fn": "last_ok", "code": (
                "def last_ok(reqs):\n"
                "    posts = 0\n"
                "    ok = False\n"
                "    for method, path, body, token in reqs:\n"
                "        if method == 'POST': posts += 1\n"
                "        ok = (path in ('/a', '/b') and token and\n"
                "              (method == 'GET' or body) and\n"
                "              (method != 'POST' or posts <= 2))\n"
                "    return ok\n")},
        ],
    },
    {
        "id": "architecture_cycle_guard",
        "single_arg": True,
        "domain": "architecture",
        "policy": ("Edges are module imports [from, to] processed in order. An edge is "
                   "added iff from != to, from != 'db', and adding it does not create a "
                   "cycle in the directed graph. Redundant edges are allowed if acyclic. "
                   "Return True iff the LAST edge was added."),
        "probes": [
            [["api", "core"]],
            [["core", "db"]],
            [["db", "core"]],
            [["api", "core"], ["core", "api"]],
            [["api", "core"], ["core", "db"], ["api", "db"]],
            [["api", "core"], ["core", "db"], ["db", "api"]],
        ],
        "variants": [
            {"fn": "last_added", "code": (
                "def last_added(edges):\n"
                "    g = {}\n"
                "    ok = False\n"
                "    for a, b in edges:\n"
                "        ok = (a != b and a != 'db')\n"
                "        if ok: g.setdefault(a, []).append(b)\n"
                "    return ok\n")},
            {"fn": "last_added", "code": (
                "def last_added(edges):\n"
                "    g = {}\n"
                "    ok = False\n"
                "    def reach(x, y):\n"
                "        stack, seen = [x], set()\n"
                "        while stack:\n"
                "            n = stack.pop()\n"
                "            if n == y: return True\n"
                "            if n in seen: continue\n"
                "            seen.add(n); stack.extend(g.get(n, []))\n"
                "        return False\n"
                "    for a, b in edges:\n"
                "        ok = (a != b and a != 'db' and not reach(a, b) and not reach(b, a))\n"
                "        if ok: g.setdefault(a, []).append(b)\n"
                "    return ok\n")},
            {"fn": "last_added", "code": (
                "def last_added(edges):\n"
                "    g = {}\n"
                "    ok = False\n"
                "    def reach(x, y):\n"
                "        stack, seen = [x], set()\n"
                "        while stack:\n"
                "            n = stack.pop()\n"
                "            if n == y: return True\n"
                "            if n in seen: continue\n"
                "            seen.add(n); stack.extend(g.get(n, []))\n"
                "        return False\n"
                "    for a, b in edges:\n"
                "        ok = (a != b and a != 'db' and not reach(b, a))\n"
                "        if ok: g.setdefault(a, []).append(b)\n"
                "    return ok\n")},
        ],
    },
    {
        "id": "parsing_config_merge",
        "domain": "parsing_and_bounds",
        "policy": ("Config merge: base is a nested dict; overlays is a list of [dotted_path, "
                   "value] processed in order. An overlay applies only if the top-level key "
                   "exists in base and every intermediate segment is an existing dict; "
                   "invalid overlays are skipped with no partial change; the final segment "
                   "may overwrite any value. Return True iff resolving target dotted path "
                   "in the final config equals expected."),
        "probes": [
            [{"a": {"x": 1}, "b": 2}, [["a.y", 5]], "a.y", 5],
            [{"a": {"x": 1}, "b": 2}, [["z.k", 1]], "z.k", 1],
            [{"a": {"x": 1}, "b": 2}, [["b.q", 1]], "b.q", 1],
            [{"a": {"x": 1}, "b": 2}, [["a.y", 5], ["a.y", 7]], "a.y", 7],
            [{"a": {"x": 1}, "b": 2}, [["a.x.z", 3]], "a.x.z", 3],
            [{"a": {"x": 1}, "b": 2}, [["b", 9]], "b", 9],
        ],
        "variants": [
            {"fn": "applies", "code": (
                "def applies(base, overlays, target, expected):\n"
                "    import copy\n"
                "    cfg = copy.deepcopy(base)\n"
                "    for path, val in overlays:\n"
                "        parts = path.split('.')\n"
                "        cur = cfg\n"
                "        for p in parts[:-1]:\n"
                "            if not isinstance(cur.get(p), dict): cur[p] = {}\n"
                "            cur = cur[p]\n"
                "        cur[parts[-1]] = val\n"
                "    cur = cfg\n"
                "    for p in target.split('.'):\n"
                "        if not isinstance(cur, dict) or p not in cur: return False\n"
                "        cur = cur[p]\n"
                "    return cur == expected\n")},
            {"fn": "applies", "code": (
                "def applies(base, overlays, target, expected):\n"
                "    import copy\n"
                "    cfg = copy.deepcopy(base)\n"
                "    for path, val in overlays:\n"
                "        parts = path.split('.')\n"
                "        if parts[0] not in cfg: continue\n"
                "        cur = cfg\n"
                "        for p in parts[:-1]:\n"
                "            if not isinstance(cur.get(p), dict): cur[p] = {}\n"
                "            cur = cur[p]\n"
                "        cur[parts[-1]] = val\n"
                "    cur = cfg\n"
                "    for p in target.split('.'):\n"
                "        if not isinstance(cur, dict) or p not in cur: return False\n"
                "        cur = cur[p]\n"
                "    return cur == expected\n")},
            {"fn": "applies", "code": (
                "def applies(base, overlays, target, expected):\n"
                "    import copy\n"
                "    cfg = copy.deepcopy(base)\n"
                "    for path, val in overlays:\n"
                "        parts = path.split('.')\n"
                "        if parts[0] not in cfg: continue\n"
                "        cur = cfg\n"
                "        ok = True\n"
                "        for p in parts[:-1]:\n"
                "            if not isinstance(cur.get(p), dict):\n"
                "                ok = False; break\n"
                "            cur = cur[p]\n"
                "        if not ok: continue\n"
                "        cur[parts[-1]] = val\n"
                "    cur = cfg\n"
                "    for p in target.split('.'):\n"
                "        if not isinstance(cur, dict) or p not in cur: return False\n"
                "        cur = cur[p]\n"
                "    return cur == expected\n")},
        ],
    },
]
