# RCCA — MSRF trace → SFT → GRPO trajectory

**Status:** completed experiment review; no claim of method improvement. This supersedes the first draft of this RCA, which incorrectly blamed the 16-step GRPO result on dataset difficulty before checking train/eval prompt rendering.

## Problem and containment

The thesis is that MSRF teaches a small model to reason more effectively and efficiently, first through traces and then through SFT/RL. Latest corrected GRPO completed (Qwen3.5-4B base, LoRA r16, 32 steps × 8 generations, calibrated 51-prompt pool, chat template fixed, correctness + character-length penalty, β=0.02) and was evaluated on val-24.

Use strict regrading of the saved raw outputs, not the old `correct` boolean:

| model | strict val-24 | mean output tokens | mean time/item |
|---|---:|---:|---:|
| base | 21/24 (87.5%) | 704.1 | 14.1 s |
| SFT-v4.1 | 21/24 (87.5%) | 777.0 | 18.8 s |
| corrected GRPO | 20/24 (83.3%) | 843.7 | 20.6 s |

Paired strict regrade, base → GRPO: **one loss, zero gains**; exact McNemar p=1.0. Wilson 95% intervals overlap widely (base 0.690–0.957; GRPO 0.641–0.933), so this small eval is not statistically decisive. Operationally, GRPO is worse here: +19.8% output tokens, +46.1% time, and one additional miss.

**Correction to earlier report:** `evalr-base.json` stores 22/24 because the old grader accepted a required answer word found anywhere in the reasoning. For `train_abductive_causal_001`, expected `Yes`, extracted final answer `No`, but the stored boolean is `true`; the raw reasoning contains “Yes, it would have…”. Current strict regrade makes it false, so base is 21/24. The previously reported 22-vs-20 and p=0.5 were based on stale booleans and are withdrawn. `stats.py` must regrade raw outputs with the pinned current grader rather than trust cached flags.

Containment: do not scale training data or claim the paradigm works from this run. The earlier 16-step GRPO result (17/128 correct) is **invalid for model-quality inference** because its plain-string prompts bypassed the chat template that evaluation used. Its initial “data is too hard” attribution is withdrawn.

## Evidence trail: the actual trajectory

### 1. Teacher traces: structure present, adaptation mostly absent

`train-v41.jsonl`: 263 kept traces from 300 generated. Every trace has `[FRAME]`, `[ROUTE]`, `[REASON]`, `[REOPEN]`, `[ANSWER]`, and `FINAL ANSWER:`. Mean length 1,886 characters; median 1,800. Only **21/263 (8.0%)** contain `[Switching to …]`; **242/263 (92.0%)** say `[Route confirmed …]`. The example traces often probe, confirm, then restate the same computation in `[REOPEN]`.

Interpretation: the data demonstrates the requested format much more consistently than it demonstrates when to change strategy or when an additional check is worth its cost. A correct final-answer verifier did not grade the intermediate reasoning for validity, independence, or usefulness.

### 2. SFT: demonstrations did not yield a measured gain

The stored v4.1 SFT prompt rows contain the user question; the teacher’s MSRF system instruction is not part of the row. The eval condition adds the `A_baseline` final-answer instruction. The learner therefore sees verbose traces but not the same explicit method contract used to elicit them, and train/eval prompts are not byte-identical.

Strict val-24 regrade: SFT-v4.1 = base at 21/24. They share the same three misses (causal, German translation, counting). SFT-v4.1 averages 777 tokens vs base 704 and 18.8 s/item vs 14.1. This is parity in correctness, with no efficiency gain.

### 3. First GRPO feasibility run: train/eval rendering bug

Unsloth’s `render_grpo_prompt()` returns a plain-string `prompt` as-is. The first run supplied raw `A_baseline` text, while eval applied the Qwen chat template (with thinking disabled). This is a train/serve mismatch. The low 13.3% reward and zero-variance groups were real observations under that broken setup, not evidence that the calibrated data was intrinsically too hard. The GRPO script was then changed to pre-render the exact user message with `apply_chat_template(..., enable_thinking=False)`.

### 4. Difficulty calibration: useful screen, weak estimate

The 51-prompt pool was selected at a measured 1/2 pass rate per prompt, using two samples and a 1,024-token cap. **43/102 samples were capped**; 33/51 prompts had at least one capped sample. Thus some prompts entered the “learnable band” because one sample hit the cap. This is a noisy screening pool, not a reliable estimate of policy difficulty. The corrected run did have mixed correct/incorrect groups, so calibration noise alone does not explain its held-out result.

### 5. Corrected GRPO: reward signal, no held-out transfer

Run: 32 steps × 8 generations; `max_completion=1024`, `max_seq=2048`, LR 1e-5, β=0.02, `MSRF_LEN_PEN=0.05` (penalty per 1,000 **characters**), `STRUCT=0`. It started from **base**, used **A_baseline**, and did not include the MSRF method prompt or structure reward. It therefore tests correctness-plus-length RL on the base model—not “SFT-v4.1 then RL”, and not whether the MSRF reasoning procedure was learned.

