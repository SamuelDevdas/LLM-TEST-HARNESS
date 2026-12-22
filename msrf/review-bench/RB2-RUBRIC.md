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

## Reward construction for Phase 4 (from these checks)
Reward only if trace+verdict pass executable checks; subtract for:
false clearance, contradiction (E5), and explanation-evidence failure on FAIL rows (E2).
Never pay for a correct label paired with an invalid rationale.
