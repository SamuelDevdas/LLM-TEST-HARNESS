# MSRF pilot — results (Gate 4)

**Run:** 2026-12-15 · 40 items × conditions A/B/C × 2 local dense-4B models (240 calls) + ceiling E (40 calls)
**Models:** Qwen3.5-4B, gemma-4-E4B-it (local oMLX, thinking disabled) · ceiling: deepseek/deepseek-v4.1-flash-1214
**Config:** `msrf/eval/promptfooconfig.pilot.yaml`, `promptfooconfig.ceiling.yaml` · prompt v3.0 frozen

## Accuracy (pass = deterministic grader matches `expected`)

| condition | pooled (n=80) | Qwen3.5-4B (n=40) | Gemma-4-E4B-it (n=40) | compliance |
|---|---|---|---|---|
| **A** baseline | 90.0% ±6.6 | 90.0% | 90.0% | — |
| **B** simple CoT | 95.0% ±4.8 | 95.0% | 95.0% | — |
| **C** MSRF-full | 95.0% ±4.8 | 95.0% | 95.0% | 96.3% |
| **E** ceiling (deepseek zero-shot) | **97.5%** | — | — | — |

Deltas: Δ(C−A) = **+5.0 pp** · Δ(C−B) = **0.0 pp** · gap closed (C−A)/(E−A) = **67%**

By category (A → C): counting 87.5 → 87.5 · knowledge 93.8 → 100 · logic 93.8 → 100 · math 87.5 → 93.8

## Pre-registered decision rule → VERDICT: **PILOT FAIL**

| criterion | result |
|---|---|
| Δ(C−A) ≥ +10 pp | ✗ +5.0 |
| C > B by ≥ +3 pp | ✗ 0.0 |
| compliance(C) ≥ 90% | ✓ 96.3% |
| gap to ceiling closed ≥ 50% | ✓ 67% |

## Diagnosis (why it failed)

1. **Ceiling effect / benchmark too easy.** Baseline A already scores 90%, ceiling is 97.5% → only
   7.5 pp headroom. A +10 pp threshold is mathematically impossible on this set.
2. **Simple CoT captures the whole headroom.** B = C = 95% → the MSRF scaffolding adds nothing
   beyond "Let's think step by step" on these near-ceiling tasks.
3. **One noisy gold label:** `gsm8k_16` (Alexandra/Kim/Maryam/Sarah) — GSM8K gold says 2280 but the
   correct total is 2180; both models answered 2180 and were graded wrong. Remove/fix before rerun.
4. Remaining errors are shared across conditions (`gsm8k_12` 12→3, `count_02` 6→5, `count_06` 2→1)
   — hard counting / multi-step word problems where both B and C fail.

## What this means / next decision

The hypothesis is **not tested** by this pilot: the test set cannot show the effect. Prompt v3.0 is
not the bottleneck. Recommended next step (needs approval — design change):

- **Harden the dataset** so baseline A lands ≈ 30–70%: harder GSM8K-style multi-step math, harder
  logic/abductive sets, harder MMLU subjects; verify every gold answer (drop noisy labels).
- Keep prompt v3.0 frozen, keep conditions A/B/C and the same grader. Re-run pilot on the new set
  (Gate 4b). If Δ(C−A) ≥ 10 pp and C > B → proceed; else stop.

Raw results: `/tmp/pi/msrf-results/pilot.json`, `ceiling.json`, `pilot-summary.json`.
