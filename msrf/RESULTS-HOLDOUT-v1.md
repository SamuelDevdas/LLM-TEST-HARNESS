# Holdout-v1 — reserved confirmation screen (prompt vs baseline)

## Pre-registered question and criterion

Does the **short selective v5 prompt** improve accuracy versus the **A_baseline** question wrapper?

- Same stock Qwen3.5-4B; same chat template; `enable_thinking=False`; temperature 0; max_tokens 3072; batch_generate(batch=8); prompt instructions in the **user** message in both arms.
- **n=120** newly collected source items, never used for earlier measurement/calibration/training.
- Primary criterion: **accuracy delta ≥ +8 pp and exact paired McNemar p<0.05**.
- Secondary: token/time cost, cap count, per-category flips, one committed review sheet.

## Reserved-set construction

Built by `msrf/eval/build_holdout.py` from fresh MATH Level 4–5, BBH, and MMLU-Pro source pages using a separate seed. It excluded all existing repo/training screen questions and was hash-locked before any model call (`msrf/eval/holdout_reserved.json`). It was **not** calibrated or selected by a model pass rate.

- File: `msrf/eval/slices/holdout-v1.json`
- SHA-256: `2dd99fb5c9c8023acecbe76abded7774c9be8fa58be8406a305856f4e0f7a67b`
- Categories: math 31, MMLU-Pro 39, BBH logic 28, abductive 15, counting 7
- Note: some remote dataset fetches failed transiently; the build aborted only missing pages and kept 120 unique items from the available source pages. Category distribution is recorded in the manifest.

## Results (cap-safe regrade; same server/runner)

| arm | success / 120 | Wilson 95% CI | mean output tokens | capped |
|---|---:|---|---:|---:|
| A_baseline (stock model) | **111/120 = 92.5%** | 86.4%–96.0% | 765 | 5 |
| v5 prompt (stock model) | **115/120 = 95.8%** | 90.6%–98.2% | 783 | 2 |

Paired: **5 v5-only successes / 1 baseline-only success**, delta **+3.3 pp**, exact McNemar **p=.219**. Critically, both arms are near the ceiling and **±4/120 is not sufficient evidence** for a general gain. A capped response without explicit final/boxed answer is no-answer. Raw grader rows are available in the result JSON; review sheet: `msrf/reports/holdout-v1-baseline-v5.html`.

## Verdict

The reserved holdout **does not meet the pre-registered claim threshold**. It is directionally positive (v5 115/120 vs baseline 111/120; fewer caps, 2 vs 5) but underpowered at this high baseline accuracy: the items are too easy to settle a small prompt effect, and the observed +3.3 pp is not significant.

This confirms the need to report this as a **directional prompt screen**, not a claim of general MSRF efficacy. It also means that prior hard40/diverse55 gains remain development signals rather than confirmation.

## Next

- Keep holdout-v1 intact as a validation record; do not use it for training or prompt tuning.
- A stronger confirmation would need a fresh, **harder** untouched set (or a larger n) where baseline accuracy has headroom of ~20–30 percentage points; criteria remain pre-registered.
- No SFT/RL scaling until this prompt question is settled. System-role, genuinely non-reasoning model, and process-quality claims remain separately untested.
