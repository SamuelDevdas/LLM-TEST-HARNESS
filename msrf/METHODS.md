# MSRF experiment methods — high signal per resource

## Experimental loop

1. Write the hypothesis, the exact condition being tested, and a kill criterion **before** the run.
2. Choose the smallest held-out comparison that can change the decision. `val-24` is a screening set, not proof; use fresh, larger data for claims.
3. Freeze the model checkpoint, prompt renderer, thinking mode, dataset, grader, token cap, and decoding settings for both sides.
4. Change one causal variable. Smoke-test the rendered prompt and reward path before spending full GPU time.
5. Score paired items from raw outputs with the same pinned verifier; report correctness, flips, Wilson CI, tokens, time, and truncation separately.
6. Keep/revert and record the raw artifact, config, and decision in `EXPERIMENTS.md`.

A 10–15 minute budget is a **screening target, not a promise**. If the experiment needs longer, first ensure it is still capable of deciding the hypothesis. Stop early when even the best possible remaining outcome cannot pass the criterion.

## Gates before GPU work

- Run `python3 msrf/eval/lint_eval.py` and `node msrf/eval/preflight.mjs`.
- Check the exact rendered chat prompt for baseline and candidate; verify `enable_thinking` explicitly.
- Verify the starting checkpoint (base vs SFT adapter), dataset hash, prompt hash, grader version, output cap, reward components, and GPU budget.
- One short smoke batch must prove non-zero correctness-reward variance when variance is required. Length-penalty variance alone does **not** prove a correctness learning signal.

## What to measure

- Final-answer correctness and paired flips; do not use loss as a proxy for quality.
- Generated **tokens** and wall time per item. The current `MSRF_LEN_PEN` experiment penalizes characters, so it is only a proxy—not evidence of token-efficient thinking.
- `finish_reason=length` (or output length at cap) separately from genuine wrong answers.
- For GRPO, log prompt ID, unpenalized correctness, each shaping term, token length, truncation, reward mean/std, and group correctness count. Reward std can come from length shaping even when correctness is uniform.
- Regrade saved raw outputs with the current grader before confidence intervals or McNemar. Never trust cached booleans without verifier provenance.

## Fast failure diagnosis

| symptom | check first |
|---|---|
| reward/accuracy collapses | train prompt rendered exactly like eval? chat template applied? cap hit? |
| all-zero GRPO advantage | per-prompt pass rate and group correctness counts; verify reward is earnable |
| reward varies but correctness does not | shaping term may be the only source of variance |
| method markers absent | was the MSRF prompt or SFT checkpoint actually used? |
| SFT loss improves but eval is flat | compare train/eval prompt and method-instruction contracts; inspect trace correctness and redundancy |
| output reaches cap without answer | stop rule/answer placement; do not increase cap blindly |

## Data calibration: adaptive, not brute force

- Use K=2 only as a cheap screen. Capped samples are **invalid for difficulty estimation**, not wrong answers.
- Repeat only boundary candidates with K=4–8, then stratify by category. Save sample count, pass count, cap count, and prompt ID.
- Do not infer a stable 30–70% pass band from two stochastic samples.
- Teacher-final-answer correctness is not a proof that the reasoning trace is valid or useful; audit trace logic separately.

## Throughput on the M4 Max (128 GB RAM)

- RAM headroom is useful for longer sequences, larger batches, and keeping one model resident; **Metal/GPU throughput is the bottleneck**.
- Keep one GPU training/eval job at a time. Do not assume multiple model replicas or concurrent workers improve throughput; shared-GPU contention can make them slower. Benchmark batch/concurrency changes on a small fixed workload before scaling.
- The K=2 calibration run used 24 concurrent requests but still took 676 s for 308 hard-set samples (~2.2 s/sample); this is a measured point, not proof that more replicas or concurrency will scale linearly.
- Prefer adaptive resampling of uncertain items over repeatedly sampling every easy/hard prompt.

## Iteration principles

- Keep one contract across teacher generation, SFT, GRPO, and eval; if a run tests only baseline correctness RL, label it that way—not as a test of MSRF.
- Prefer selective reasoning: a route, a check, or a switch should have a trigger and a stopping rule. Do not require every stage when it adds no decision value.
- Stop scaling if two clean, paired screens fail their criterion; redesign the hypothesis or method before spending on more data.
