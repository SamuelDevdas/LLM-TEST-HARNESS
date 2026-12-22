# Prompt improvement candidates (from RB1/RB2/Phase2/RB3 + MSRF)

All are hypotheses; screen on dev (families_hard), then one pre-registered
confirmation on a NEW sealed set (RB3 v1 sealed is spent and never reused).

## Review Bench guide v2
Motivated by:
- root-cause-only was the only component with positive secondary signals
  (ThinkingCap: 55/60 exact tie plain, probes 355/360 vs 350, contradictions 1 vs 2);
- verdict-trace contradictions / false clearances persisted in every arm
  (C569/U0-type: verdict PASS while own bits imply FAIL; RB3 sealed plain 2, root 12);
- format collapses: RB1 ThinkingCap guided attempt 1, RB3 sealed root-only packet 2
  (0/30 rows covered), tool-control 2 incomplete rounds.

v2 = `root-cause` + `consistency` + `format` (three short rules, no rituals, no
toolkit). Exact texts live in `msrf/review-bench/rb3/engine.py`
`GUIDE_COMPONENTS`:
- root: locate earliest guard that lets a wrong outcome through; challenge the fix.
- consistency: derive six bits, compare with policy; any violation ⇒ verdict MUST be
  FAIL; all match ⇒ PASS; never PASS when bits imply FAIL.
- format: exactly one line per ID and nothing else; all three `|` fields non-empty.

## Dev screen result (families_hard, same packet layouts, 4 paired rounds = 96 rows each)

- Round 0 looked positive: plain 14/24 vs consistency+format (cf) 20/24, guidev2
  (root+cf) 18/24.
- **4-round paired screen: plain 73/96 vs cf 73/96 exact — a tie.** cf did improve
  probe bits (553 vs 539/576) and format completeness (4/4 vs 3/4 complete rounds), but
  **increased contradictions 9 vs 6, false clearances 2 vs 0, false alarms 3 vs 1**.
  Per-round cf exact: [20,19,15,19]; plain: [14,15(incomplete),22,22].
- Conclusion: the single-round +6 lift was sampling noise; cf fails the exact + safety
  bar on dev. Do **not** author a new sealed set for cf as-is. If pursued, isolate
  `consistency` vs `format` separately with 4+ rounds, and set a hard rule that a rise
  in contradictions or false clearances rejects the prompt even if probes improve.
- Lesson: ±6–8 exact rows of round-to-round variance on 24 rows; never screen a prompt
  on one round (even on dev).

## Deterministic config screen (T=0 + thinking off) — rejected

4 rounds × 6 arms on dev-hard (96 rows/arm) at server settings temperature=0.0,
`enable_thinking=false` (original settings snapshotted and restored after):
plain 1/96 exact (2/4 complete rounds, 16 contradictions), consistency 2/96, format
8/96, consistency+format 3/96, witness 3/96 (0/4 complete), consistency+format+witness
9/96. Wall time ~5–7 s per run. Hidden thinking is essential for state simulation and
format compliance on this task; do not disable it. `witness` alone caused the most
format collapses. T=0 with thinking ON remains a separate untested variable.

## v3 review guide screen (4 paired rounds, thinking ON T=1.0, dev-hard)

Arms vs existing 4-round plain baseline (73/96 exact, 539/576 bits, 6 contra,
0 false clearances, 3/4 complete):

| Arm | Exact | Verdicts | Bits | Contra | False clear | Complete | Per-round exact |
|---|---:|---:|---:|---:|---:|---:|---|
| cfw (consistency+format+witness) | 74/96 | 93/96 | 552/576 | 9 | 2 | 4/4 | [14,17,20,23] |
| **cfws (+state)** | **84/96 (+11.5 pp)** | 92/96 | **563/576** | 5 | **3** | 4/4 | [18,22,22,22] |

`cfws` = consistency + format + witness + state (simulate literally in printed
order, update state, judge actual not intent, FINAL state, boundary check).
- First multi-round prompt gain over plain: +11 exact rows (84 vs 73), better bits
  (563 vs 539), fewer contradictions (5 vs 6), complete format 4/4 vs 3/4.
- **Safety flag:** 3 false clearances vs 0 plain, all in round 0 (temporal,
  architecture, persistence); other three rounds had none. Verdicts 92 vs 93.
- **Replication r4–7 FAILED to confirm:** plain 79/96 exact (3/4 complete) vs cfws
  76/96 (3/4 complete); bits 545 vs 552, contradictions 6 vs 6, false clearances 3 vs 5.
  Per-round diffs cfws−plain across rounds 0–7: [+4,+7,0,0,−4,0,−2,+3].
- Combined 8 rounds: plain 152/192 (79.2%) vs cfws 160/192 (83.3%), +4.1 pp, but
  false clearances 3 vs 8 (safety regression). **Reject cfws as-is**; do not build a
  sealed set for it. The r0–3 +11.5 pp was half-sample noise.

## What not to add
Mandatory phases/rituals (v4.1 hurt), long toolkits (v6.1 neutral/negative), extra
prose raising length (full GUIDE raised E1/E2/E4 citation rates but lowered exact
accuracy in RB2), automatic skill discovery (0/4 reads).

## MSRF math prompt
v5.1 (`msrf/prompts/msrf-v5.1.md`) already adds a 1500-token budget, literal recount
and units/constraints check — still untested. Before creating v7, test v5.1 on a fresh
reserved set; do not stack new rules on top without isolating the budget/recount
variable.
