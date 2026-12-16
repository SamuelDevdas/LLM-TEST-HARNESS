# RCCA — wrong answers on val-hard40 (base vs v5 prompt)

Source: `/tmp/pi/msrf-build/evalr-hbase.json`, `evalr-v5hard.json` (n=40, temp 0, thinking off,
max 3072, strict regrade). Base 25/40 (62.5 %), v5 31/40 (77.5 %); 7 wins / 1 loss / 8 both
wrong / 24 both right. McNemar p = 0.070.

## Where the errors are

| category | n | base | v5 | note |
|---|---:|---:|---:|---|
| math_competition | 19 | 12 | 13 | 6 of 7 capped items are math; cap is the error |
| bbh_misc | 12 | 5 | 9 | **+4 — where v5 mostly wins** |
| knowledge_mmlu_pro | 5 | 4 | 5 | +1 |
| logic_deduction | 3 | 3 | 3 | — |
| counting | 1 | 1 | 1 | — |

**Excluding capped items (n=33): base 25/33 = 75.8 %, v5 30/33 = 90.9 %.** The cap eats the
same 7 items for both; outside it the v5 prompt is +15 pp.

## Failure taxonomy

1. **Cap / non-termination (7/40 = 17.5 % both models; 6 shared math items).** Both write
   3 072 tokens of looping derivation and never emit `FINAL ANSWER:`; the verifier then reads a
   random last number (`fallback_last_number`). This is a stopping failure, not a knowledge gap.
   Examples: math_016 (base 5→v5 3, expected 1), math_030 (expected 6), math_012, math_074,
   math_013, math_026, mmlu_pro_047. **The v5 prompt's stop rule was not strong enough.**
2. **Judgement / world-knowledge errors (3 both-wrong + 1 loss).**
   - `bbh_misc_051` "Ben Simmons was called for the goal tend" → expected Yes (goaltending is a
     basketball term); both answer No because they read "goal tend" as a soccer phrase.
   - `bbh_misc_019` humorous edit of "blade runner" → expected B "blade ruiner"; base C, v5 A.
   - `bbh_misc_022` "talking heads" → expected A "stalking heads"; v5 C (only loss).
   These are semantic/pun judgements, not arithmetic.
3. **Premature answer (base only):** `bbh_misc_054` answered in 5 tokens with no analysis
   (`FINAL ANSWER: Yes`, expected No); v5 spent 238 tokens and got it right. Same pattern for
   `bbh_misc_043`, `bbh_misc_044`, `bbh_misc_012` — base jumped, v5 checked.

## Wins (7): what the prompt bought

5 of 7 wins are `bbh_misc` (deliberation on judgement items), 1 mmlu_pro, 1 math
(`math_075`: base hit the cap without an answer, v5 solved in 2 457 tokens).
`bbh_misc_030` (alphabetical sort): base hit the cap mid-list (3 054 tok), v5 finished (602 tok).
So the prompt mainly fixes **impulsiveness and formatting/termination**, not math reasoning.

## Five whys

| Why | Finding |
|---|---|
| Why are 6 math items wrong for both? | They hit 3 072 tokens and never answer. |
| Why do they loop? | The prompt has no explicit token budget; v5's "stop when checked" is soft. The model re-derives cases and check-steps. |
| Why does the eval accept a bad extraction? | `fallback_last_number` reads the last number of an unfinished trace (a 3 072-token truncated output), so a broken answer can accidentally pass or get a random value. |
| Why do judgement items fail? | Domain idiom/pun knowledge, not a procedure the prompt can fix. |
| Root cause | **No budget/termination contract** in prompt or data, and the verifier silently grades truncated traces; the model is not trained to stop. |

## Corrective actions (cheap → expensive)

1. **Add a hard budget line to the prompt** (v5.1): “You have ≈1500 tokens. If you are stuck,
   give your best answer with `FINAL ANSWER:` — never stop without it.” Re-run val-hard40.
2. **Eval hygiene:** record `finish_reason`/capped; report accuracy **excluding capped** and
   **capped rate** separately; never let `fallback_last_number` count on a capped row.
3. **Training data/reward:** teach termination — SFT traces that end in FINAL ANSWER within
   budget; RL with token-based length penalty (not chars) and a bonus for *answering* (not only
   correct answer) so it learns to stop before the cap.
4. **Raise the cap for the 7 capped items only** (e.g. 6144) to measure whether they are solvable
   at all — tells us whether stop-rule failures are fixable or just hard.
5. **Study the 3 judgement misses** (BBH idiom items) as candidate training data — they are
   knowledge, so SFT/RL will not fix them unless deliberately included.
6. **Do not tune on bbh_misc alone:** the v5 gain is concentrated there; math stayed ~flat apart
   from cap items.

## Verdict

v5 improves judgement/termination cases (+15 pp overall; +15 pp excluding cap) but leaves a
common **cap/termination failure (17.5 % of items)** — the biggest remaining lever and one that
training (data + reward) can attack directly.
