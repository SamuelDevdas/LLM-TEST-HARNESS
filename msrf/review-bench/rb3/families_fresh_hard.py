"""Fresh hard unseen families (4 new mechanisms, calibrated target 40-70% plain)."""

FAMILIES = [
    {
        "id": "concurrency_rwlock",
        "domain": "concurrency",
        "single_arg": True,
        "policy": ("Process ops ['r_enter'|'r_exit'|'w_enter'|'w_exit'|'w_wait'|'w_cancel']. "
                   "State: active readers count, writer_active flag, waiting_writers count. "
                   "r_enter ok iff no writer active AND waiting_writers == 0 (then readers+=1); "
                   "r_exit ok iff readers>0 (readers-=1); w_enter ok iff no writer active and "
                   "readers==0 (then writer_active=True); w_exit ok iff writer_active (clear); "
                   "w_wait ok iff readers>0 or writer_active (then waiting_writers+=1); "
                   "w_cancel ok iff waiting_writers>0 (then waiting_writers-=1). "
                   "Return True iff the FINAL op succeeded."),
        "probes": [
            [["r_enter"], ["w_wait"], ["r_enter"]],
            [["r_enter"], ["w_enter"]],
            [["w_enter"], ["r_enter"], ["w_wait"], ["r_enter"]],
            [["w_wait"], ["w_cancel"], ["w_enter"]],
            [["w_enter"], ["w_exit"], ["r_enter"]],
            [["r_enter"], ["r_exit"], ["r_exit"]],
        ],
        "variants": [
            {"fn": "last_ok", "code": (
                "def last_ok(ops):\n"
                "    r = 0; w = False; ww = 0; ok = True\n"
                "    for o in ops:\n"
                "        op = o[0]\n"
                "        if op == 'r_enter':\n"
                "            ok = not w\n"
                "            if ok: r += 1\n"
                "        elif op == 'r_exit':\n"
                "            ok = r > 0\n"
                "            if ok: r -= 1\n"
                "        elif op == 'w_enter':\n"
                "            ok = (not w) and r == 0\n"
                "            if ok: w = True\n"
                "        elif op == 'w_exit':\n"
                "            ok = w\n"
                "            if ok: w = False\n"
                "        elif op == 'w_wait':\n"
                "            ok = (r > 0 or w); ww += 1\n"
                "        else:\n"
                "            ok = ww > 0\n"
                "            if ok: ww -= 1\n"
                "    return ok\n")},
            {"fn": "last_ok", "code": (
                "def last_ok(ops):\n"
                "    r = 0; w = False; ww = 0; ok = True\n"
                "    for o in ops:\n"
                "        op = o[0]\n"
                "        if op == 'r_enter':\n"
                "            ok = not w and ww == 0\n"
                "            if ok: r += 1\n"
                "        elif op == 'r_exit':\n"
                "            ok = r > 0\n"
                "            if ok: r -= 1\n"
                "        elif op == 'w_enter':\n"
                "            ok = not w\n"
                "            if ok: w = True\n"
                "        elif op == 'w_exit':\n"
                "            ok = w\n"
                "            if ok: w = False\n"
                "        elif op == 'w_wait':\n"
                "            ok = (r > 0 or w); ww += 1\n"
                "        else:\n"
                "            ok = ww > 0\n"
                "            if ok: ww -= 1\n"
                "    return ok\n")},
            {"fn": "last_ok", "code": (
                "def last_ok(ops):\n"
                "    r = 0; w = False; ww = 0; ok = True\n"
                "    for o in ops:\n"
                "        op = o[0]\n"
                "        if op == 'r_enter':\n"
                "            ok = not w and ww == 0\n"
                "            if ok: r += 1\n"
                "        elif op == 'r_exit':\n"
                "            ok = r > 0\n"
                "            if ok: r -= 1\n"
                "        elif op == 'w_enter':\n"
                "            ok = (not w) and r == 0\n"
                "            if ok: w = True\n"
                "        elif op == 'w_exit':\n"
                "            ok = w\n"
                "            if ok: w = False\n"
                "        elif op == 'w_wait':\n"
                "            ok = (r > 0 or w)\n"
                "            if ok: ww += 1\n"
                "        else:\n"
                "            ok = ww > 0\n"
                "            if ok: ww -= 1\n"
                "    return ok\n")},
        ],
    },
    {
        "id": "distributed_lww_kv",
        "domain": "distributed_state",
        "single_arg": True,
        "policy": ("Process ops ['put',key,ver,val] and ['del',key,ver] as a LWW map per "
                   "key. Current version per key starts 0. An op applies iff key absent OR "
                   "ver > current_ver (strictly greater); on delete the key becomes a "
                   "tombstone with that version. Return True iff the FINAL op was applied."),
        "probes": [
            [["put", "a", 1, "x"]],
            [["put", "a", 1, "x"], ["put", "a", 1, "y"]],
            [["put", "a", 2, "x"], ["put", "a", 1, "y"]],
            [["put", "a", 1, "x"], ["del", "a", 2], ["put", "a", 2, "z"]],
            [["put", "a", 2, "x"], ["del", "a", 1]],
            [["del", "a", 3], ["put", "a", 4, "w"]],
        ],
        "variants": [
            {"fn": "last_applied", "code": (
                "def last_applied(ops):\n"
                "    ver = {}; ok = True\n"
                "    for o in ops:\n"
                "        k, v = o[1], o[2]\n"
                "        ok = k not in ver or v >= ver.get(k, 0)\n"
                "        if ok: ver[k] = v\n"
                "    return ok\n")},
            {"fn": "last_applied", "code": (
                "def last_applied(ops):\n"
                "    ver = {}; ok = True\n"
                "    for o in ops:\n"
                "        k, v = o[1], o[2]\n"
                "        if o[0] == 'del':\n"
                "            ok = False\n"
                "        else:\n"
                "            ok = k not in ver or v > ver.get(k, 0)\n"
                "            if ok: ver[k] = v\n"
                "    return ok\n")},
            {"fn": "last_applied", "code": (
                "def last_applied(ops):\n"
                "    ver = {}; ok = True\n"
                "    for o in ops:\n"
                "        k, v = o[1], o[2]\n"
                "        ok = k not in ver or v > ver.get(k, 0)\n"
                "        if ok: ver[k] = v\n"
                "    return ok\n")},
        ],
    },
    {
        "id": "crash_recovery_prefix_checksum",
        "domain": "crash_recovery",
        "single_arg": True,
        "policy": ("Process records [seq, checksum_ok] in order; expected seq starts at 1. "
                   "A record is accepted iff seq == next expected AND checksum_ok is True; "
                   "accepted records advance next expected; the FIRST invalid record stops "
                   "all later records (prefix durability). Return True iff the FINAL record "
                   "was accepted."),
        "probes": [
            [[1, True], [2, True]],
            [[1, True], [3, True]],
            [[1, True], [2, False], [3, True]],
            [[2, True]],
            [[1, False], [2, True]],
            [[1, True], [2, True], [3, True]],
        ],
        "variants": [
            {"fn": "last_accepted", "code": (
                "def last_accepted(rs):\n"
                "    nxt = 1; ok = False\n"
                "    for seq, good in rs:\n"
                "        ok = good\n"
                "        if ok: nxt += 1\n"
                "    return ok\n")},
            {"fn": "last_accepted", "code": (
                "def last_accepted(rs):\n"
                "    nxt = 1; ok = False\n"
                "    for seq, good in rs:\n"
                "        ok = seq == nxt and good\n"
                "        if seq == nxt: nxt += 1\n"
                "    return ok\n")},
            {"fn": "last_accepted", "code": (
                "def last_accepted(rs):\n"
                "    nxt = 1; ok = False\n"
                "    for seq, good in rs:\n"
                "        ok = seq == nxt and good\n"
                "        if ok: nxt += 1\n"
                "        else: break\n"
                "    return ok\n")},
        ],
    },
    {
        "id": "persistence_generation_buffer",
        "domain": "persistence",
        "single_arg": True,
        "policy": ("State starts with committed generation 0 and committed value None; "
                   "pending value None. Process ops ['write',val] (sets pending), "
                   "['commit'] (succeeds iff pending is not None; moves pending to "
                   "committed and gen+=1), ['crash'] (discards pending, keeps committed). "
                   "Probe is [ops, target]; return True iff final committed value == "
                   "target."),
        "probes": [
            [[["write", "a"], ["commit"]], "a"],
            [[["write", "a"]], "a"],
            [[["write", "a"], ["commit"], ["write", "b"], ["crash"]], "a"],
            [[["write", "a"], ["commit"], ["write", "b"], ["crash"]], "b"],
            [[["commit"]], None],
            [[["write", "a"], ["commit"], ["commit"]], "a"],
        ],
        "variants": [
            {"fn": "matches", "code": (
                "def matches(p):\n"
                "    ops, target = p\n"
                "    c = None; pending = None\n"
                "    for o in ops:\n"
                "        if o[0] == 'write': pending = o[1]; c = pending\n"
                "        elif o[0] == 'commit': pending = None\n"
                "        else: pending = None\n"
                "    return c == target\n")},
            {"fn": "matches", "code": (
                "def matches(p):\n"
                "    ops, target = p\n"
                "    c = None; pending = None\n"
                "    for o in ops:\n"
                "        if o[0] == 'write': pending = o[1]\n"
                "        elif o[0] == 'commit':\n"
                "            if pending is not None: c = pending; pending = None\n"
                "        else:\n"
                "            if pending is not None: c = pending\n"
                "            pending = None\n"
                "    return c == target\n")},
            {"fn": "matches", "code": (
                "def matches(p):\n"
                "    ops, target = p\n"
                "    c = None; pending = None\n"
                "    for o in ops:\n"
                "        if o[0] == 'write': pending = o[1]\n"
                "        elif o[0] == 'commit':\n"
                "            if pending is not None: c = pending; pending = None\n"
                "        else: pending = None\n"
                "    return c == target\n")},
        ],
    },
]
