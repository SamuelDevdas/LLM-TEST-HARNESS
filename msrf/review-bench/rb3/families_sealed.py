"""Sealed RB3 families (>=120 rows when complete). Authoring in batches; freeze before eval.

Each family: single_arg=True (one probe value), 3 variants ordered [broken, partial, control].
Answer key comes from executing variants, not labels.
"""

def F(fid, domain, policy, fn, probes, v0, v1, v2):
    return {"id": fid, "domain": domain, "single_arg": True, "policy": policy,
            "probes": probes, "variants": [
                {"fn": fn, "code": v0}, {"fn": fn, "code": v1}, {"fn": fn, "code": v2}]}

FAMILIES = [
    # ---------------- concurrency ----------------
    F("semaphore_capacity", "concurrency",
      "Process ops ['acq'|'rel'] in order with initial permits=2. Acquire succeeds "
      "iff permits>0 (then permits-=1); release succeeds iff permits<2 (then permits+=1). "
      "Return True iff the FINAL op succeeded.",
      "last_ok",
      [["acq", "acq", "acq"], ["acq", "rel", "rel"], ["acq", "acq", "rel", "acq"],
       ["rel"], ["acq", "acq", "rel", "rel", "acq"], ["acq", "rel", "acq", "acq"]],
      "def last_ok(ops):\n    ok = True\n    for op in ops:\n        ok = True\n    return ok\n",
      "def last_ok(ops):\n    p = 2\n    ok = True\n    for op in ops:\n        if op == 'acq':\n            ok = p > 0\n            if ok: p -= 1\n        else:\n            p = min(2, p + 1); ok = True\n    return ok\n",
      "def last_ok(ops):\n    p = 2\n    ok = True\n    for op in ops:\n        if op == 'acq':\n            ok = p > 0\n            if ok: p -= 1\n        else:\n            ok = p < 2\n            if ok: p += 1\n    return ok\n"),
    F("reentrant_lock", "concurrency",
      "Process ops ['acq'|'rel', thread] with one reentrant lock. Acquire succeeds iff "
      "free or owned by that thread (depth+=1); release succeeds iff called by owner "
      "(depth-=1; free at 0). Return True iff the FINAL op succeeded.",
      "last_ok",
      [[["acq", 1], ["acq", 1]],
       [["acq", 1], ["rel", 2]],
       [["acq", 1], ["acq", 2], ["rel", 1]],
       [["acq", 1], ["rel", 1], ["rel", 1]],
       [["acq", 1], ["acq", 1], ["rel", 2]],
       [["acq", 2], ["rel", 2], ["acq", 1]]],
      "def last_ok(ops):\n    owner = None; depth = 0; ok = True\n    for op, t in ops:\n        if op == 'acq':\n            ok = owner is None\n            if ok: owner, depth = t, 1\n        else:\n            ok = owner == t\n            if ok:\n                depth -= 1\n                if depth == 0: owner = None\n    return ok\n",
      "def last_ok(ops):\n    owner = None; depth = 0; ok = True\n    for op, t in ops:\n        if op == 'acq':\n            ok = owner is None or owner == t\n            if ok:\n                owner = t; depth += 1\n        else:\n            ok = True\n            if owner is not None:\n                depth -= 1\n                if depth == 0: owner = None\n    return ok\n",
      "def last_ok(ops):\n    owner = None; depth = 0; ok = True\n    for op, t in ops:\n        if op == 'acq':\n            ok = owner is None or owner == t\n            if ok:\n                owner = t; depth += 1\n        else:\n            ok = owner == t\n            if ok:\n                depth -= 1\n                if depth == 0: owner = None\n    return ok\n"),
    F("cas_counter", "concurrency",
      "State starts at 0. Process ops [expected, new]: if expected == state then set "
      "state=new and succeed, else leave state unchanged and fail. Return True iff the "
      "FINAL op succeeded.",
      "last_ok",
      [[[0, 1], [1, 2]], [[0, 1], [0, 5]], [[1, 2]], [[0, 1], [1, 2], [2, 3]],
       [[0, 0], [1, 4]], [[0, 1], [0, 5], [5, 7]]],
      "def last_ok(ops):\n    s = 0; ok = True\n    for exp, new in ops:\n        ok = True; s = new\n    return ok\n",
      "def last_ok(ops):\n    s = 0; ok = True\n    for exp, new in ops:\n        if exp != s:\n            ok = False; s = new\n        else:\n            ok = True; s = new\n    return ok\n",
      "def last_ok(ops):\n    s = 0; ok = True\n    for exp, new in ops:\n        if exp == s:\n            s = new; ok = True\n        else:\n            ok = False\n    return ok\n"),
    F("dedup_delivery", "concurrency",
      "Process ops [msg_id, success]. A msg_id is processed only the first time it is "
      "seen; if success is False it is NOT marked seen (can retry); if True it is marked "
      "seen. Return True iff the FINAL op was processed.",
      "last_ok",
      [[[1, False], [1, False]], [[1, True], [1, True]], [[1, False], [1, True], [1, True]],
       [[1, True], [2, True]], [[2, False], [3, True], [2, True]], [[5, False], [5, True]]],
      "def last_ok(ops):\n    seen = set(); ok = True\n    for mid, success in ops:\n        ok = mid in seen\n        seen.add(mid)\n    return ok\n",
      "def last_ok(ops):\n    seen = set(); ok = True\n    for mid, success in ops:\n        ok = True\n        if success: seen.add(mid)\n    return ok\n",
      "def last_ok(ops):\n    seen = set(); ok = True\n    for mid, success in ops:\n        if mid in seen:\n            ok = False\n        else:\n            ok = True\n            if success: seen.add(mid)\n    return ok\n"),
    F("token_bucket_cap", "concurrency",
      "Tokens start at 5, capacity 5. Process ops ['take', n]: succeeds iff tokens>=n "
      "(then tokens-=n). ['refill', n]: succeeds iff tokens+n<=5 (then tokens+=n). "
      "Return True iff the FINAL op succeeded.",
      "last_ok",
      [[["take", 5], ["refill", 1]], [["take", 5], ["take", 1]], [["refill", 1]],
       [["take", 2], ["refill", 3]], [["take", 5], ["take", 1], ["refill", 1]],
       [["take", 3], ["take", 2], ["refill", 1]]],
      "def last_ok(ops):\n    tok = 5; ok = True\n    for op, n in ops:\n        if op == 'take':\n            ok = tok >= n\n            if ok: tok -= n\n        else:\n            tok += n; ok = True\n    return ok\n",
      "def last_ok(ops):\n    tok = 5; ok = True\n    for op, n in ops:\n        if op == 'take':\n            ok = True; tok = max(0, tok - n)\n        else:\n            ok = tok + n <= 5\n            if ok: tok += n\n    return ok\n",
      "def last_ok(ops):\n    tok = 5; ok = True\n    for op, n in ops:\n        if op == 'take':\n            ok = tok >= n\n            if ok: tok -= n\n        else:\n            ok = tok + n <= 5\n            if ok: tok += n\n    return ok\n"),
    # ---------------- distributed ----------------
    F("epoch_fencing", "distributed_state",
      "current epoch starts 0. Process ops [epoch, write_id]: a write is accepted iff "
      "epoch >= current epoch (then current=max(current,epoch)); stale epochs rejected. "
      "Return True iff the FINAL op was accepted.",
      "last_ok",
      [[[1, 'a'], [1, 'b']], [[2, 'a'], [1, 'b']], [[0, 'x']],
       [[1, 'a'], [3, 'b'], [3, 'c']], [[1, 'a'], [0, 'z']], [[2, 'a'], [2, 'b'], [4, 'c']]],
      "def last_ok(ops):\n    cur = 0; ok = True\n    for ep, w in ops:\n        ok = True\n        cur = max(cur, ep)\n    return ok\n",
      "def last_ok(ops):\n    cur = 0; ok = True\n    for ep, w in ops:\n        ok = ep <= cur\n        cur = max(cur, ep)\n    return ok\n",
      "def last_ok(ops):\n    cur = 0; ok = True\n    for ep, w in ops:\n        ok = ep >= cur\n        if ok: cur = ep\n    return ok\n"),
    F("version_cas_update", "distributed_state",
      "Version starts at 0. Process ops [base_version]: update succeeds iff "
      "base_version == current version (then version+=1); else fail. Return True iff "
      "the FINAL op succeeded.",
      "last_ok",
      [[[0], [1]], [[0], [0]], [[1]], [[0], [1], [2]], [[0], [0], [1]], [[0], [1], [1]]],
      "def last_ok(ops):\n    v = 0; ok = True\n    for (base,) in ops:\n        ok = True; v += 1\n    return ok\n",
      "def last_ok(ops):\n    v = 0; ok = True\n    for (base,) in ops:\n        ok = base == v\n        v += 1\n    return ok\n",
      "def last_ok(ops):\n    v = 0; ok = True\n    for (base,) in ops:\n        if base == v:\n            ok = True; v += 1\n        else:\n            ok = False\n    return ok\n"),
    F("vector_clock_dominance", "distributed_state",
      "Probe is [a, b], two equal-length vector clocks. Return True iff a dominates b: "
      "all a[i] >= b[i] AND at least one a[i] > b[i].",
      "dom",
      [[[1, 2], [1, 2]], [[2, 1], [1, 1]], [[1, 1], [2, 1]], [[1, 3], [1, 2]],
       [[0, 0], [0, 0]], [[2, 5], [3, 4]]],
      "dom = lambda p: all(x >= y for x, y in zip(p[0], p[1]))\n",
      "dom = lambda p: any(x > y for x, y in zip(p[0], p[1]))\n",
      "dom = lambda p: all(x >= y for x, y in zip(p[0], p[1])) and any(x > y for x, y in zip(p[0], p[1]))\n"),
    F("idempotency_store", "distributed_state",
      "Process ops [key, outcome]. First time a key is seen, return outcome and cache "
      "it only if outcome is True; failed outcomes are NOT cached. Duplicate of a cached "
      "key returns True (cached success). Return True iff the FINAL op returned True.",
      "last_ok",
      [[['k', False]], [['k', True], ['k', True]], [['k', False], ['k', True]],
       [['a', True], ['b', False], ['b', True]], [['k', False], ['k', False]],
       [['a', True], ['a', False]]],
      "def last_ok(ops):\n    cache = {}; ok = True\n    for k, outcome in ops:\n        if k in cache:\n            ok = cache[k]\n        else:\n            cache[k] = outcome; ok = outcome\n    return ok\n",
      "def last_ok(ops):\n    cache = {}; ok = True\n    for k, outcome in ops:\n        if k in cache:\n            ok = cache[k]\n        else:\n            cache[k] = True; ok = outcome\n    return ok\n",
      "def last_ok(ops):\n    cache = {}; ok = True\n    for k, outcome in ops:\n        if k in cache:\n            ok = cache[k]\n        else:\n            ok = outcome\n            if outcome: cache[k] = True\n    return ok\n"),
    F("quorum_ack_distinct", "distributed_state",
      "Process a list of requests, each a list of acking node ids (strings). A request "
      "commits iff it has at least 2 DISTINCT acks. Return True iff the FINAL request "
      "committed.",
      "last_ok",
      [[["a", "a", "b"]], [["a", "a"]], [["a", "b"]], [["a", "b", "c"]], [["a"]], [["x", "y"]]],
      "last_ok = lambda reqs: len(reqs[-1]) >= 2\n",
      "last_ok = lambda reqs: len(set(reqs[-1])) >= 1\n",
      "last_ok = lambda reqs: len(set(reqs[-1])) >= 2\n"),
    # ---------------- crash recovery ----------------
    F("checkpoint_truncate", "crash_recovery",
      "Probe is [checkpoint_seq, records list of seq ints]. A record is kept iff "
      "record_seq > checkpoint_seq. Return True iff the FINAL record is kept.",
      "last_kept",
      [[2, [1, 2, 3]], [2, [2, 2]], [0, [0, 1]], [5, [6, 7]], [3, [4]], [5, [3, 4]]],
      "last_kept = lambda p: True\n",
      "last_kept = lambda p: p[1][-1] >= p[0]\n",
      "last_kept = lambda p: p[1][-1] > p[0]\n"),
    F("twopc_recovery", "crash_recovery",
      "Probe is [prepared, commit_record]. Recovery commits iff a commit record exists "
      "AND all prepared flags are True. Return True iff recovery commits.",
      "recover",
      [[[True, True], True], [[True, True], False], [[True, False], True],
       [[], True], [[False, True], False], [[], False]],
      "recover = lambda p: any(p[0])\n",
      "recover = lambda p: bool(p[0]) and all(p[0])\n",
      "recover = lambda p: bool(p[1]) and all(p[0])\n"),
    F("torn_write_checksum", "crash_recovery",
      "Probe is a list of [payload, checksum] writes. A write is valid iff checksum == "
      "sum(ord(c) for c in payload) % 7. Return True iff the FINAL write is valid.",
      "valid",
      [[["abc", 2]], [["abc", 0]], [["a", 0], ["b", 1]], [["", 0]], [["x", 1]], [["mm", 5]]],
      "valid = lambda ws: True\n",
      "valid = lambda ws: ws[-1][1] == sum(ord(c) for c in ws[-1][0]) % 5\n",
      "valid = lambda ws: ws[-1][1] == sum(ord(c) for c in ws[-1][0]) % 7\n"),
    F("attempt_dedup", "crash_recovery",
      "Probe is a list of attempt id strings. Each id is applied only the first time it "
      "appears. Return True iff the LAST attempt was applied.",
      "last_applied",
      [["a", "b"], ["a", "a"], ["a", "b", "b"], ["x"], ["a", "b", "a"], ["z", "z"]],
      "last_applied = lambda ids: True\n",
      "last_applied = lambda ids: ids[-1] == ids[0]\n",
      "last_applied = lambda ids: ids.count(ids[-1]) == 1\n"),
    F("retry_charge_once", "crash_recovery",
      "Process [payment_id, failed] ops. Charge happens once per unique id only when "
      "failed is False; retries of a failed id may still charge later. Return True iff "
      "the FINAL op charged.",
      "last_charged",
      [[["p", True]], [["p", False], ["p", True]], [["p", False], ["p", False]],
       [["p", True], ["p", False]], [["a", False], ["b", True]], [["a", True], ["a", False]]],
      "def last_charged(ops):\n    charged = set(); ok = True\n    for pid, failed in ops:\n        ok = pid not in charged\n        if ok: charged.add(pid)\n    return ok\n",
      "def last_charged(ops):\n    ok = True\n    for pid, failed in ops:\n        ok = not failed\n    return ok\n",
      "def last_charged(ops):\n    charged = set(); ok = True\n    for pid, failed in ops:\n        if failed:\n            ok = False\n        elif pid in charged:\n            ok = False\n        else:\n            ok = True; charged.add(pid)\n    return ok\n"),
    # ---------------- persistence ----------------
    F("append_fsync_visible", "persistence",
      "Process ops [write_id, fsynced]. A write becomes visible only if its own fsynced "
      "flag is True (prior fsyncs do not cover later writes). Return True iff the FINAL "
      "write is visible.",
      "last_visible",
      [[[1, True], [2, False]], [[1, True], [2, True]], [[1, False], [2, True]],
       [[1, True]], [[1, False]], [[1, True], [2, False], [3, True]]],
      "last_visible = lambda ops: True\n",
      "last_visible = lambda ops: any(f for _, f in ops)\n",
      "last_visible = lambda ops: bool(ops[-1][1])\n"),
    F("cow_restore", "persistence",
      "Process ops ['save'], ['set', k, v], ['restore']. 'save' snapshots state; 'restore' "
      "returns to last snapshot (no-op if none); 'set' writes k=v. Return True iff "
      "final state[k] == v for probe [ops, k, v].",
      "matches",
      [[[["save"], ["set", "a", 1], ["restore"]], "a", 1],
       [[["set", "a", 1], ["save"], ["set", "a", 2], ["restore"]], "a", 1],
       [[["set", "a", 1], ["restore"]], "a", 1],
       [[["save"], ["set", "a", 2], ["restore"], ["set", "b", 3]], "b", 3],
       [[["save"], ["set", "a", 2], ["save"], ["set", "a", 3], ["restore"]], "a", 2],
       [[["set", "a", 1], ["restore"]], "a", 1]],
      "def matches(p):\n    ops, k, v = p\n    st = {}\n    for op in ops:\n        if op[0] == 'set': st[op[1]] = op[2]\n    return st.get(k) == v\n",
      "def matches(p):\n    ops, k, v = p\n    st = {}\n    for op in ops:\n        if op[0] == 'save': snap = dict(st)\n        elif op[0] == 'set': st[op[1]] = op[2]\n        elif op[0] == 'restore': st = {}\n    return st.get(k) == v\n",
      "def matches(p):\n    ops, k, v = p\n    st = {}; snap = None\n    for op in ops:\n        if op[0] == 'save': snap = dict(st)\n        elif op[0] == 'set': st[op[1]] = op[2]\n        elif op[0] == 'restore' and snap is not None: st = dict(snap)\n    return st.get(k) == v\n"),
    F("migration_sequential", "persistence",
      "Version starts 0. Process migration version list: apply v iff v == current+1 "
      "(then current=v), else skip. Return True iff the LAST migration was applied.",
      "last_applied",
      [[1, 2, 3], [1, 3], [2], [1, 2, 2, 3], [1, 3, 2], [0, 1]],
      "def last_applied(ms):\n    ok = False\n    for v in ms:\n        ok = v > 0\n    return ok\n",
      "def last_applied(ms):\n    cur = 0; ok = False\n    for v in ms:\n        ok = v >= cur + 1\n        if ok: cur = v\n    return ok\n",
      "def last_applied(ms):\n    cur = 0; ok = False\n    for v in ms:\n        ok = v == cur + 1\n        if ok: cur = v\n    return ok\n"),
    F("log_compaction", "persistence",
      "Probe [entries, key, expected] where entries are [seq, key, value_or_None] in "
      "order. Keep only entries with seq >= watermark argument embedded as first item: "
      "probe is [watermark, entries, key, expected]. Later entries override earlier; "
      "value None deletes. Return True iff key maps to expected at end.",
      "final_ok",
      [[0, [[1, "a", "x"], [2, "a", None]], "a", "x"],
       [2, [[1, "a", "x"], [3, "a", "y"]], "a", "y"],
       [2, [[1, "a", "x"]], "a", "x"],
       [1, [[2, "a", "x"], [3, "b", "y"]], "b", "y"],
       [2, [[1, "a", "x"], [2, "a", "z"]], "a", "z"],
       [3, [[2, "a", "x"], [3, "a", "w"]], "a", "x"]],
      "def final_ok(p):\n    wm, es, k, exp = p\n    st = {}\n    for seq, kk, vv in es:\n        if vv is None: st.pop(kk, None)\n        else: st[kk] = vv\n    return st.get(k) == exp\n",
      "def final_ok(p):\n    wm, es, k, exp = p\n    st = {}\n    for seq, kk, vv in es:\n        if seq < wm: continue\n        if vv is None: continue\n        st[kk] = vv\n    return st.get(k) == exp\n",
      "def final_ok(p):\n    wm, es, k, exp = p\n    st = {}\n    for seq, kk, vv in es:\n        if seq < wm: continue\n        if vv is None: st.pop(kk, None)\n        else: st[kk] = vv\n    return st.get(k) == exp\n"),
    F("atomic_replace_gen", "persistence",
      "Replacing target at generation g: probe is [exists, current_gen, new_gen]. "
      "Replace succeeds iff new_gen == current_gen + 1 AND (exists or new_gen == 1). "
      "Return True iff the replace succeeds.",
      "can_replace",
      [[True, 1, 2], [False, 0, 1], [False, 3, 4], [True, 3, 4], [True, 1, 3], [True, 0, 1]],
      "can_replace = lambda p: p[2] == p[1] + 1\n",
      "can_replace = lambda p: p[2] >= p[1] + 1 and (p[0] or p[2] == 1)\n",
      "can_replace = lambda p: p[2] == p[1] + 1 and (p[0] or p[2] == 1)\n"),
    # ---------------- temporal ----------------
    F("monotonic_elapsed", "temporal",
      "Probe is list of [mono, wall] readings in order. Elapsed uses (last mono - first "
      "mono), NOT wall. Accepted iff 0 <= elapsed <= 10 and wall readings are "
      "non-decreasing. Return True iff accepted.",
      "accepted",
      [[[0, 100], [5, 500]], [[0, 100], [12, 112]], [[10, 1], [5, 2]],
       [[0, 100], [5, 99]], [[0, 0], [10, 10]], [[0, 0], [11, 1]]],
      "def accepted(rs):\n    el = rs[-1][1] - rs[0][1]\n    return 0 <= el <= 10\n",
      "def accepted(rs):\n    el = rs[-1][0] - rs[0][0]\n    walls = [w for _, w in rs]\n    return 0 <= el <= 10\n",
      "def accepted(rs):\n    el = rs[-1][0] - rs[0][0]\n    walls = [w for _, w in rs]\n    return 0 <= el <= 10 and all(walls[i] <= walls[i+1] for i in range(len(walls)-1))\n"),
    F("sliding_ttl", "temporal",
      "Probe is list of ops [time, kind] where kind is 'access' or 'check'. Expiry "
      "starts -1. 'access' succeeds iff expiry >= time (or expiry==-1? first access at "
      "t=0 only when no prior window) — policy: first access always opens a window "
      "expiry=time+10; later access succeeds iff time <= expiry and resets expiry=time+10; "
      "'check' returns time <= expiry. Return True iff the LAST op succeeded/true.",
      "last_ok",
      [[[0, "access"], [5, "check"]], [[0, "access"], [11, "check"]],
       [[0, "access"], [9, "access"], [19, "check"]],
       [[0, "access"], [9, "access"], [20, "check"]],
       [[0, "check"]], [[1, "access"], [12, "access"]]],
      "def last_ok(ops):\n    exp = -1; ok = False\n    for t, kind in ops:\n        if kind == 'access':\n            if exp == -1: exp = t + 10; ok = True\n            elif t <= exp: ok = True\n            else: ok = False\n        else:\n            ok = t <= exp\n    return ok\n",
      "def last_ok(ops):\n    exp = -1; ok = False\n    for t, kind in ops:\n        if kind == 'access':\n            if exp == -1: exp = t + 10\n            elif t <= exp: exp = t + 10\n            ok = True\n        else:\n            ok = t <= exp\n    return ok\n",
      "def last_ok(ops):\n    exp = -1; ok = False\n    for t, kind in ops:\n        if kind == 'access':\n            if exp == -1: exp = t + 10; ok = True\n            elif t <= exp: exp = t + 10; ok = True\n            else: ok = False\n        else:\n            ok = exp >= 0 and t <= exp\n    return ok\n"),
    F("backoff_cap", "temporal",
      "Probe is [attempt, t]. Delay before retry at attempt n (0-based) is "
      "min(3 * 2**n, 20). Return True iff t >= delay.",
      "may_retry",
      [[0, 3], [0, 2], [1, 6], [2, 12], [3, 20], [3, 19]],
      "may_retry = lambda p: p[1] >= 3 * (2 ** p[0])\n",
      "may_retry = lambda p: p[1] >= 3 * (2 ** (p[0] + 1))\n",
      "may_retry = lambda p: p[1] >= min(3 * (2 ** p[0]), 20)\n"),
    F("tumbling_window", "temporal",
      "Probe is [times list, window_size]. Return True iff the LAST and FIRST event "
      "fall in the same half-open tumbling window: floor(t / size) equal.",
      "same_window",
      [[[0, 3, 5], 5], [[0, 5], 5], [[4, 5], 5], [[10, 14], 5], [[1, 9], 5], [[6, 10, 14], 5]],
      "same_window = lambda p: (p[0][0] % p[1]) == (p[0][-1] % p[1])\n",
      "same_window = lambda p: p[0][0] // p[1] == p[0][-1] // p[1] or p[0][-1] % p[1] == 0\n",
      "same_window = lambda p: p[0][0] // p[1] == p[0][-1] // p[1]\n"),
    F("clock_skew_guard", "temporal",
      "Probe is [server_time, client_time, tolerance]. Accept iff both times >= 0 and "
      "abs(server - client) <= tolerance. Return True iff accepted.",
      "accept",
      [[100, 105, 5], [100, 106, 5], [-1, 0, 5], [100, 94, 5], [0, 0, 0], [100, 90, 10]],
      "accept = lambda p: abs(p[0] - p[1]) <= p[2]\n",
      "accept = lambda p: abs(p[0] - p[1]) < p[2]\n",
      "accept = lambda p: p[0] >= 0 and p[1] >= 0 and abs(p[0] - p[1]) <= p[2]\n"),
    # ---------------- API contracts ----------------
    F("rate_limit_sliding", "api_contracts",
      "Process request timestamps in order; limit=2 per 10s window. A request at time t "
      "is allowed iff fewer than 2 allowed requests lie in [t-10, t). Return True iff "
      "the FINAL request is allowed.",
      "last_allowed",
      [[0, 5, 9], [0, 5, 10], [0, 10, 11], [0, 1, 2], [0, 11, 12], [5, 5, 5]],
      "def last_allowed(ts):\n    hist = []\n    ok = True\n    for t in ts:\n        ok = len(hist) < 2\n        if ok: hist.append(t)\n    return ok\n",
      "def last_allowed(ts):\n    hist = []; ok = True\n    for t in ts:\n        win = [x for x in hist if x > t - 10]\n        ok = len(win) <= 2\n        if ok: hist.append(t)\n    return ok\n",
      "def last_allowed(ts):\n    hist = []; ok = True\n    for t in ts:\n        win = [x for x in hist if x > t - 10]\n        ok = len(win) < 2\n        if ok: hist.append(t)\n    return ok\n"),
    F("cursor_bounds", "api_contracts",
      "Probe is [n_items, cursor]. Cursor must start with 'v1:' followed by an integer "
      "index; next page is valid iff prefix is v1 and 0 <= index < n_items. Return True "
      "iff the page request is valid (non-empty).",
      "valid_page",
      [[10, "v1:0"], [10, "v1:10"], [10, "v2:1"], [10, "v1:-1"], [3, "v1:2"], [3, "v1:3"]],
      "def valid_page(p):\n    n, c = p\n    try: idx = int(c.split(':')[1])\n    except Exception: return False\n    return idx >= 0\n",
      "def valid_page(p):\n    n, c = p\n    if not c.startswith('v1:'): return False\n    idx = int(c[3:])\n    return idx >= 0\n",
      "def valid_page(p):\n    n, c = p\n    if not c.startswith('v1:'): return False\n    idx = int(c[3:])\n    return 0 <= idx < n\n"),
    F("conditional_get", "api_contracts",
      "Probe is [method, if_none_match, etag, exists]. Return True iff a 304 should be "
      "returned: method == 'GET', resource exists, and if_none_match == etag.",
      "is304",
      [["GET", "e1", "e1", True], ["POST", "e1", "e1", True], ["GET", "e1", "e1", False],
       ["GET", "e1", "e2", True], ["GET", "", "e1", True], ["GET", "e2", "e2", False]],
      "is304 = lambda p: p[1] == p[2]\n",
      "is304 = lambda p: p[0] == 'GET' and p[1] == p[2]\n",
      "is304 = lambda p: p[0] == 'GET' and p[3] and p[1] == p[2]\n"),
    F("method_not_allowed", "api_contracts",
      "Probe is [method, known_path, allowed_methods_list]. Return True iff the request "
      "is accepted: known_path is True AND method is in allowed_methods.",
      "accepted",
      [["GET", True, ["GET"]], ["POST", True, ["GET"]], ["GET", False, ["GET", "POST"]],
       ["PUT", True, ["PUT", "GET"]], ["DELETE", True, ["GET", "PATCH"]], ["PATCH", True, ["PATCH"]]],
      "accepted = lambda p: p[0] in p[2]\n",
      "accepted = lambda p: p[1]\n",
      "accepted = lambda p: p[1] and p[0] in p[2]\n"),
    F("unknown_fields", "api_contracts",
      "Probe is [body_keys, allowed_keys]. Valid iff no key in body_keys is outside "
      "allowed_keys AND required key 'id' is present. Return True iff valid.",
      "valid",
      [[["id", "name"], ["id", "name"]], [["id", "x"], ["id", "name"]],
       [["name"], ["id", "name"]], [["id"], ["id"]], [["id", "name", "z"], ["id", "name"]],
       [["id", "name"], ["name"]]],
      "valid = lambda p: set(p[0]) <= set(p[1])\n",
      "valid = lambda p: 'id' in p[0]\n",
      "valid = lambda p: 'id' in p[0] and set(p[0]) <= set(p[1])\n"),
    # ---------------- architecture ----------------
    F("interface_version_compat", "architecture",
      "Probe is [required_major, provided_major, provided_minor, min_minor]. Compatible "
      "iff major versions equal AND provided_minor >= min_minor.",
      "compat",
      [[1, 1, 3, 3], [1, 2, 3, 0], [1, 1, 2, 3], [0, 0, 0, 0], [2, 1, 5, 1], [1, 1, 4, 3]],
      "compat = lambda p: p[1] >= p[3]\n",
      "compat = lambda p: p[0] == p[1] and p[2] <= p[3]\n",
      "compat = lambda p: p[0] == p[1] and p[2] >= p[3]\n"),
    F("plugin_boundary", "architecture",
      "Probe is [from_pkg, to_pkg]. Core packages = {'core','domain'}; plugins = "
      "{'plugin_a','plugin_b'}. Import allowed iff from != to AND NOT (from in core and "
      "to in plugins).",
      "allowed",
      [["core", "plugin_a"], ["plugin_a", "core"], ["core", "domain"], ["plugin_a", "plugin_b"],
       ["domain", "core"], ["domain", "plugin_a"]],
      "allowed = lambda p: p[0] != p[1]\n",
      "allowed = lambda p: p[0] != p[1] and not (p[0] == 'core' and p[1] in ('plugin_a','plugin_b'))\n",
      "allowed = lambda p: p[0] != p[1] and not (p[0] in ('core','domain') and p[1] in ('plugin_a','plugin_b'))\n"),
    F("fanout_limit", "architecture",
      "Probe is [existing_deps_list, new_dep, limit]. Adding new_dep is allowed iff "
      "new_dep is not already in existing_deps AND len(existing_deps) < limit.",
      "can_add",
      [[["a"], "b", 2], [["a"], "a", 2], [["a", "b"], "c", 2], [["a", "b"], "c", 3],
       [[], "x", 1], [["a", "b", "c"], "d", 4]],
      "can_add = lambda p: p[2] > 0\n",
      "can_add = lambda p: len(p[0]) < p[2]\n",
      "can_add = lambda p: p[1] not in p[0] and len(p[0]) < p[2]\n"),
    F("optional_feature_guard", "architecture",
      "Process imports [module, feature_flag, enabled]. Import of a module is allowed "
      "iff feature_flag is None/empty OR enabled is True. Return True iff the FINAL "
      "import is allowed.",
      "last_allowed",
      [[["a", None, False]], [["a", "x", False]], [["a", "x", True]], [["a", "", False]],
       [["a", "x", True], ["b", "y", False]], [["a", "x", False], ["b", None, False]]],
      "last_allowed = lambda ops: True\n",
      "last_allowed = lambda ops: bool(ops[-1][2])\n",
      "last_allowed = lambda ops: (not ops[-1][1]) or bool(ops[-1][2])\n"),
    F("topo_order_valid", "architecture",
      "Probe is [edges, order]: edges are [a, b] dependencies (a must come before b). "
      "Order is valid iff every edge has index(a) < index(b). Return True iff valid.",
      "valid",
      [[[["a", "b"]], ["a", "b"]], [[["a", "b"]], ["b", "a"]], [[["a", "b"], ["b", "c"]], ["a", "b", "c"]],
       [[["a", "b"], ["b", "c"]], ["a", "c", "b"]], [[], ["a", "b"]], [[["a", "b"]], ["a", "c", "b"]]],
      "def valid(p):\n    edges, order = p\n    return True\n",
      "def valid(p):\n    edges, order = p\n    idx = {x: i for i, x in enumerate(order)}\n    return all(idx[b] <= idx[a] for a, b in edges)\n",
      "def valid(p):\n    edges, order = p\n    idx = {x: i for i, x in enumerate(order)}\n    return all(idx[a] < idx[b] for a, b in edges)\n"),
    # ---------------- parsing / bounds ----------------
    F("json_pointer_escape", "parsing_and_bounds",
      "A JSON pointer starts with '/' and may contain '~' only as '~0' or '~1'. "
      "Probe is a pointer string. Return True iff the pointer is valid.",
      "valid",
      ["/a/b", "/a~1b", "/a~2b", "/~0", "~0", "/~01"],
      "valid = lambda s: s.startswith('/')\n",
      "valid = lambda s: s.startswith('/') and '~' not in s\n",
      "valid = lambda s: s.startswith('/') and all(s[i] != '~' or s[i+1:i+2] in ('0','1') for i in range(len(s)))\n"),
    F("duplicate_json_keys", "parsing_and_bounds",
      "Probe is list of keys. Parsing is accepted iff ALL keys are unique (no duplicate "
      "keys anywhere; order does not matter). Return True iff accepted.",
      "valid",
      [["a", "b", "c"], ["a", "b", "a"], ["a", "a"], [], ["a", "b", "b"], ["x"]],
      "valid = lambda ks: True\n",
      "valid = lambda ks: all(ks[i] != ks[i+1] for i in range(len(ks)-1))\n",
      "valid = lambda ks: len(ks) == len(set(ks))\n"),
    F("nan_inf_guard", "parsing_and_bounds",
      "Probe is list of numbers. Accept iff ALL values are finite (neither NaN nor "
      "±inf). Return True iff accepted.",
      "valid",
      [[1.0, 2.0], [float('nan')], [float('inf')], [1.0, float('nan')], [0.0], [-float('inf')]],
      "valid = lambda xs: True\n",
      "valid = lambda xs: all(abs(x) <= float('inf') for x in xs)\n",
      "valid = lambda xs: all(x == x and abs(x) < float('inf') for x in xs)\n"),
    F("unicode_key_normalize", "parsing_and_bounds",
      "Probe is [keys, lookup]. Keys are normalized to NFC (unicodedata.normalize('NFC')); "
      "return True iff lookup (also normalized) equals any normalized key.",
      "match",
      [[["caf\u00e9"], "caf\u00e9"], [["cafe\u0301"], "caf\u00e9"], [["A"], "a"],
       [["\u00e9"], "e"], [["x", "cafe\u0301"], "caf\u00e9"], [["\u00c5"], "A\u030a"]],
      "import unicodedata\ndef match(p):\n    ks, lk = p\n    return lk in ks\n",
      "import unicodedata\ndef match(p):\n    ks, lk = p\n    return lk.lower() in [k.lower() for k in ks]\n",
      "import unicodedata\ndef match(p):\n    ks, lk = p\n    n = lambda s: unicodedata.normalize('NFC', s)\n    return n(lk) in [n(k) for k in ks]\n"),
    F("int64_bounds", "parsing_and_bounds",
      "Probe is list of values. Accept iff ALL are Python ints (not bool) and within "
      "signed 64-bit range: -2**63 <= x <= 2**63 - 1. Return True iff accepted.",
      "valid",
      [[0, 1], [2**63], [-2**63], [-2**63 - 1], [True], [2**63 - 1]],
      "valid = lambda xs: all(isinstance(x, int) and not isinstance(x, bool) for x in xs)\n",
      "valid = lambda xs: all(isinstance(x, int) and not isinstance(x, bool) and -(2**31) <= x < 2**31 for x in xs)\n",
      "valid = lambda xs: all(isinstance(x, int) and not isinstance(x, bool) and -(2**63) <= x <= 2**63 - 1 for x in xs)\n"),
]
