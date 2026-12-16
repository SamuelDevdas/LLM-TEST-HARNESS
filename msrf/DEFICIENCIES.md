# MSRF deficiency register (do not lose track)

Every RCCA finding gets an ID, evidence, a status, and the systemic fix.
Status: FIXED (with gate/test) · PARTIAL · OPEN (tracked for later).

## Measurement / pipeline

| id | deficiency | evidence | fix | status |
|---|---|---|---|---|
| D01 | GRPO passed plain-string prompts → chat template skipped; train ≠ eval | 13.3 % GRPO run invalid | `_chatfmt` in `grpo_mlx.py`; `contract_check.py` gate | **FIXED** |
| D02 | Cached `correct` flags trusted; stale false pass (out `No`, expected `Yes`) | base 22/24 vs strict 21/24 | `stats.py` regrades raw `out` with current `rewards.py`; unit test rejects stale flags | **FIXED** |
| D03 | Calibration counted capped samples as wrong; K=2 noise | 43/102 capped in band | `calib_pool.py` excludes `finish_reason=length`; K=2 screen only → **K=4–8 boundary repeat OPEN** | PARTIAL |
| D04 | Length penalty per character, not tokens | prior GRPO reward | `grpo_mlx.py` uses `completion_ids` tokens; logs `mean_tokens`, `capped` | **FIXED** |
| D05 | Structure bonus unearnable by base policy | bonus never fired | `MSRF_STRUCT=0` default; only enable when policy emits markers | **FIXED** |
| D06 | Rewards parsed from width-truncated stdout | parse lossy | per-step `OUT.rewards.json` written | **FIXED** |
| D07 | No `finish_reason`/capped flag; fallback extraction grades truncated text | 17.5 % capped; `fallback_last_number` on truncated trace | `capped` field added to eval_batch/eval_robust rows; report accuracy excluding capped separately | **FIXED (field; split-report still manual)** |
| D08 | Eval serial → 25 s/item | slow | `eval_batch.py` continuous batching (~4×, 6–8 s/item) | **FIXED** |
| D09 | eval_method summary missing tokens/time → review sheet `?` | card showed `1285 → ?` | compute means from rows; eval_method writes them | **FIXED** |
| D10 | Batch/seq/num_gen not sized from 128 GB RAM | 19 GB peak vs 128 GB | `mem_plan.py` + AGENTS rule | **FIXED (helper)** |
| D11 | No per-eval visual review sheet | manual reading of JSON | `make_review.py` (diff, chips, charts, filters) + AGENTS rule 11 | **FIXED** |
| D25 | GRPO #2 trained with `max_completion=2048` while calibration/eval cap = 3072 → step 2 had **11/16 rollouts capped** (reward ≈ −0.1 dead rollouts); config values set independently per shell command | grpo-v5 step 2 | `grpo_mlx.py` now asserts `MSRF_MAX_COMPLETION == eval_config.max_tokens` and `SEQ >= COMP`, writes a manifest (template/grader sha, caps, lr, betas), and **aborts after step 1 if >30 % rollouts capped** (`MSRF_ABORT_CAP`) | **FIXED** |
| D24 | Calibration ran with max_tokens default 1024 while eval/v5 answers average ~1355 tokens → 227/520 samples capped, 94 prompts had pass_rate None, band collapsed to 5 | this run | single cap source: `eval_config.json` max_tokens (3072); calib_batch/calib_pool read it by default; batch exits 2 if capped > 20% | **FIXED (this run)** |
| D23 | Calibration via HTTP to oMLX is serial per request (~3.3 s/req → 28 min for 520 samples) | this run | `msrf/rl/calib_batch.py`: in-process `batch_generate` with G prompts × K in one batch → next calibration ~4× faster | **FIXED (script, use next time)** |
| D22 | Calibration used default A_baseline template while GRPO #2 trains with the v5 prompt → band measured under wrong contract | this session | calibrate with `--template msrf/prompts/msrf-v5.md` (matches MSRF_TMPL) | **FIXED (this run)** |
| D12 | Lint false-positive on `make_sampler(temp=)`; `eval_adapter` used `temp=` | lint failed | lint matches only non-sampler `temp=`; adapter uses `sampler=` | **FIXED** |

## Method / prompt

| id | deficiency | evidence | fix | status |
|---|---|---|---|---|
| D13 | No budget/stop rule in prompt → 17.5 % answers hit 3 072-token cap, no `FINAL ANSWER:` | 6/7 capped items math, both models | **v5.1** written (`msrf/prompts/msrf-v5.1.md`): explicit ≈1500-token budget, never end without answer | OPEN (needs screen) |
| D14 | v5 “do one quick check” is soft; model rarely re-verifies | wrong traces show tautological checks | v5.1: concrete re-read/recount/units check | OPEN (in v5.1) |
| D15 | List/omission slips: sorted list drops an item (“glance”) | bbh_misc_027 v5 wrong | v5.1: “recount any list you produced” | OPEN (in v5.1) |
| D16 | Ritual traces (v4.1): 8 % `[Switching to]`, 92 % confirm; mandatory stages | 21/263 switch | `audit_traces.py --min-switch` gate; trace data needs v5-style selective traces | OPEN |
| D17 | SFT rows omit teacher method instruction; prompt ≠ eval prompt | train rows contain only query | one contract via `contract_check`; train rows must carry same prompt | OPEN |
| D18 | v4.1 prompt hurts (2.2× tokens, 19/24 vs 21/24) | negative screen | replaced by v5 selective | **FIXED (replaced)** |
| D19 | v5 signal weak/mixed: hard40 +15 pp (p=.070), diverse55 +3.6 pp (p=.79), pooled n=95 +8.4 pp p=.134 | `HYPOTHESIS-STATUS.md` | need ≥120 more fresh hard items; don't claim yet | OPEN |
| D20 | Label ambiguity in BBH judgement items (pun/pronoun/plausibility) — model reasoning plausible but differs from ground truth | bbh_007, 023 wrong by judgement | flag/annotate subjective subset; exclude from method claims | OPEN |
| D21 | val-24 at ceiling (base 87.5 %) → hides prompt effect | prompt screens “negative” at ceiling | harder slices; report headroom with every result | **FIXED (process)** |

## Systemic process fixes (standing)

- Every RCCA finding lands in this register with ID + status; reviewed each gate.
- Gates before GPU: `lint_eval`, `preflight`, `contract_check`, unit tests, `audit_traces`.
- Every A/B eval → `make_review.py` HTML review sheet, committed with the result.
- Proceed after gates: no second analysis round without a new failure class (AGENTS rule 12).
