# RCCA — what is blocking a valid test of the MSRF thesis?

> **Scope note (24 Dec 2026).** This RCCA covers the MSRF math/answer thesis. Review Bench / CRUXEval findings are separately recorded in `msrf/REVIEW-BENCH-RESEARCH.md` / `msrf/RB3-RESULT.md` / `msrf/FINETUNE-4B-E2E.md`; 4B QLoRA prompt-free transfer is proved on held-out CRUXEval (3 seeds, +7.5 pp, sham control) but is a different task from MSRF v5.

**Perspective:** independent review of the experiment chain, not another prompt rewrite.

## Executive verdict

There is **not one prompt bug** explaining everything. The broad thesis bundles at least five claims:

1. A method prompt improves final-answer accuracy.
2. A selective prompt improves it across task types.
3. It improves the *quality of reasoning*, not only answers.
4. SFT moves that policy into weights and works without the prompt.
5. RL further improves quality/efficiency.

Those claims have not been tested as one coherent chain. Evidence so far:

- Mandatory stage prompts v3/v4.1 were negative (v3: C 84.4% vs A 94.8%; v4.1: 19/24 vs strict base 21/24 at ~2.2× tokens).
- Cap-safe v5 on the matched batch hard40: **31/40 vs baseline A 26/40** (7 wins/2 losses, p=.180); on diverse55: **40/55 vs A 38/55** (8/6, p=.791); pooled n=95 **70/95 vs 63/95** (+7.4 pp, p=.210). This is a development-screen signal, not confirmation.
- v6.1 did not improve v5: runner-matched diverse55 cap-safe 38/55 vs 40/55 (p=.727); a matched hard40 rerun is **v5 31/40 vs v6.1 28/40** (p=.453).
- GRPO-v5d did not beat stock-v5: runner-matched diverse55 cap-safe 38/55 vs 40/55 (p=.625); matched hard40 **31/40 vs 31/40** (p=1.0). Training used 11 prompts × 16 steps; this is a small feasibility run, not a test of scaling.
- SFT was on ritual v4.1 traces, not selective-v5 traces, and tested only on ceiling val-24. It does not answer whether v5 can be distilled.

**Bottom line:** v3/v4.1's forced reasoning ritual is rejected for this model. v5 may help on some hard tasks, but its effect may be noise/selection. SFT transfer, RL scaling, a true system-role prompt, a genuinely non-reasoning model, and human-rated reasoning quality remain untested.

## Critical process finding: parts of the eval comparison are not controlled

1. **Hard40 runner mismatch (identified and controlled):** stock-v5 legacy `eval_method.py` vs batch `eval_batch.py` on identical prompt/model/questions produced only **4/40 identical outputs** and **3 correctness flips** (cap-safe 30/40 serial vs 31/40 batch; 1 serial-only vs 2 batch-only). Runner changes answers, not just latency. We reran the matrix with one manifest-aware batch runner: baseline A=**26/40**, v5=**31/40** (7 wins/2 losses, p=.180); v6.1=28/40 (vs v5 p=.453); GRPO-v5d=31/40 (vs v5 p=1.0). Reports: `msrf/reports/hard40-*-matched.html`.
2. **Diverse55 comparisons are runner-matched:** after cap-safe regrade, v6.1 38/55 vs v5 40/55 (p=.727), GRPO-v5d 38/55 vs stock-v5 40/55 (p=.625). These are the best controlled current comparisons, but still wide and not independent confirmation.
3. **“Fresh” hard slices were selected using calibration outputs.** val-hard40/val-diverse55 were assembled from prompts after measuring the base model on them (K=2, initially with cap issues), then prompt variants were compared repeatedly on those same sets. This is useful for screening by difficulty, but not a sealed confirmatory test. The p-values are descriptive; adaptive prompt selection/multiple tries make them optimistic.
4. **Capped outputs need explicit treatment.** Legacy artifacts lacked cap flags; fallback parsing sometimes credited a lucky answer from unfinished reasoning. New stats/review regrade uses the cap flag: a capped row without explicit `FINAL ANSWER:` or `\\boxed{}` is no-answer; cap counts are shown separately. Cap-safe pooled v5 is +7.4 pp (p=.210), not the earlier raw +8.4 pp (p=.134).

## Five Whys

| level | why | evidence | systemic defense |
|---|---|---|---|
| 1 — symptom | Why do prompt versions show inconsistent wins? | v5 wins on one selected slice; is nearly tied on another; v6.1 loses. | Matched runner, fixed prompt role, cap, sampler and model; fresh confirmation set. |
| 2 — comparison | Why can’t the apparent differences settle the claim? | hard40 serial-vs-batch; sets chosen via calibration; multiple prompt variants screened on same data. | Result manifest + comparator refuses mismatched runs; reserve a blind holdout before exploration. |
| 3 — operational method | Why did v3/v4.1 hurt and v6.1 fail to improve v5? | Mandatory labels/probes caused long ritual; v6.1 added more instructions; 92% of v4.1 traces merely confirmed route. | Keep the *policy* (escalate when needed), delete mandatory output stages. Add only one rule per version and screen it. |
| 4 — construct | Why doesn’t a prompt test prove “human-superior reasoning”? | Verifier checks exact final answer only; strategy, lateral reframing and trace validity have no score. | Operationalise each capability with tasks that require it + blinded trace rubric; do not infer process quality from answer accuracy. |
| 5 — root cause | Why did “MSRF” appear to be one tested hypothesis? | Prompt, message role, model capability, data, distillation, RL and cognition were bundled under one label. | Split into separate preregistered claims (prompt effect → process quality → SFT transfer → RL gain → domain transfer). Never scale downstream legs before upstream passes. |

