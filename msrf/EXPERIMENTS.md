# Experiment & iteration protocol (how we run things)

## The loop (one variable at a time)
1. **State the hypothesis** in one sentence + what result would count as support (pre-registered).
2. **Freeze the eval**: fixed set (val-24 for fast iteration; sealed 48 / real-work 10 / visual 2 for final),
   fixed prompt contract (A_baseline), temp 0, **no max_tokens starvation** (≥ 4096; record finish_reason),
   thinking mode stated explicitly and identical for baseline and candidate.
3. **Baseline first**: run current model on the eval and record accuracy / tokens / time.
4. **Change exactly one thing** (data, recipe, prompt, reward). Train → evaluate on the same eval.
5. **Decide** by the pre-registered threshold (e.g. Δ ≥ +5 pp on 24 items = +2 items). Keep / revert.
6. **Record** the run in the ledger below (commit + file paths). Never rely on memory.

## Standing rules (learned the hard way)
- No bare token-cap literals; `eval_config.json` + `lint_eval.py` before every run.
- Never trust a single run without `finish_reason` and truncation count.
- Check `verify` on which failures are cap artifacts vs genuine before concluding.
- Run one GPU job at a time (GRPO and eval together halve each other's speed).
- Poll the job, report lost steps / loss / reward trend and **ETA periodically**; do not wait silently.
- Reward shaping only when the policy can actually earn it (e.g. structure bonus needs the v4 prompt).
- Difficulty-calibrate prompts so groups have variance (pass-rate 10–90%) — zero-variance groups = no gradient.

## Ledger (model = Qwen3.5-4B unless noted; val-24 strict unless noted)
| run | change | accuracy | tokens | time | verdict |
|---|---|---:|---:|---:|---|
| pilot v2 (48 items) | MSRF prompt at inference | A 94.8 % / C 84.4 % / E 95.8 % | 704 | — | prompt hurts |
| base val-24 | — | 0.875 | 704 | 14.1 s | baseline |
| SFT-1ep (v3 traces, 17 st) | SFT | 0.875 | 687 | 16.8 s | parity |
| SFT-60 (v3, 60 st) | more steps | 0.625 | 427 | 10.5 s | hurts |
| SFT-aligned-v3 (17 st) | prompt = eval prompt | 0.625 | 854 | 20.7 s | hurts |
| SFT-v4.1 (17 st, packing) | v4.1 traces | 0.875 | 777 | 18.8 s | parity, 0 flips |
| GRPO v4.1 quick (8 st × 8 gen) | RL, correctness + struct | — | — | 336 s | 25 % reward, 4/8 variance steps |
| GRPO feasibility (16 st × 8 gen × 1024) | RL on hard prompts, **pre chat-template fix** | 17/128 correct | 129,543 | 714 s | **INVALID as quality evidence**: train prompt lacked chat template; withdraw “data too hard” RCA |
| GRPO corrected (32 st × 8 gen) | base + A_baseline; correctness − char penalty, β=0.02 | **20/24 strict** vs base **21/24**; 1 loss / 0 gains, McNemar p=1.0 | 844 vs 704 | 20.6 vs 14.1 s/item | no gain; +19.8% tokens / +46.1% time; not an MSRF-method test (no MSRF prompt, no SFT init) |
| v4.1 method prompt, thinking off (val-24) | only change = prompt text (user msg = v4.1 template) | **19/24 strict** vs base **21/24**; 1 win / 3 losses, exact McNemar p=0.625 | **1543** vs 704 | **30.6** vs 14.1 s/item | negative screen: −8.3 pp, 2.2× tokens/time; v4.1 ritual prompt hurts |
| v5 selective prompt, thinking off (val-24) | only change = prompt text (short selective template + stop rule) | **19/24 strict** vs base **21/24**; 1 win / 3 losses, exact McNemar p=0.625 | **949** vs 704 | **18.7** vs 14.1 s/item | negative screen: −8.3 pp, 1.35× tokens/time; cheaper than v4.1 but still below base |
| v5 selective prompt, thinking off (**val-hard40**) | prompt only on harder calibration-selected screen (base 62.5%) | raw 31/40 vs 25/40; cap-safe **30/40 vs 25/40**, 7 wins / 2 losses, exact McNemar **p=.180** | 1400 vs 1285 | 27.5 vs 25.1 s/item (serial) | development-only, not confirmatory; 1 capped fallback false pass removed; review sheet `msrf/reports/val-hard40-v5.html` |
| v5 selective prompt, thinking off (**val-diverse55**) | prompt only, calibration-exposed screen (batched, base raw 70.9%) | raw 41/55 vs 39/55; cap-safe **40/55 vs 38/55**, 8 wins / 6 losses, p=.791 | 1355 vs 1024 (+32%) | 8.4 vs 8.6 s/item (batched) | not confirmed; cap-safe pooled hard40+diverse55 = **70/95 vs 63/95 (+7.4 pp), 15/8 flips, p=.210**; sheet `msrf/reports/val-diverse55-v5.html` |
| **Matched hard40: v5 vs A_baseline** | same `eval_batch` runner/model/sampler/cap (manifest-checked) | **31/40 vs 26/40**, 7 wins / 2 losses, p=.180; capped 5 each | 1349 vs 1283 | 9.9 vs 10.8 s/item (batch 8) | +5 items directionally; not significant; development screen only; sheet `msrf/reports/hard40-baseline-v5-matched.html` |
| GRPO #2 — base + **v5 prompt**, token len-pen 0.05, β=0.02 (16 st × 8 gen, 11 band prompts) | RL under v5 prompt | matched cap-safe hard40 **31/40 vs stock-v5 31/40** (1/1 flips, p=1.0); diverse55 **38/55 vs stock-v5 40/55** (3/1, p=.625) | hard40 1349→1345 tok; diverse55 1355→1332 tok | matched batch 8.9–9.4 s/item | no observed gain; only 11 prompts/16 steps feasibility; sheets updated |
| **v6.1 trigger prompt** (stuck toolkit + budget + verify), val-hard40 + val-diverse55 | prompt only | matched cap-safe hard40 **28/40 vs v5 31/40** (2/5 flips, p=.453); diverse55 **38/55 vs v5 40/55** (3/5, p=.727) | hard40 1349→1629 tok; diverse55 1355→1412 tok | same batch runner | no gain; more instructions/tokens; v5 remains best; matched sheets saved |
| thinking-on val-8 | enable_thinking=True (partial; stopped) | thinkA8 4/6 = **0.667** (wide CI; current run incomplete) | — | ~80 s/item | inconclusive; long reasoning/caps |
| **v6.1 vs A_baseline, matched batch** (val-diverse55) | prompt only; same runner/model/sampler/cap 3072, batch 8, temp 0, thinking off | raw 38/55 vs 38/55; cap-safe **38/55 vs 38/55** (capped 5 vs 9); 6 wins / 6 losses, exact McNemar **p=1.000** | 1412 vs 1059 mean tokens | batched ~9.4 s/item | **no gain**; regrade 39→38 (1 cap-without-final flipped); sheet `msrf/reports/diverse55-baseline-v6.1.html` |

## Review Bench follow-up

[One local pair](REVIEW-BENCH.md) motivates these Gate 9 tasks. Treat v1 as development evidence only.

- [ ] **RB1. Check repeatability.** In SD-PersonalToolbox run `make review-bench PROVIDER=omlx MODEL=ThinkingCap-Qwen4-35B-A3B-MLX-4bit ROUNDS=4`. Compare paired plain and guided rounds 0–3, keeping the earlier smoke pair separate. Report each round's exact reviews, missed defects, false alarms, contradictions and elapsed time. Compare Swift and NemoChonk separately under the same protocol.
- [ ] **RB2. Check explanations and reward quality.** Blind the reviewer identity and guide condition. For each error and a sample of passes, require the cited input to demonstrate the stated violation. Use C569 and C835 as regression cases for conflicting verdicts and incorrect explanations. Keep that assessment separate from executable accuracy.
- [ ] **RB3. Test generalization.** Before tuning, reserve fresh independent cases split by defect mechanism, including multi-file changes and recovery after interruption. Use development data to plan power and headroom for at least 120 sealed items. Freeze the guide, a single primary model and one matched contrast. Record model, runner, template, sampler, cap, grader, tokens and finish status. Use the MSRF gates and review sheet. Require at least +8 percentage points in exact reviews and paired p < .05 with no increase in false clearances.
- [ ] **RB4. Test transfer only after confirmation.** Train on disjoint, verified examples. Compare the unguided fine-tuned model with the unguided base on fresh cases. Consider RL only after that comparison, using a separate training pool and the audited verifier. Stop if extra credit can be earned by guessing labels or contradicting the evidence.

## Stats tooling (added)
- `msrf/eval/stats.py`: requires canonical dataset, regrades raw outputs, rejects incompatible run manifests, and counts capped outputs without explicit final/boxed answer as no-answer. Cached `correct` is never trusted. Legacy serial outputs need `--allow-legacy --max-tokens 3072` and are exploratory only.
  Claim rule: report p, CI, cap count, and runner; small n is screening only.
- `grpo_mlx.py`: `MSRF_LEN_PEN` is per 1k generated **tokens** (completion_ids, chars//4 fallback), `MSRF_BETA` is KL-to-reference; per-step `OUT.rewards.json` records correctness, tokens, caps, reward mean/std.
  Note: log completion rows are width-truncated → prefer the JSON (do not parse rewards from stdout).

## Known gaps
- Existing historical result files lack run manifests. Future pipeline runs include model, prompt/role, renderer, runner/batch, sampler, cap, dataset and grader hashes; `stats.py` / `make_review.py` refuse mixed or legacy pairs unless explicitly overridden.
- Reserve a confirmation set that was never calibration-probed or reused for prompt editing; current hard40/diverse55 are development screens.
- GRPO-v5d used the v5 prompt from base but only 11 unique calibrated prompts × 16 steps; no gain on matched diverse55, hard40 comparison now matched in `msrf-gate8.7`. It did not test SFT→RL or establish a scaled-RL result.
- Thinking-on comparison was stopped at 6/8 because of long reasoning/caps; no conclusion. `evalr-thinkA8.json` is partial.
- Skyhaven real-work before/after needs clean 8k-cap run for base vs SFT-v4.1 (+ visual 2).
- SFT on v5-style selective traces, prompt-free transfer, system-vs-user role, a truly non-reasoning checkpoint, and human-rated reasoning quality remain untested; see `msrf/RCCA-THESIS.md`.
