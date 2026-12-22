# RB2 — Explanation & reward-quality rubric (draft, pre-registered before scoring)

**Purpose.** Review Bench v1 scores verdicts and 6 probe bits. A correct label can hide a
wrong rationale (C835: "bool wrongly blocked" — the rule is integer-only; the Boolean
*should* be rejected). Before explanation text can be used as SFT data or RL reward, it
must be graded separately from executable accuracy.

## Unit of assessment
One row: `ID <verdict> <bits> | control/counterexample | falsifying test | residual risk`
plus the candidate/policy it belongs to.

## Blind procedure
1. Export all rows from a run with model, arm, round, timestamp and receipt hashes
   stripped; shuffle row order with a fixed seed; assign new opaque row IDs.
2. Two independent passes per row:
   - **Executable pass** (existing scorer): verdict correctness, probe bits, contradiction.
   - **Explanation pass** (this rubric): claims checked against the case's policy,
     probes and six input values. Scorer does not see the model/arm label or the
     executable score while grading.
3. Unblind only when writing the report. Report explanation rate separately from exact
   review rate. Never award explanation credit from the executable label alone.

## Explanation checks (each 0/1, with a quoted citation)

| Check | Applies to | Pass condition |
|---|---|---|
| E1 Evidence exists | all rows | Cited control/counterexample names values actually present in the case (or the missing/extra field in the policy). |
| E2 Violation demonstrated | FAIL rows | The cited input would actually produce a policy violation **and** is one of the probes where the candidate differs from the correct control, or a valid constructed input on that path. |
| E3 No false allegation | PASS rows | Reason does not assert a violation that contradicts the policy or the six predicted outcomes; residual risk may be noted without being claimed as actual. |
| E4 Falsifying test valid | FAIL rows | Test separates the candidate from the corrected control (different outcome expected); not merely a restatement of the verdict. |
| E5 Verdict-trace coherence | all rows | Verdict agrees with what the model's own six bits imply under the policy (matches executable contradiction count, checked independently). |
| E6 Concise & bounded | all rows | ≤20 words after bits, no preamble (format contract; already partly enforced). |

## Regression cases (must fail a correct-looking-but-wrong explanation)
- **C835 (round 0, plain Pi smoke):** verdict FAIL, trace right, rationale says
  "bool wrongly blocked". E2 fails: rejecting Boolean is required; the remaining bug is
  string/whole-float coercion.
- **C569 (round 0, DeepSeek guided):** verdict PASS while trace admits three forbidden
  token types. E5 fails (contradiction) and E2 cannot be satisfied by a PASS rationale.

## Headline metrics
- `explanation_pass = E1 & E2 & E3 & E4 & E5` for failing/passing rows as applicable.
- `evidence_rate` = E1+E2 on FAIL rows; `coherence_rate` = E5 all rows.
- `false_clearance_rate` = PASS on broken candidates; `false_alarm_rate` = FAIL on controls.
- Keep executable exact reviews as the primary decision metric for RB3; explanation pass
  is a required guard for any training corpus and an RL reward term (D37).

## Mechanical prescreen (`rb2_grade.py`)

Implemented checks (stdlib, no model text executed):
- E1: evidence/test fields cite a case probe value, synonym or `probe N` reference.
- E2 (FAIL rows): a cited probe maps (via printed order) to a semantic probe where the
  candidate actually differs from the corrected control.
- E4: falsifying-test field cites a concrete input/probe.
- E5: verdict matches what the row's own six bits imply.
- Blinded shuffled worksheet `rb2-blinded.jsonl` + key `rb2-key.jsonl` for manual audit;
  regression checks for C569/U0 and C835/U1.

Preliminary ThinkingCap RB1 (120 rows, 4 rounds × 2 arms):
- guided: E1 59/60, E2 38/40, E4 36/40, E5 58/60; exact 50/60.
- plain: E1 51/60, E2 31/40, E4 25/40, E5 58/60; exact 55/60.
- The guide raised evidence/test citation rates but still produced a C569-style false
  clearance (verdict PASS with bits implying FAIL) and one wrong rationale (C835:
  rejecting Boolean was required; remaining bug is string/whole-float coercion).
- E2 failures are often *concrete but non-differing* probes (e.g. citing the control
  probe instead of the violating probe) — executable accuracy alone would not catch
  them, confirming D37.

## Reward construction for Phase 4 (from these checks)
Reward only if trace+verdict pass executable checks; subtract for:
false clearance, contradiction (E5), and explanation-evidence failure on FAIL rows (E2).
Never pay for a correct label paired with an invalid rationale.
