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

## Models (selected for eval AND Unsloth fine-tuning on M4 Max 128 GB)

Fine-tune constraint: the eventual distillation target must be Unsloth-ready, latest generation,
and small enough for comfortable LoRA/QLoRA on a 128 GB M4 Max. Dense 4B is the sweet spot
(QLoRA 4-bit ~3-5 GB; full bf16 LoRA ~10 GB). MoE 26-35B (3-4B active) is Unsloth-supported too
but slower on a Mac and less proven -> scale stage only.

| role | model | size | released | eval via | Unsloth | $/M |
|---|---|---|---|---|---|---|
| **pilot A (fine-tune target)** | `Qwen/Qwen3.5-4B` | 4B dense | 2026-02 | local oMLX `127.0.0.1:8000/v1` | `unsloth/Qwen3.5-4B` | local |
| **pilot B** | `google/gemma-4-E4B-it` | E4B (~4B) dense | 2026-03 | local oMLX (or llama.cpp) | `unsloth/gemma-4-E4B-it` incl. bnb-4bit | local |
| scale (OR) | `qwen/qwen3.5-9b` | 9B dense | 2026-03 | OpenRouter | `unsloth/Qwen3.5-9B` | 0.085 -> 0.125 |
| scale (OR) | `qwen/qwen4-35b-a3b` | 3B / 35B MoE | 2026-12 | OpenRouter (+ local oMLX) | `unsloth/Qwen4-35B-A3B` | 0.024 -> 0.144 |
| scale (OR) | `google/gemma-4-26b-a4b-it` | 4B / 26B MoE | 2026-04 | OpenRouter | unsloth GGUF | 0.09 -> 0.27 |
| ceiling / teacher | `deepseek/deepseek-v4.1-flash-1214` | - | 2026-12 | OpenRouter | - | 0.15 -> 0.60 |

Pilot models are the two dense 4B ones. If a model rejects a request or is unavailable, fall back
only to the next listed model and record it; never silently substitute.

Notes:
- **OpenRouter does not host Qwen3.5-4B or Gemma-4-E4B-it** (it has Qwen3.5-9B and the MoE
  variants only). The 4B pilot is served locally through oMLX's OpenAI-compatible endpoint
  (`apiBaseUrl: http://127.0.0.1:8000/v1`), same promptfoo mechanics.
- Fine-tune stage (after positive pilot): completion-only LoRA SFT on `Qwen3.5-4B` in Unsloth on
  the M4 Max -> adapter is tiny (~tens of MB) and trains in minutes-to-tens-of-minutes.
- The MoE 3-4B-active models (`qwen4-35b-a3b`, `gemma-4-26b-a4b-it`) remain the scale set and a
  second-option distillation target if dense 4B proves too limited.

## Dataset v2 (pilot: 48 items — hardened after v1 ceiling effect)

v1 (40 items, GSM8K/MMLU/counting/logic) gave baseline 90 % vs ceiling 97.5 % -> too easy.
Archived as `eval/dataset.v1.yaml` / `eval/build_dataset.v1.py`.

| category | n | source | answer type |
|---|---|---|---|
| `math_competition` | 12 | MATH (EleutherAI/hendrycks_math) level 4-5, numeric boxed answers, 6 subjects | number |
| `logic_deduction` | 14 | BIG-Bench Hard (lukaemon/bbh): 7-object deduction, tracking shuffled objects, date, navigate, penguins, temporal | letter A-G / text |
| `abductive_causal` | 6 | BBH: causal_judgement, web_of_lies, boolean_expressions | Yes/No, True/False |
| `counting` | 4 | BBH: object_counting | number |
| `knowledge_mmlu_pro` | 12 | TIGER-Lab/MMLU-Pro (10-option MCQ), 12 distinct categories | letter A-J |

Each item: `{id, category, style: template|natural, query, expected, expected_type}`.
- `expected_type` in `number | letter | text` (letter range A-J)
- `style`: template = clean wording; natural = chatty prefix (~27 % natural)
- Held-out: these 48 are sealed; any later scale run uses a fresh, disjoint sample.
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
- per-cell sample size pilot n=48 (pooled n=96; binomial 95% CI ~ ±10 pp) -> **pilot is directional only**
  - confirmatory scale run: n>=120 per cell on fresh items, bootstrap CI, paired McNemar
  - a 10 pp delta is only callable "drastically" when n is large enough; the pilot decides
    whether scaling is worth it

## Costs (pilot)

48 items x 3 conditions x 2 models = 288 calls + 48 ceiling calls = 336 calls.
Estimated ~$0.10-0.25, ~15-20 min wall at promptfoo maxConcurrency 4-8.

## Decision rule at the end of the pilot

- Signal (all: Δ≥+10pp, C>B, closure≥0.5, compliance≥90%) -> **scale** to confirmatory run.
- Compliance fail -> **iterate prompt** (G1) and re-pilot.
- No signal -> **stop**; do not build the distillation pipeline on a failed prompt.

## Non-goals (kept out to avoid over-engineering)

- no multi-sample / self-consistency / majority voting (confounds the prompt effect)
- no fine-tuning, no data generation (separate stage after a positive confirmatory run)
- no MMLU-pro/GSM8K-full yet (scale stage only)
- no prompt formatting tweaks beyond v3.0 (frozen; changes are a new version + commit)
