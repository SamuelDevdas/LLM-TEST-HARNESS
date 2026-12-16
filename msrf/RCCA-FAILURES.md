# RCCA — wrong answers on val-hard40 (base vs v5)

**Purpose:** diagnose answer failures; this is a calibration-selected development screen, not a sealed confirmation set.

Source: `/tmp/pi/msrf-build/evalr-hbase.json` + `evalr-v5hard.json` (n=40, temp 0, thinking off, cap 3072), regraded from raw outputs. Historical raw extraction reported base 25/40 and v5 31/40. **Cap-safe score:** any output at cap with no explicit `FINAL ANSWER:` or `\\boxed{}` is treated as no completed answer, even if a fallback parser finds a number/letter.

- Base: **25/40 = 62.5 %** (7 capped; none received fallback credit).
- v5: **30/40 = 75.0 %** (7 capped; one false pass removed: `knowledge_mmlu_pro_047`, fallback letter from unfinished reasoning).
- Paired: **7 wins / 2 losses**, exact McNemar **p=.180**. Raw uncapped-aware claim was 7/1, p=.070; that overstated the evidence.
- Uncapped-only diagnostic: 25/33 base vs 30/33 v5. Useful diagnostic, but not a replacement for total within-budget success.

## Category view (cap-safe)

| category | n | base | v5 | reading |
|---|---:|---:|---:|---|
| math_competition | 19 | 12 | 13 | roughly flat; shared long-enumeration/cap failures dominate |
| bbh_misc | 12 | 5 | 9 | strongest observed benefit: deliberation/semantic judgement |
| knowledge_mmlu_pro | 5 | 4 | 4 | raw v5 5 included one capped fallback false pass |
| logic_deduction | 3 | 3 | 3 | no change |
| counting | 1 | 1 | 1 | no change |

## Failure taxonomy

1. **Termination/cap — 7/40 for each model.** Six are long math; both reach 3072 tokens without an explicit final answer. Examples: math_016, math_030, math_012, math_074, math_013, math_026. This is a budget/stop failure; do not label it simply “wrong reasoning.” For all capped outputs, preserve `capped`, inspect whether a clear final answer appeared before cutoff, and never award via `fallback_last_number` / fallback option parsing alone.
2. **Subjective semantic/knowledge judgement.** BBH items include puns, plausibility and pronoun reference. Example `bbh_misc_022` (“talking heads”) v5 chooses C; expected A (“stalking heads”). Some rationales are plausible despite conflicting with the dataset label; these need human adjudication before claiming a reasoning failure.
3. **Base impulsiveness, fixed by v5 in some items.** `bbh_misc_054` got a 5-token `Yes` (expected No); v5 spent 238 tokens and correctly answered No. Similar improvements: `bbh_misc_012`, `043`, `044`.
4. **List omission / representation errors.** `bbh_misc_030` alphabetical sort: base ran to cap mid-list; v5 completed. Another list output (`bbh_misc_027` on diverse55) omitted “glance” despite claiming the list was complete. “I checked” is not proof of an independent check.

## Five Whys

| Why | Finding |
|---|---|
| Why do many arithmetic items fail? | The model produces long case enumeration, reaches the output cap, and omits an explicit answer. |
| Why did the old metric sometimes pass a truncated trace? | Fallback extraction accepted the last number/letter/answer phrase from unfinished reasoning. |
| Why did v5 appear stronger than the cap-safe result? | One capped MMLU-Pro response got lucky fallback credit; cap was not in the primary score. |
| Why are semantic misses hard to interpret? | Exact-answer labels encode one target even for subjective BBH puns/plausibility; no human adjudication. |
| Root cause | **The evaluation contract did not model “answer completed within budget” and did not flag subjective labels.** The prompt is only one factor; data, stopping, inference and grading all affect the observed score. |

## Corrective actions

1. **Implemented:** eval outputs store `capped`; `stats.py` and `make_review.py` regrade raw output and invalidate capped rows that have no explicit final/boxed answer; reports show cap count/badge. Keep capped count separate.
2. **Prompt hypothesis:** v5.1 adds a soft budget, explicit answer-before-stop, re-read/recount/units. It is not a hard decoding cap and must be screened as one variable before use.
3. **Data:** human-adjudicate subjective BBH labels; quarantine items with ambiguous/incorrect key from confirmatory accuracy claims.
4. **Reasoning claims:** score process quality separately with a blind rubric; exact final-answer accuracy cannot prove lateral/higher-dimensional reasoning.
5. **Confirm:** use untouched items reserved before calibration or prompt iteration; current calibration-derived hard40/diverse55 remain development screens.

## Verdict

v5 may reduce impulsive errors on some BBH judgement tasks, but cap-safe gain on this screen is **+5/40, p=.180**, not the prior +6/40, p=.070. Most math caps are shared; one apparent v5 MMLU gain was a truncated fallback false pass. Treat v5 as a candidate, not a proven reasoning method.
