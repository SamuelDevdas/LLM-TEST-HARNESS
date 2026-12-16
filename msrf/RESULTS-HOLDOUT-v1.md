# Holdout-v1 — reserved confirmation screen (prompt vs baseline)

## Pre-registered question and criterion

Does the **short selective v5 prompt** improve accuracy versus the **A_baseline** question wrapper?

- Same stock Qwen3.5-4B; same chat template; `enable_thinking=False`; temperature 0; max_tokens 3072; batch_generate(batch=8); prompt instructions in the **user** message in both arms.
- **n=120** items newly selected for this project-level evaluation; they do not overlap the earlier project datasets checked by the builder. This is not proof that the public benchmark questions were absent from the model's pretraining data.
- Primary criterion, already recorded in `HYPOTHESIS-STATUS.md` before this run: **accuracy delta ≥ +8 pp and exact paired McNemar p<0.05**.
- Secondary: token/time cost, cap count, per-category flips, one committed review sheet.

## Reserved-set construction

Built by `msrf/eval/build_holdout.py` from public MATH, BBH, and MMLU-Pro pages using a separate seed. The builder excluded the listed prior project datasets and selection did not use model pass rates. The data file and SHA manifest existed before generation, and we checked zero overlap against the explicit exclusion sources. **Process caveat:** the separate `holdout_reserved.json` enforcement marker was written after the baseline evaluation job had already started. The dataset did not change, and there is no evidence it was selected from model outcomes, but the automated reservation guard was not active before the first call. The builder also did not retain source row IDs/page-level fetch receipts; MATH includes its public `train` split, so model-pretraining contamination cannot be ruled out.

- File: `msrf/eval/slices/holdout-v1.json`
- SHA-256: `2dd99fb5c9c8023acecbe76abded7774c9be8fa58be8406a305856f4e0f7a67b`
- Categories: math 31, MMLU-Pro 39, BBH logic 28, abductive 15, counting 7
- Note: some remote dataset fetches failed transiently; the build aborted only missing pages and kept 120 unique items from the available source pages. Category distribution is recorded in the manifest.

## Results (cap-safe regrade; same server/runner)

| arm | success / 120 | Wilson 95% CI | mean output tokens | mean time/item | capped |
|---|---:|---|---:|---:|---:|
| A_baseline (stock model) | **111/120 = 92.5%** | 86.4%–96.0% | 765 | 4.9 s | 5 |
| v5 prompt (stock model) | **115/120 = 95.8%** | 90.6%–98.2% | 783 | 4.9 s | 2 |

Paired: **5 v5-only successes / 1 baseline-only success**, delta **+3.3 pp**, exact McNemar **p=.219**. A capped response without explicit final/boxed answer is no-answer. Raw grader rows are available in the result JSON; review sheet: `msrf/reports/holdout-v1-baseline-v5.html`.

The two run manifests were manually checked: model ID/fingerprint, adapter, runner, dataset/grader/chat-template hashes, sampler, token cap, thinking mode, prompt role, and batch size match; only prompt path/hash differs as intended. **Guard limitation:** current `provenance.py` does not include model fingerprint, adapter hash, or prompt hash in `PAIR_FIELDS`, so the automated comparator would not enforce all of these facts. This pair's recorded values match, but the guard should be tightened before relying on it for future experiments.

## Verdict

The result **does not meet the pre-registered claim threshold**. It is directionally positive (v5 115/120 vs baseline 111/120; fewer capped responses, 2 vs 5), but the baseline was already 92.5%. On this set, an +8 pp delta was mathematically impossible: it would require more than 120 correct answers. The exact paired test is also inconclusive (p=.219).

Interpret this only as a **directionally positive, low-information project-level screen**—not confirmation of a prompt effect, and not evidence that the effect is zero. The set was poorly difficulty-targeted for the preregistered threshold. Prior hard40/diverse55 gains remain development signals, not confirmation.

## Next

- Keep holdout-v1 intact as a validation record; do not use it for training or prompt tuning.
- A stronger confirmation needs a **new** holdout. Choose its source families and size using separate development data and an explicit power/sample-size plan based on expected paired discordance; lower baseline accuracy alone does not guarantee power. Hash-lock the data and provenance before either arm runs, record source IDs/fetches, and do not reuse holdout-v1 for tuning. Prefer tasks with defensible low contamination risk; public benchmark novelty to this model cannot be assumed.
- No SFT/RL scaling until this prompt question is settled. System-role, genuinely non-reasoning model, and process-quality claims remain separately untested.
