"""Development families for RB3 engine (executable oracle). One per domain.

These are authoring/dev cases only — never the sealed evaluation set.
Each variant is authored fixture code executed by the oracle to derive the answer key.
"""

FAMILIES = [
    {
        "id": "concurrency_lock_order",
        "domain": "concurrency",
        "policy": ("A thread holding lock `held` may acquire lock `req` only when req is "
                   "strictly greater than held (ascending lock order); self-reacquisition "
                   "or descending/equal order is forbidden. Return True iff acquisition "
                   "is allowed."),
        "probes": [[1, 2], [2, 1], [1, 1], [0, 3], [5, 4], [3, 5]],
        "variants": [
            {"fn": "acquire", "code": "def acquire(held, req):\n    return held != req or held == req\n"},
            {"fn": "acquire", "code": "def acquire(held, req):\n    return req > held or req == 1\n"},
            {"fn": "acquire", "code": "def acquire(held, req):\n    return req > held\n"},
        ],
    },
    {
        "id": "distributed_quorum",
        "domain": "distributed_state",
        "policy": ("Commit is allowed iff the number of DISTINCT acknowledging nodes is at "
                   "least `quorum` AND `quorum` is a strict majority of `total` "
                   "(quorum*2 > total). Duplicate acks count once. Return True iff commit "
                   "is allowed."),
        "probes": [[["a"], 3, 1], [["a", "a"], 2, 2], [["a", "b"], 3, 2],
                   [["a", "b", "c"], 3, 2], [["a", "a", "b"], 3, 2], [["a"], 2, 1]],
        "variants": [
            {"fn": "allow", "code": "def allow(acks, total, quorum):\n    return len(acks) >= quorum\n"},
            {"fn": "allow", "code": "def allow(acks, total, quorum):\n    return len(set(acks)) >= quorum\n"},
            {"fn": "allow", "code": "def allow(acks, total, quorum):\n    return len(set(acks)) >= quorum and quorum * 2 > total\n"},
        ],
    },
    {
        "id": "crash_recovery_replay",
        "domain": "crash_recovery",
        "policy": ("A replayed log record `op_id` may be applied only when it is exactly "
                   "the next operation (`op_id == last_applied + 1`). Duplicates, gaps and "
                   "stale records must be skipped. Return True iff the record should be "
                   "applied."),
        "probes": [[2, 1], [1, 1], [3, 1], [1, 0], [0, 0], [5, 4]],
        "variants": [
            {"fn": "apply", "code": "def apply(op_id, last_applied):\n    return op_id >= last_applied\n"},
            {"fn": "apply", "code": "def apply(op_id, last_applied):\n    return op_id != last_applied\n"},
            {"fn": "apply", "code": "def apply(op_id, last_applied):\n    return op_id == last_applied + 1\n"},
        ],
    },
    {
        "id": "persistence_atomic_write",
        "domain": "persistence",
        "policy": ("A write of generation `write_gen` over durable generation `current` may "
                   "commit only if `write_gen == current + 1` AND the directory entry was "
                   "fsynced (`fsynced` True). Return True iff the write may commit."),
        "probes": [[1, 2, True], [1, 2, False], [1, 1, True], [1, 3, True],
                   [0, 1, True], [0, 1, False]],
        "variants": [
            {"fn": "may_commit", "code": "def may_commit(current, write_gen, fsynced):\n    return write_gen == current + 1\n"},
            {"fn": "may_commit", "code": "def may_commit(current, write_gen, fsynced):\n    return write_gen >= current and fsynced\n"},
            {"fn": "may_commit", "code": "def may_commit(current, write_gen, fsynced):\n    return write_gen == current + 1 and fsynced\n"},
        ],
    },
    {
        "id": "temporal_lease_validity",
        "domain": "temporal",
        "policy": ("A lease issued at `issued` with duration `ttl` is valid at time `now` "
                   "iff issued <= now < issued + ttl (half-open interval). Return True iff "
                   "the lease is valid."),
        "probes": [[10, 10, 5], [15, 10, 5], [16, 10, 5], [9, 10, 5], [12, 10, 2],
                   [14, 10, 5]],
        "variants": [
            {"fn": "valid", "code": "def valid(now, issued, ttl):\n    return now <= issued + ttl\n"},
            {"fn": "valid", "code": "def valid(now, issued, ttl):\n    return issued <= now <= issued + ttl\n"},
            {"fn": "valid", "code": "def valid(now, issued, ttl):\n    return issued <= now < issued + ttl\n"},
        ],
    },
    {
        "id": "api_idempotency_cache",
        "domain": "api_contracts",
        "policy": ("Only unsafe methods POST and PUT may be served from an idempotency "
                   "cache, and only when an Idempotency-Key header is present AND that key "
                   "was already seen. GET never uses this cache. Return True iff the "
                   "request is served from cache."),
        "probes": [["POST", True, True], ["POST", True, False], ["POST", False, True],
                   ["GET", True, True], ["PUT", False, True], ["PUT", True, True]],
        "variants": [
            {"fn": "from_cache", "code": "def from_cache(method, has_key, seen_key):\n    return method in ('POST', 'PUT') and seen_key\n"},
            {"fn": "from_cache", "code": "def from_cache(method, has_key, seen_key):\n    return seen_key and has_key\n"},
            {"fn": "from_cache", "code": "def from_cache(method, has_key, seen_key):\n    return method in ('POST', 'PUT') and has_key and seen_key\n"},
        ],
    },
    {
        "id": "architecture_layer_direction",
        "domain": "architecture",
        "policy": ("Layers api=0, service=1, domain=2 may import only a strictly higher "
                   "numbered layer (api->service/domain, service->domain). Same-layer, "
                   "downward, or unknown layers are forbidden. Return True iff the import "
                   "is allowed."),
        "probes": [["api", "service"], ["service", "api"], ["domain", "infra"],
                   ["service", "domain"], ["api", "domain"], ["domain", "domain"]],
        "variants": [
            {"fn": "allowed", "code": ("def allowed(importer, imported):\n"
                                       "    R = {'api': 0, 'service': 1, 'domain': 2}\n"
                                       "    return importer in R and imported in R and importer != imported\n")},
            {"fn": "allowed", "code": ("def allowed(importer, imported):\n"
                                       "    R = {'api': 0, 'service': 1, 'domain': 2}\n"
                                       "    return R.get(importer, 0) <= R.get(imported, 0)\n")},
            {"fn": "allowed", "code": ("def allowed(importer, imported):\n"
                                       "    R = {'api': 0, 'service': 1, 'domain': 2}\n"
                                       "    return importer in R and imported in R and R[importer] < R[imported]\n")},
        ],
    },
    {
        "id": "parsing_strict_int_bounds",
        "domain": "parsing_and_bounds",
        "policy": ("Accept `x` only if it is a Python int (NOT bool), and 0 <= x <= 150. "
                   "Floats, numeric strings, booleans and out-of-range values are rejected. "
                   "Return True iff accepted."),
        "probes": [[0], [150], [151], [-1], [True], ["42"]],
        "variants": [
            {"fn": "accept", "code": "def accept(x):\n    return isinstance(x, (int, float)) and 0 <= x <= 150\n"},
            {"fn": "accept", "code": "def accept(x):\n    return isinstance(x, int) and not isinstance(x, bool) and 0 <= x <= 200\n"},
            {"fn": "accept", "code": "def accept(x):\n    return isinstance(x, int) and not isinstance(x, bool) and 0 <= x <= 150\n"},
        ],
    },
]
