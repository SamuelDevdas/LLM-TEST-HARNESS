# Gate 7 — SFT before/after (val-24, strict verifier)

**Protocol:** val-24 = 24 held-out items from the train pool (disjoint from the sealed 48).
Prompt = condition A (`query` + `Give your final answer on its own line as: FINAL ANSWER: <answer>`),
temperature 0, `enable_thinking=False`, max_tokens 3072, chat template via mlx_lm (same for all models).

## Results

| model | accuracy | mean time/item | median time | mean output tokens |
|---|---|---|---|---|
| **base** Qwen3.5-4B | **21/24 = 0.875** | 14.1 s | 11.6 s | 704 |
| SFT-60 (60 steps, 3.6 ep, lr 2e-4, 269 rows) | **15/24 = 0.625** | 10.5 s | 9.9 s | 427 |
| SFT-1ep (E1: 17 steps, 1.1 ep, lr 1e-4, 245 rows) | **21/24 = 0.875** | 16.8 s | 10.7 s | 687 |

Adapters: `/tmp/pi/msrf-build/sft-qwen35-4b` (60-step, avg loss 0.50) and `/tmp/pi/msrf-build/sft-v2-1ep`
(1-epoch, avg loss 0.92). Eval logs: `evalr-{base,sft60,sft1ep}.json`.

**Strict verifier note:** the first scoring pass used a raw-output text fallback (expected word found
anywhere in the response). It false-passed two Yes/No answers where the reasoning mentioned both
words (e.g. expected `Yes`, answer `No`, reasoning contained "yes"). `grader.mjs` / `rewards.py`
now compare only the extracted final answer → recomputed numbers above. The loose numbers were
base 0.917 / sft60 0.708 / sft1ep 0.875.

## Head-to-head flips (base → model, strict)

- **SFT-60:** 6 base-pass → fail, 0 fail → pass. Regression.
- **SFT-1ep:** 2 base-pass → fail (`math_competition_039`: 10→11; `math_competition_040`: 170→209967),
  2 base-fail → pass (`math_competition_003`: 648→432 ✓; `bbh_misc_076` translation-error item).
  Net 0 — **parity with base**.

## What this shows

- **60-step SFT (3.6 epochs) hurts a lot** — overfit to 269 traces + trains the MSRF style that
  the pilot already showed is harmful (C 84.4 % vs A 94.8 %). Outputs collapse to ~430 tokens.
- **1-epoch SFT (corrective E1) repairs the regression** (0.875 = base) but delivers **no accuracy
  gain**; time/tokens also similar to base (16.8 s / 687 tok vs 14.1 s / 704 tok).
- Conclusion: **SFT on the teacher MSRF traces is neutral at best.** Not a win for the hypothesis;
  RL (GRPO) with the verifier as reward is the remaining test (Gate 8).

## Example questions (before → after, SFT-1ep)

| expected | base answer | SFT-1ep answer | result |
|---|---|---|---|
| `math_competition_039` → 10 | 10 ✓ | 11 ✗ | regressed |
| `math_competition_040` → 170 | 170 ✓ | 209967 ✗ | regressed |
| `math_competition_003` → 432 | 648 ✗ | 432 ✓ | improved |
| `bbh_misc_076` → A | D ✗ | (passed) ✓ | improved |
| `abductive_causal_001` → Yes | No ✗ | No ✗ | both wrong (grader bug fixed) |

Raw answers are in `/tmp/pi/msrf-build/evalr-{base,sft1ep}.json` (`rows[].out`).
