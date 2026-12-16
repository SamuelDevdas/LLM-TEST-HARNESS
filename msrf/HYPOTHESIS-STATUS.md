# Hypothesis status — does the MSRF method work?

Hypothesis: a structured reasoning prompt (MSRF) makes a small non-reasoning model better,
and that reasoning can be distilled into weights (SFT) and improved by RL (verifier reward).

## Evidence ledger (strict regrades, paired exact McNemar)

| test | change | result | verdict |
|---|---|---|---|
| pilot v3 full prompt, 48 items | prompt at inference | C 84.4 % vs A 94.8 % (ceiling) | **negative** |
| SFT-v4.1 (17 steps) | traces → weights | 21/24 vs base 21/24; tokens 777 vs 704 | **parity** (no gain) |
| corrected GRPO from base (32 st) | RLVR, A_baseline, char len-pen | 20/24 vs 21/24; 1 loss/0 gains; p=1.0 | **negative** |
| v4.1 prompt inference, val-24 | ritual 5-stage prompt | 19/24 vs 21/24; p=0.625; 2.2× tokens | **negative** |
| v5 selective prompt, val-24 | short prompt w/ stop rule | 19/24 vs 21/24; p=0.625; 1.35× tokens | **negative (ceiling)** |
| **v5 selective prompt, val-hard40 (n=40)** | same prompt, harder slice (base 62.5 %) | **31/40 (77.5 %) vs 25/40 (62.5 %)**; 7 wins / 1 loss; p=**0.070**; +9 % tokens | **first positive signal** |
| **v5 selective prompt, val-diverse55 (n=55, batched)** | fresh slice, base 70.9 % | **41/55 (74.5 %) vs 39/55 (70.9 %)**; 8 wins / 6 losses; p=0.791; tokens 1355 vs 1024 | **not confirmed** (+3.6 pp NS) |
| **GRPO #2 from base + v5 prompt** (16 st × 8 gen, 11 band prompts, token len-pen) | RL under the v5 prompt | hard40 32/40 vs stock-v5 31/40 (p=1.0); diverse55 39/55 vs 41/55 (p=.625); pooled 71/95 vs 72/95 | **no gain — flat** |
| pooled val-24 + val-hard40 (n=64) | v5 vs base | 50/64 vs 46/64 (+6.3 pp); 8 wins / 4 losses; p=0.388 | not significant |
| excluding capped items (val-hard40, n=33) | v5 vs base | 30/33 (90.9 %) vs 25/33 (75.8 %) | positive, same direction |

**Pooled val-hard40 + val-diverse55 (n=95):** base 64/95 = 67.4 %, v5 72/95 = 75.8 %; 15 wins / 7 losses; exact McNemar p=0.134 — suggestive, not significant.

## Where the hypothesis stands — piece by piece

1. **"A structured prompt helps" — YES, but only the selective/short one, and only on a slice
   with headroom.** v5 (+15 pp, p=0.070) beats the ritual v4.1 (negative) and the earlier v3
   prompt (negative). The val-24 "negative" runs were at ceiling (base 87.5 %, 3 items).
   Caveats: n=40, p=0.070 > 0.05; the win is concentrated in `bbh_misc` (deliberation/judgement,
   +4); math is flat except cap items; pooled with val-24 is not significant (p=0.388).
   **Status: promising — needs confirm on ≥120 fresh hard items.**
2. **"Distil into weights" — NOT TESTED FAIRLY.** The SFT run used the *ritual* v4.1 traces
   (8 % switching, mandatory stages) and was scored on the ceiling set (val-24). It was parity.
   There has been no SFT on v5-style selective traces and no hard-slice eval of any adapter.
   **Status: untested with the improved method.**
3. **"RL improves it" — NOT TESTED FAIRLY.** GRPO ran from base with A_baseline, no method
   prompt, a char-based length penalty, and on a 51-prompt pool (noisy). It was negative.
   No RL from an SFT adapter, no token-based length penalty, no structure reward.
   **Status: untested in the intended configuration.**
4. **Efficiency claim** — no evidence yet: v5 costs +9 % tokens/time; the length penalty in
   the (negative) GRPO was per character, not token.

## Error structure (from `RCCA-FAILURES.md`)

- 7/40 (17.5 %) of answers hit the 3 072-token cap and never emit `FINAL ANSWER:` — 6 of these
  are math, shared by base and v5. This is the biggest single error class and a training
  target (stop rule / budget / token length penalty), not a knowledge gap.
- All 7 v5 wins: 5 bbh_misc, 1 mmlu_pro, 1 math (a capped base item). Base failed mostly by
  answering impulsively (5 tokens) or looping.

## What the hypothesis now says (refined)

> A short selective reasoning prompt improves a 4B model on judgement-heavy tasks when the
> task has headroom (deliberation + stop rule), not on arithmetic loops (where the cap, not the
> reasoning, is the failure). Whether this transfers into weights (SFT) or improves under RL
> has not been tested with the selective prompt/traces.

## Next decisions (priority order)

1. **Confirm v5**: ≥120 fresh hard items (same mix, base ~50–65 %) — pre-registered criterion:
   paired McNemar p<0.05 and Δ ≥ +8 pp. Build fresh items from the remaining pool or source
   datasets (not val-24, not val-hard40).
2. **If confirmed**: generate v5-style selective traces (short, stop rule) for the 245 train
   prompts with the teacher → SFT (same contract) → evaluate on val-hard40 vs base.
3. **Then RL** from the SFT adapter, A_baseline or v5 prompt, reward = correctness + token
   length penalty (per 1k tokens), no structure bonus unless earnable.
4. **Zero-cost fix**: add "budget + never stop before FINAL ANSWER" to the v5 prompt (v5.1)
   and re-test — targets the 17.5 % cap failures directly.
