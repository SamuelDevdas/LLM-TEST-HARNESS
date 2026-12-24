# Hypothesis status — does the MSRF method work?

> **Scope note (24 Dec 2026).** This status is for the MSRF math/reasoning prompt + Qwen3.5-4B transfer. Separate work: Review Bench RB1–3 (`msrf/RB-LEDGER.md`, prompt v4 external CRUXEval gain, root-only sealed failure) and 4B QLoRA on oracle-verified CRUXEval examples (prompt-free transfer proved on held-out CRUXEval: +7.5 pp, 3 seeds p<.05, sham 1.25%; `msrf/FINETUNE-4B-E2E.md`). Neither proves MSRF v5 weight transfer.

Original broad hypothesis: a structured reasoning **system prompt** makes a small non-reasoning model better; SFT/RL can transfer the method into weights.

Current narrow test: does a short selective instruction, shown to Qwen3.5-4B (a hybrid reasoning model), improve exact-answer performance? Process-quality, system-role, non-reasoning-model, SFT-transfer, and RL-scaling claims are separate and still unproven.

## Evidence ledger (strict regrades, paired exact McNemar)

| test | change | result | verdict |
|---|---|---|---|
| pilot v3 full prompt, 48 items | prompt at inference | C 84.4 % vs A 94.8 % (ceiling) | **negative** |
| SFT-v4.1 (17 steps) | traces → weights | 21/24 vs base 21/24; tokens 777 vs 704 | **parity** (no gain) |
| corrected GRPO from base (32 st) | RLVR, A_baseline, char len-pen | 20/24 vs 21/24; 1 loss/0 gains; p=1.0 | **negative** |
| v4.1 prompt inference, val-24 | ritual 5-stage prompt | 19/24 vs 21/24; p=0.625; 2.2× tokens | **negative** |
| v5 selective prompt, val-24 | short prompt w/ stop rule | 19/24 vs 21/24; p=0.625; 1.35× tokens | **negative (ceiling)** |
| v5 on val-hard40 (legacy serial) | prompt vs baseline | cap-safe 30/40 vs 25/40; calibration-selected | exploratory only |
| **v5 vs A_baseline, val-hard40 matched batch (n=40)** | only prompt text changes; same runner/model/cap/sampler | **31/40 vs 26/40**, 7 wins / 2 losses, p=.180; 5 capped each | positive direction, not significant; development screen only |
| **v5 selective prompt, val-diverse55 (n=55, batched)** | calibration-exposed development slice, base raw 70.9 % | cap-safe **40/55 vs 38/55**, 8 wins / 6 losses, p=.791 (raw extraction 41/55 vs 39/55) | not confirmed (+3.6 pp cap-safe) |
| **GRPO #2 from base + v5 prompt** (16 st × 8 gen, 11 band prompts, token len-pen) | RL under the v5 prompt | cap-safe diverse55 **38/55 vs stock-v5 40/55** (p=.625); matched hard40 **31/40 vs 31/40** (p=1.0) | no observed gain |
| **v6.1 longer trigger/toolkit prompt** | prompt only, compared with v5 | cap-safe diverse55 **38/55 vs v5 40/55** (3 wins / 5 losses, p=.727); matched hard40 **28/40 vs v5 31/40** (5 losses / 2 gains, p=.453) | no benefit |
| pooled val-24 + val-hard40 (n=64) | v5 vs base | legacy raw cached counts; superseded by cap-safe regrade | not confirmatory |
| cap-safe scoring (val-hard40) | fallback extraction from capped traces is invalidated unless explicit final/boxed answer exists | base 25/40; v5 30/40; 7 wins / 2 losses; p=.180 | weak screen signal; cap count also reported |

**Pooled val-hard40 + val-diverse55 (n=95, cap-safe):** base **63/95 = 66.3 %**, v5 **70/95 = 73.7 %**; 15 wins / 8 losses; exact McNemar **p=.210** — weak signal, not significant. Raw fallback extraction (72 vs 64) overcounted capped outputs.

## Fresh RCA caveat — construct and comparison validity

See `msrf/RCCA-THESIS.md`. The original claim combines prompt effect, human-like process quality,
SFT transfer, RL improvement, and cross-domain generality; these are separate hypotheses. The old
serial-vs-batch hard40 comparison changed 3/40 labels on identical prompts; the matched batch matrix
is now complete. v5 screens remain calibration-selected; v5/v6.1 are user-message wrappers, and
Qwen3.5-4B is hybrid reasoning even with `enable_thinking=False`. Cap-safe pooled p=.210, not confirmation.

## Where the hypothesis stands — piece by piece

1. **"A prompt can help" — plausible, not established.** Matched hard40 batch: v5 31/40 vs baseline
   26/40 (+5, 7 wins/2 losses, p=.180); diverse55 cap-safe v5 40/55 vs baseline 38/55 (p=.791).
   Pooled cap-safe +7/95, p=.210. Direction is positive but the screens were calibration-selected
   and underpowered. **Status: not confirmed; need a preregistered untouched holdout.**
2. **"Distil into weights" — NOT TESTED FAIRLY.** The SFT run used the *ritual* v4.1 traces
   (8 % switching, mandatory stages) and was scored on the ceiling set (val-24). It was parity.
   There has been no SFT on v5-style selective traces and no hard-slice eval of any adapter.
   **Status: untested with the improved method.**
3. **"RL improves v5" — TESTED ONCE, NO OBSERVED GAIN AT THIS SCALE.** GRPO-v5d started from
   base, used v5 in the user message, token length penalty and β=.02, but only 11 unique prompts
   and 16 steps. Runner-matched diverse55: cap-safe 38/55 vs stock-v5 40/55, 3 stock-only / 1
   adapter-only, p=.625. It was not SFT→RL and is too small to rule out scale effects.
4. **Efficiency claim** — not demonstrated. Prompt v5 costs more tokens (+9% hard40, +32% diverse55
   raw averages); GRPO-v5d shaves only ~2–4% tokens on its eval and does not improve accuracy.

## Error structure (from `RCCA-FAILURES.md`)

- 7/40 outputs per model hit the 3 072-token cap; 6 are long math. A capped trace without an
  explicit final/boxed answer is scored as no-answer; fallback extraction cannot grant lucky credit.
- v5 gains cluster in BBH judgement/list items; one apparent cap-derived fallback pass was removed.
  Base failures include impulsive answers (5 tokens) and long loops.

## What the hypothesis now says (refined)

> A short selective reasoning prompt improves a 4B model on judgement-heavy tasks when the
> task has headroom (deliberation + stop rule), not on arithmetic loops (where the cap, not the
> reasoning, is the failure). Whether this transfers into weights (SFT) or improves under RL
> has not been tested with the selective prompt/traces.

## Next decisions (priority order)

1. **Matched-runner audit done:** baseline-v5, v6.1-v5 and GRPO-v5d-v5 hard40 were rerun through `eval_batch.py` with manifests; see matched review sheets.
2. **Confirm on untouched data:** ≥120 fresh hard items reserved before calibration/prompt iteration; criterion p<0.05 and Δ ≥ +8 pp. Existing hard40/diverse55 are development screens, not confirmation.
3. **If prompt confirms:** generate concise v5-style traces; audit reasoning independently; SFT with the intended prompt-free student input; evaluate prompt-free on fresh data.
4. **Only then test RL** from the SFT adapter with token-based correctness/length reward and >100 distinct calibrated prompts. GRPO-v5d is a small no-gain feasibility run.
5. **Budget ablation:** v5.1's 1500-token instruction is untested; compare it as one variable, with capped rows reported separately.
