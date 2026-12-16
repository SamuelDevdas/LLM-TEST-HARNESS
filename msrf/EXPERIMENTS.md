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
| v5 selective prompt, thinking off (**val-hard40**) | prompt only on harder slice (base 62.5%) | **31/40 = 77.5%** vs base **25/40 = 62.5%**; **7 wins / 1 loss**, exact McNemar **p=0.070** | **1400** vs 1285 | **27.5** vs 25.1 s/item | **first positive signal** (+15 pp); confirm on ≥120 fresh hard items; review sheet `msrf/reports/val-hard40-v5.html` |
| v5 selective prompt, thinking off (**val-diverse55**) | prompt only, fresh 55-item slice (batched eval, base 70.9%) | **41/55 = 74.5%** vs base **39/55 = 70.9%**; **8 wins / 6 losses**, exact McNemar **p=0.791** | **1355** vs 1024 (+32%) | 8.4 vs 8.6 s/item (batched) | **not confirmed** — +3.6 pp NS; pooled hard40+diverse55: 72/95 vs 64/95 (+8.4 pp), 15 wins/7 losses, p=0.134; sheet `msrf/reports/val-diverse55-v5.html` |
| GRPO #2 — base + **v5 prompt**, token len-pen 0.05, β=0.02 (16 st × 8 gen, 11 band prompts) | RL under v5 prompt | hard40 **32/40** vs stock-v5 31/40 (+1, p=1.0); diverse55 **39/55** vs 41/55 (−2, p=.625); pooled **71/95 vs 72/95 (−1)** | 1345/1332 vs 1400/1355 | batched 8.9–9.4 s/item | **no gain from RL** — flat/slightly down vs stock-v5 with same prompt; sheets `hard40-grpo-v5d-vs-v5.html`, `div55-grpo-v5d-vs-v5.html` |
| **v6.1 trigger prompt** (stuck toolkit + budget + verify), val-hard40 + val-diverse55 | prompt only | hard40 **28/40** vs v5 31/40 (−3, p=0.45); div55 **39/55** vs 41/55 (−2, p=0.73) | **1629/1412** vs 1400/1355 | 8.5/7.9 s/item | **negative** — more instructions → worse; v5 stays the prompt |
| thinking-on val-8 | enable_thinking=True (partial; stopped) | thinkA8 4/6 = **0.667** (wide CI; current run incomplete) | — | ~80 s/item | inconclusive; long reasoning/caps |

## Stats tooling (added)
- `msrf/eval/stats.py`: requires the canonical dataset and regrades raw outputs with current `rewards.py` before Wilson CI / paired exact McNemar; cached `correct` fields are never trusted. Correct base = 21/24, not the stale saved 22/24.
  Claim rule: report p and CI; n=24 is only directional screening.
- `grpo_mlx.py`: new env **MSRF_LEN_PEN** (reward − len_pen·chars/1000), **MSRF_BETA** (KL to ref), per-step reward stats written to `OUT.rewards.json` (mean/std/correct/mean_chars/zero_var).
  Note: log completion rows are width-truncated → prefer the JSON (do not parse rewards from stdout).

## Known gaps
- Preserve evaluator provenance (prompt/dataset/grader hashes and explicit truncation status) in future output JSON; the current stats helper needs the supplied canonical dataset because eval rows omit the query.
- Corrected GRPO used the baseline prompt and base checkpoint, so did not test the MSRF method or SFT→RL chain.
- Thinking-on comparison unfinished (slow: 80–106 s/item; `eval_think.py` resumes via evalr-thinkA8.json).
- Skyhaven real-work before/after needs clean 8k-cap run for base vs SFT-v4.1 (+ visual 2).
- v4.1 traces still rarely fail a route (23/300 `[Switching to`); structure reward rarely earned by base policy.
