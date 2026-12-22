# Constraint-prompt playbook (the formula we can actually infer)

## The recipe (repeatable evaluation loop)

1. **Executable oracle first.** For every task item, derive the answer key by running
   code/tests, never hand labels or an LLM judge. Freeze hashes before evaluation.
2. **Calibrate difficulty on a separate split** so plain baseline is ~50–80%. Ceilings
   (24/24, 93%) kill power; floors hide effects.
3. **Build a failure taxonomy** from plain runs: wrong verdict vs wrong evidence bits,
   contradiction (verdict disagrees with own evidence), format failure, explanation
   evidence missing. Count each per family/round.
4. **Derive ONE short constraint rule per failure class.** Rules are constraints on
   how to compute/check/output, not knowledge or rituals. Candidate rule families:
   - **Consistency**: verdict must follow from own evidence.
   - **Witness**: cite a concrete printed input/probe that breaks policy.
   - **Format**: exact line/schema, all fields non-empty, no prose.
   - **State**: simulate literally in printed order, track state, judge actual not
     intent, report final state.
   - **Boundary**: equality, inclusive/exclusive, caps, last-item checks.
   - **Recompute/verify**: independent recomputation before final answer.
   Each rule has: `name → target_failure → exact prompt text → metric → expected direction`.
5. **Paired multi-round dev screens.** Same packet layouts (seed per round), both arms
   on identical rows, ≥4 rounds, report per-round exact/bits/contradictions/false
   clearances/format completeness. Add a **sham rule** of similar length to control for
   prompt length/priming. Never trust one round (observed ±6–8 rows on 24).
6. **Replication gate.** A gain must repeat on fresh round seeds or fresh families;
   otherwise it is half-sample noise (happened to v3: +11.5 pp then −3.1 pp).
7. **Safety gate.** Reject if false clearances or contradictions rise, even if exact
   or bits improve.
8. **Fresh sealed confirmation** only after multi-round + replication + safety pass;
   never reuse a spent sealed set; then one-shot pre-registered test with paired
   McNemar/Wilson CIs.
9. **Only then combine rules or train.** Prompt length is a cost: every long guide
   tested (v4.1, full dev/root/blind, v6.1) lost accuracy; keep rules short and few.

## What we know about the "prompt formula"

There is no discovered magic wording. What generalizes is the **constraint shape**:

> `rule = failure_mode → mechanical check on evidence/output → measurable metric`

and the **evidence shape**:

> `claim requires executable oracle + fresh sealed data + paired rounds + safety gate`

Rule library status (all at 192 dev rows across 8 rounds where paired):
- consistency+format: tie exact, more contradictions/fc → reject as-is.
- consistency+format+witness: tie exact, more contradictions/fc → reject as-is.
- consistency+format+witness+state (v3): +4.1 pp combined, 8 rounds, but gain did not
  replicate across half-seeds and false clearances 8 vs 3 → reject as-is.
- thinking-off/T=0: collapse (1–9/96) → reject.

## Extrapolating next rules (generator)

For any new failure class from the taxonomy, fill:
`If [failure signature], then [short procedural constraint], measured by [metric].`
Examples still untested under normal thinking-on:
- **Recompute**: "Simulate each probe once more from scratch; if it disagrees, use the
  second result." → metric: bit errors, exact; risk: tokens/time.
- **Witness-must-differ**: "The cited probe must be one whose actual result differs
  from the policy; do not cite a matching probe." → metric: RB2 E2/E4.
- **Strict-AND**: "PASS only when all six bits match; if any bit is uncertain, mark FAIL
  and name it." → metric: false clearances vs false alarms trade-off.
- **Case-level ambiguity audit**: recurring misses in `persistence_manifest_crash:1`
  and `crash_recovery_txn_wal:2` across all arms may be ambiguous policy/oracle wording
  rather than a model failure; inspect before adding prompt rules.

## Documentation to keep per iteration
- rule text + hash, failure target, paired metrics table, per-round diffs, safety
  table, decision (keep/reject), evidence paths, manifest hash for sealed sets.