## Other hidden mismatches / unknowns

### A. The original claim was about a *system prompt*; v5/v6.1 were tested as user-message wrappers

`eval_batch.py` puts the whole prompt template (instructions + `Problem: {{query}}`) in the **user**
message. GRPO pre-renders the same user message. This is internally aligned, but it is not the same
intervention as “system prompt = method, user = question.” v3 did use a system message and was
negative; the short v5 wording has **not** had a matched system-role vs user-role ablation. Do not
call v5 a proven system prompt.

### B. Qwen3.5-4B is a hybrid reasoning model

`enable_thinking=False` disables the explicit `<think>` channel/prefix; it does **not** erase the
reasoning behavior learned in pretraining. So the original “small non-reasoning model” premise was
not actually tested. Test a clearly identified non-reasoning checkpoint if that claim matters.

### C. “Human superpowers” are not operationalised yet

The references in `RATIONALE.md` motivate decomposition, strategy choice, metacognition and checking;
they do not prove that enumerating those ideas in a prompt makes a model reason like a human.
The current exact-answer sets measure answer correctness, not valid reasoning, useful analogy,
lateral reframing, counterfactual search, calibration or transfer. v6.1's broad toolkit also added
text without improving scores. Need targeted tasks + blinded process ratings before making a cognition
claim.

### D. Data volume is a plausible contributor, not the only explanation

- SFT used v4.1 ritual traces; v5-style selective traces have not been distilled.
- GRPO-v5d saw 11 distinct prompts and 16 optimizer steps (128 rollouts), only 84/128 correct, with
  14 capped; this is small for learning a general policy. It found no gain on diverse55.
- However, simply scaling that run is not justified yet: the calibration pool mixes engines/sampling
  settings (oMLX HTTP at top_k=20/cap 1024, then local MLX batch at cap 3072) and has K=2 estimates.
  Its 11-item band is not a robust measure of trainer-relative difficulty.
- More data can reduce variance, but cannot fix a weak/incorrect objective or a mismatched eval.

### E. Teacher traces did not encode the hypothesised method reliably

v4.1: 21/263 traces switched route; 242/263 confirmed. The filter checked final answer + tags, not
whether a route choice was rational, a cross-check independent, or the reasoning correct. SFT therefore
mostly imitated the *shape* of reasoning. The teacher method prompt being absent from the student's
input is not automatically a bug (that can be intentional distillation); the real missing control is
trace quality + exact definition of whether the student is trained with or without a method prompt.

## Systemic corrective actions (priority order)

1. **Matched-runner hard40 audit is done:** serial vs batch changed 3/40 correctness labels. Final all-batched cap-safe matrix: baseline 26/40, v5 31/40, v6.1 28/40, GRPO-v5d 31/40. Matched reports are `msrf/reports/hard40-*-matched.html`.
2. **Freeze an untouched confirmation set (≥120 items) before more prompt tuning.** Do not use it for
   calibration, selection, training, or repeated prompt edits. Calibration items remain train/dev only.
3. **Add run provenance to every eval JSON:** model/adapter hash, prompt role + full prompt SHA,
   chat-template SHA, inference runner/version (serial/batch), sampler (temp/top-p/top-k/seed), cap,
   dataset hash, grader hash, finish/cap status. Pipeline must reject paired comparisons unless the
   declared independent variable is the only difference.
4. **Separate prompt role as its own experiment:** same v5 text/instructions, system role vs user
   wrapper; same runner, model, cap, sampler and untouched holdout. Do not combine with v6.1 wording.
5. **Decide the population claim:** either narrow the thesis to Qwen3.5-4B hybrid, or add a truly
   non-reasoning model. `enable_thinking=False` alone is not a non-reasoning-model test.
6. **Measure process only if it is part of the claim:** define a small blind human rubric (correct
   decomposition, warranted strategy, independent check, useful reframe, concise stopping) and score
   traces sampled from baseline/v5. Keep final-answer score separate.
7. **Only after prompt confirmation, test distillation:** generate concise v5 traces, audit reasoning
   independently (not just final answer/tags), SFT with the intended prompt-free student input, then
   evaluate prompt-free on fresh items. SFT-v4.1 parity does not answer this.
8. **Only then scale RL:** use one calibration engine and sampler identical to GRPO, K=4–8 boundary
   estimates, >100 distinct train prompts, explicit cap-safe reward, and a pre-registered token/quality
   criterion. GRPO-v5d is an underpowered negative feasibility run, not a general RL verdict.

## Verdict

The “mandatory stage-by-stage human reasoning prompt makes a small model dramatically better” claim
is **not supported and should be retired in that form**. Cap-safe v5 results are +7.4 pp pooled (p=.210),
not confirmed. The main blockers are not merely prompt wording: v5's system-role version is untested,
sets were calibration-selected, the hard40 runner changes answers, Qwen is hybrid, calibration and
GRPO samplers differed, and reasoning quality was never measured. Fix provenance and reserve a true
holdout first; then test the smallest contrast that separates those unknowns.
