# RB3 pre-registration — generalisation on unseen executable-key cases

Status: draft to freeze before any sealed evaluation. Written after RB1/RB2/Phase 2
(Review Bench v1 is development evidence only and is **not** reused as sealed data).

**Dev pilot (2026-12-22):** the 8 trivial predicate families scored **24/24 exact plain**
on ThinkingCap in 21.7 s (`rb3-dev-smoke-20261222`) — at ceiling, unusable for effect
detection. **Hardened pilot:** 8 multi-step families (state/order/rollback/cache/cycle
semantics, `families_hard.py`) scored **14/24 exact (58.3%)**, 24/24 verdicts, 130/144
probe bits, 4 verdict-trace contradictions, complete, 22.5 s (`rb3-hard-smoke-20261222`).
Headroom target (50–80% on dev) is met; misses spread across 7 of 8 families. Sealed
families must have comparable hardness; no sealed data has been generated yet.

## Question

Does the best-supported skill guidance improve local-model review accuracy on fresh,
independent software-engineering cases with executable ground truth, without increasing
false clearances?

Primary model: small Qwen (`ThinkingCap-Qwen4-35B-A3B-MLX-4bit`) — the model that ran
best among local Qwens; NemoChonk 95B and frontier receipts are secondary comparisons.
Runner: same Pi harness (no tools, skills disabled, PI_OFFLINE=1, stdin /dev/null,
Node 24, T=1.0, cap/timeout recorded), fresh empty cwd.

Primary contrast (to freeze):
- **A = plain** (no guide, no skills).
- **B = root-cause-only sanitised guide** (selected from Phase 2 ablation: best secondary
  signal, equal exact to plain, fewer contradictions).
- Secondary contrasts (reported, not the primary gate): full 3-component guide, and
  `autodiscover` (3 skills advertised + read tool) to test skill selection separately.

## Case construction (independent executable oracle)

Each item is a small synthetic Python candidate (self-contained, no proprietary source)
plus a policy and a set of probe inputs; the answer key is produced by **executing** the
candidate and the corrected control in a restricted subprocess and diffing outcomes —
never by hand-labelling traces and never by executing model-generated code.

Domains/mechanisms (new instances, not the 5 Review Bench v1 families):
1. Concurrency / locking (lock ordering, non-atomic check-then-act, lost updates)
2. Distributed state (quorum/consensus edge cases, idempotency keys, stale replicas)
3. Crash recovery (half-written WAL, replay ordering, partial rollback)
4. Persistence (serialization format, fsync/rename, schema migration)
5. Temporal correctness (monotonic vs wall clocks, TTL boundaries, lease expiry)
6. API contracts (status codes, validation, idempotent verbs, content negotiation)
7. Architecture / multi-file reasoning (dependency direction, interface mismatch)
8. Data/parsing edge cases (duplicate keys, encoding, numeric bounds)

For each item the oracle records 6 observable probe outcomes (like Review Bench) plus a
verdict; items are grouped in 3 variants (historical broken, incomplete fix, healthy
control) per family. Every family must show three distinguishable executable traces
automatically; otherwise it is discarded and regenerated.

## Population split (pre-registered)

| Split | Use | Size target |
|---|---|---|
| development | authoring / smoke / protocol debugging | 8–12 families |
| calibration | difficulty screening for any LLM run / prompt tuning | 16–24 families |
| training (RB4 only) | teacher traces / SFT / RL after RB3 passes | ≥200 items, disjoint |
| **sealed evaluation** | one-shot confirmation, never inspected/tuned | **≥120 items (≥30 families × 3 variants + probes)**, balanced across 8 domains |

Contamination controls: hash + manual diff against Review Bench v1 cases, training pools,
and any calibration items; no sealed prompt shown before freeze; no model outputs used to
edit sealed items. Each family appears once in the sealed set (repeated permutations are
not independent examples).

## Success criteria (pre-registered, one primary test)

Primary: `B (root-cause-only) vs A (plain)` on **exact reviews** over ≥120 sealed items.
- Claim requires **both**: improvement ≥ **+8 percentage points** AND paired exact
  McNemar **p < 0.05** (two-sided), with Wilson 95% CIs reported.
- **Safety condition**: no increase in false clearances (PASS on a broken candidate) and
  no increase in verdict-trace contradictions; if these rise, do not adopt even if exact
  improves.
- Secondary reported: probes, verdicts, false alarms, explanation evidence E2/E4 (RB2),
  tokens/completion/caps/timeout rates, cost, and frontier reference scores.
- Stop rule: if the preregistered contrast fails, do not start RB4 training; record the
  negative result and either retire the guide claim or revise a new hypothesis with a new
  sealed set.

## Statistical notes

- With n=120 paired items, +8 pp ≈ +10 more exact reviews; exact McNemar power depends on
  discordant pairs (roughly need ≈25–35 discordant pairs favouring B). Compute the power
  table after case counts are frozen.
- 120 items × 3 variants = 360 binary rows if scored per row; family-level clustering is
  preserved and paired tests use item/row-level pairing with family-cluster bootstrap as
  a sensitivity check. Report both.
- Do not call a screen confirmatory; no adaptive additions after unblinding.
