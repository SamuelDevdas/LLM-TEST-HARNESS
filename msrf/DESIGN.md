# MSRF hypothesis — experiment design (Gate 2)

Status: **frozen design**, Gate 2. Prompt is frozen at `msrf/prompts/msrf-full.md` (v3.0, tag `msrf-gate1`).

## Hypothesis

**H1:** The MSRF v3.0 system prompt substantially raises the accuracy of non-reasoning small
LLMs on verifiable reasoning tasks and closes most of the gap to a stronger model.

- **Primary:** accuracy(C) - accuracy(A) >= +10 pp (pooled over pilot models)
- **Secondary:** accuracy(C) > accuracy(B) by >= 3 pp — the scaffold must beat plain
  "Let's think step by step"
- **Ceiling closure:** (C - A) / (E - A) >= 0.5, where E = strong model zero-shot
- **Compliance:** C responses contain all five section tags AND a parseable `FINAL ANSWER:`
  (if compliance < 90%, the prompt fails and we iterate — do not blame the models)

If all four hold on the confirmatory run, H1 is supported. Anything else -> no claim.

## Conditions (the only variable between columns)

| id | prompt |
|---|---|
| **A** baseline | `{{query}}` |
| **B** simple-CoT control | `Let's think step by step.` + `{{query}}` (user message) |
| **C** MSRF-full | system = `msrf-full.md` (with the trailing `QUERY: {{query}}` removed), user = `{{query}}` |
| **E** ceiling | `{{query}}` only, strong model |

`msrf-compact.md` (D) is held back for the scale stage; not used in the pilot.

## Models (OpenRouter, latest small/efficient 2026 releases, 3-4B active; reasoning disabled)

| role | model id | size (active/total) | released | $/M in -> out | note |
|---|---|---|---|---|---|
| non-reasoning #1 | `qwen/qwen4-35b-a3b` | 3B / 35B MoE | 2026-12 | 0.024 -> 0.144 | latest Qwen4; `reasoning` none |
| non-reasoning #2 | `google/gemma-4-26b-a4b-it` | 4B / 26B MoE | 2026-04 | 0.09 -> 0.27 | latest Gemma 4; reasoning off by default |
| scale add-on | `thinkingmachines/inkling-2-mini` | 3.4B / 26.4B MoE | 2026-11 | 0.075 -> 0.30 | reasoning none supported |
| scale add-on | `nvidia/nemotron-3.5-lightning` | 3B / 30B MoE | 2026-08 | 0.03 -> 0.15 | reasoning optional |
| scale add-on | `ibm-granite/granite-4.2-8b` | 8B dense | 2026-08 | 0.06 -> 0.15 | reasoning none supported |
| ceiling / teacher | `deepseek/deepseek-v4.1-flash-1214` | - | 2026-12 | 0.15 -> 0.60 | latest DeepSeek; "capable model" target / teacher |

Pilot models are the first two. If a model rejects a request or is unavailable, fall back only to
the next listed model and record it; never silently substitute.

Note: "3-4B" here means *active* parameters of the latest 2026 releases (all are efficient MoE
with 3-4B active). OpenRouter has no *dense* 3-4B model from 2026 — the only dense 3-4B options
(`google/gemma-3-4b-it` 2025-03, `meta-llama/llama-3.2-3b-instruct` 2024-09,
`mistralai/ministral-3b-2512` 2025-12) are older generations and are not used.

## Dataset (pilot: 40 items)

| category | n | source | answer type |
|---|---|---|---|
| `math_gsm8k` | 16 | official GSM8K test split (sampled, stratified across positions) | number |
| `knowledge_mmlu` | 8 | MMLU test split (mixed subjects) | option letter A-D |
| `counting` | 8 | strawberry-style letter/character counting (from the original prompt family) | integer |
| `logic_abductive` | 8 | curated: deduction, abduction (best explanation), physical reasoning, analogy | short string / number |

Each item: `{id, category, style: template|natural, query, expected, expected_type}`.
- `expected_type` in `number | letter | text`
- `style`: template = clean wording; natural = distractors/noise (start with ~30% natural)
- Held-out: these 40 are sealed; any later scale run uses a fresh, disjoint sample.
- No item's answer may appear in its own prompt except as the expected derivation.

## Grading (deterministic, no LLM judge)

Shared JS assertion per output (promptfoo `defaultTest.assert`):
1. Extract in order: `FINAL ANSWER: <x>` line -> `\boxed{<x>}` -> "the answer is <x>" -> last
   number / last option letter (baseline-safe fallback).
2. Normalise: strip `$`, commas, `%`; parse numbers; letters uppercased; multiple-choice accepted
   as `B` or `B. text`.
3. Compare with `expected` per `expected_type` (number tolerance 1e-9 after normalisation).
4. Return `pass`, a `score` (0/1) and a reason.

Also recorded per call: prompt tokens, completion tokens, finish reason, empty-output flag,
structure compliance for condition C (all `[UNDERSTAND] [PLAN] [SOLVE] [VERIFY] [ANSWER]` present
and `FINAL ANSWER:` parseable).

## Controls / anti-noise

- `temperature: 0` (providers that ignore it: record and note), same `max_tokens: 2048`
- identical question text across A/B/C; same provider config per model
- no retries that change sampling; transient HTTP errors retried up to 2x same request
- all outputs saved raw so every verdict can be re-scored without re-running
- per-cell sample size pilot n=40 (binomial 95% CI ~ ±15 pp) -> **pilot is directional only**
  - confirmatory scale run: n>=120 per cell on fresh items, bootstrap CI, paired McNemar
  - a 10 pp delta is only callable "drastically" when n is large enough; the pilot decides
    whether scaling is worth it

## Costs (pilot)

40 items x 3 conditions x 2 models = 240 calls + 40 ceiling calls = 280 calls.
Estimated ~$0.10-0.25, ~5-15 min wall at promptfoo maxConcurrency 4-8.

## Decision rule at the end of the pilot

- Signal (all: Δ≥+10pp, C>B, closure≥0.5, compliance≥90%) -> **scale** to confirmatory run.
- Compliance fail -> **iterate prompt** (G1) and re-pilot.
- No signal -> **stop**; do not build the distillation pipeline on a failed prompt.

## Non-goals (kept out to avoid over-engineering)

- no multi-sample / self-consistency / majority voting (confounds the prompt effect)
- no fine-tuning, no data generation (separate stage after a positive confirmatory run)
- no MMLU-pro/GSM8K-full yet (scale stage only)
- no prompt formatting tweaks beyond v3.0 (frozen; changes are a new version + commit)
