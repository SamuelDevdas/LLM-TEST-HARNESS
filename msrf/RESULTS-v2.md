# MSRF pilot v2 — hardened dataset (Gate 4b)

**Run:** 2026-12-15 · 48 items × A/B/C × 2 local dense-4B models (288 calls, 30m19s at -j 6)
+ ceiling E (48 calls, 37s) · `max_tokens` 3072 (first attempt at 1536 was killed: 26/64 truncated)
**Models:** Qwen3.5-4B, gemma-4-E4B-it (local oMLX, thinking off) · ceiling deepseek/deepseek-v4.1-flash-1214
**Dataset v2:** 12 MATH L4-5 · 14 BBH logic deduction · 6 BBH abductive/causal · 4 BBH counting · 12 MMLU-Pro (10-option)

## Accuracy

| condition | pooled (n=96) | Qwen3.5-4B (n=48) | Gemma-4-E4B-it (n=48) | compliance |
|---|---|---|---|---|
| **A** baseline | **94.8%** ±4.4 | 93.8% | 95.8% | — |
| **B** simple CoT | 85.4% ±7.1 | 83.3% | 87.5% | — |
| **C** MSRF-full | 84.4% ±7.3 | 81.3% | 87.5% | 93.8% |
| **E** ceiling (deepseek zero-shot) | **95.8%** (46/48, 2 token-cap errors) | — | — | — |

Δ(C−A) = **−10.4 pp** · Δ(C−B) = **−1.0 pp** · gap A→E = 1.0 pp → gap closed = **−1001%**

By category (A → C): math 91.7 → 75.0 (−16.7) · MMLU-Pro 91.7 → 70.8 (−20.8) ·
counting 87.5 → 75.0 · logic 100 → 100 · abductive/causal 100 → 100

Token-cap truncations (`finish_reason=length`): A 3 · B 5 · C 6 of 96 each.
Excluding truncations: A 3 fails · B 9 · C 9 — same ordering.

## Verdict: PILOT FAIL (pre-registered rule)

| criterion | result |
|---|---|
| Δ(C−A) ≥ +10 pp | ✗ −10.4 |
| C > B ≥ +3 pp | ✗ −1.0 |
| compliance(C) ≥ 90% | ✓ 93.8% |
| gap to ceiling closed ≥ 50% | ✗ |

## Diagnosis

1. **Still at ceiling.** Baseline A = 94.8 % vs ceiling 95.8 % → 1 pp headroom. The "harder" set is
   still saturated by these 2026 4B models (MATH L4-5, BBH, MMLU-Pro included).
2. **The prompt hurts.** Paired by provider×item: A pass → C fail = 12 cases; A fail → C pass = 2.
   Adding "Let's think step by step" or the MSRF scaffold makes these models over-think and
   produces wrong final answers (e.g. MMLU-Pro 10 & 11 both flip from correct to wrong).
3. **Truncation is not the cause** — only 5/14 B and 6/15 C failures are token-cap; even excluding
   them A 3 vs B 9 vs C 9 fails.
4. Ceiling also hit the 3072 cap twice (2 token-cap errors) — the hard items are genuinely long.

## What this means / options

* The hypothesis "MSRF makes non-reasoning small models match capable ones" is **not supported**
  on capable 4B models: they are already near ceiling zero-shot and CoT/MSRF makes them worse.
* Possible next moves (decision needed):
  - (a) stop — record negative result;
  - (b) go **much smaller** (1-2B) or **much harder** (GPQA/AIME-style) where headroom exists;
  - (c) re-purpose the scaffold: not for accuracy, but as a **data-generation template** for
    distillation (where trace structure matters more than zero-shot accuracy).