Training observations: 156/256 rollouts correct (60.9%); 26/32 batches had mixed correctness, four were all-correct and two all-wrong. First 16 batches: 82/128 correct (64.1%); last 16: 74/128 (57.8%). Mean sampled completion length fell from 1,788 to 1,695 characters (~5.2%), but prompt IDs were not recorded, so these halves are different prompt mixtures—not a causal learning curve. The held-out output went the other direction: 844 vs 704 tokens. The character penalty did not deliver token efficiency at inference.

### 6. Held-out failure traces

| item | base | SFT-v4.1 | GRPO | diagnosis |
|---|---|---|---|---|
| causal `001`, expected Yes | No | No | No (same text as base) | Shared causal semantics failure: model applies but-for reasoning; item asks about an alternative sufficient cause. Adjudicate the benchmark’s intended causal theory; not a GRPO-specific regression. |
| German `076`, expected A | D | F | D | Shared language/label reasoning error: model treats German common noun *Meeren* (“seas”) as a named entity and misses the dropped “research” modifier. |
| math `003`, expected 432 | 648 | cap at 3,072 | cap at 3,072 | Shared counting weakness; SFT/GRPO use long case analysis and fail to finish. The base finishes but double-counts one case. |
| math `039`, expected 10 | 10 | — | truncated at 3,072; fallback extracts 12 | **Only strict paired regression**: base counts months and finishes in 1,605 tokens; GRPO enumerates through the months, reaches December, and runs out before giving a final answer (3,072 tokens, 74.8 s). This is a stop/verbosity failure, not evidence that the answer itself changed to 12. |

`eval_adapter.py` did not persist an explicit `finish_reason`; exact 3,072-token outputs and missing final answers identify likely cap hits. Preserve truncation explicitly next time.

## Five Whys and systemic root cause

| level | why | defense / evidence |
|---|---|---|
| 1 — detection | Held-out score did not improve; GRPO made outputs longer and slower. | Regrade every raw output; report paired flips, tokens, time, and cap hits. |
| 2 — barrier | The run called “GRPO” did not use the MSRF method: it started from base, used A_baseline, and had no structure reward. | Name each experiment by the tested hypothesis; block “method” claims unless method exposure and start checkpoint match the hypothesis. |
| 3 — safeguard | The traces encode mandatory sections, but only 8% show switching; the student rows omit the teacher’s system instruction. | Make traces demonstrate a justified choice, a genuinely failed-route example, and a bounded independent check; train/eval render the same contract. |
| 4 — safeguard | Calibration and evaluation measurements were fragile: K=2 with token caps; first GRPO missed chat formatting; a stale grader boolean false-passed a Yes/No answer. | Regrade raw output against the dataset and a pinned grader; discard capped calibration samples; print and inspect the exact rendered prompt before training. |
| 5 — systemic | Independent scripts/artifacts did not share one experiment contract linking prompt, renderer, checkpoint, data, reward, and grader version. They could all run successfully while testing different hypotheses. | **Simplify to one run manifest/renderer/scorer** shared by generation, SFT, GRPO, and eval. Do not add a separate monitoring framework. |

## Corrective actions and verification gates

1. **Keep the hypothesis precise:** test prompt effect, trace distillation effect, and RL effect separately. The current run only tested correctness-plus-character-length RL from base.
2. **Trace quality gate:** report route-confirmed vs route-switched, trace length, verifier result, and an independent check for mathematical/logic correctness. Avoid making every section mandatory when it adds no decision value.
3. **Contract gate:** one rendered prompt path; assert chat template and thinking mode; record prompt/data/model/adapter/grader hashes. GRPO starting checkpoint must be explicit (base vs SFT adapter).
4. **Reward gate:** log correctness reward, length cost, truncation, and per-prompt ID separately. If testing token-efficient reasoning, penalize measured generated tokens (not characters) and preserve accuracy as a hard constraint. Do not enable a structure bonus unless it can be earned and is semantically graded.
5. **Calibration gate:** K=2 is screening only. Repeat boundary prompts adaptively (K=4–8); do not treat `finish_reason=length` as a wrong answer when estimating difficulty.
6. **Eval gate:** save raw output, query, expected answer, cap/finish status, settings, and grader version. Regrade before paired statistics; refuse stale cached booleans. The base strict score is 21/24, not 22/24.
7. **Stop/scale rule:** do not spend another long RL run until a small, correctly aligned test shows the MSRF prompt or SFT traces improve a paired held-out quality/cost metric. Confirm promising changes on a larger fresh set before claiming transfer.

## Verdict

**The current implementation did not improve held-out performance or efficiency. The broader paradigm remains unproven, not disproven:** SFT and GRPO did not test a consistent end-to-end MSRF method, while the fixed-step traces show little genuine strategy switching. The immediate failure is experiment alignment and an overly ritualized trace target—not simply too little training data.
