# MSRF — quick learn sheet

Plain-language, one page, to stay in the loop.

## The question in one sentence
Does a structured "thinking recipe" system prompt (MSRF) make small non-reasoning models much
better — enough to close most of the gap to a big capable model?

If yes: turn that reasoning into weights (distillation + RL) so a small 4B model gets it on its own.

## What we're doing, step by step (gates — stop and check each one)
1. **Prompt (done)** — wrote the MSRF v3.0 prompt, frozen.
2. **Design (done)** — what to measure, which models, which tasks, what would count as "proven".
3. **Build the bench (now)** — dataset, graders, configs, smoke test.
4. **Pilot** — small run: baseline vs simple "think step by step" vs MSRF, on 2 small models.
5. **Confirm** — bigger fresh set, same protocol, before claiming anything.
6. **Data generation** — capable model (DeepSeek) writes reasoning traces with MSRF + right answers.
7. **SFT (distil)** — fine-tune the 4B model on those traces with Unsloth on the M4 Max.
8. **RL (GRPO)** — further train with a reward for correct answers (same verifier as eval).
9. **Final eval** — sealed set, *without* any prompt — does the model reason on its own?

## Words you'll see (simple definitions)
- **MSRF prompt** — the system prompt: frame the problem, pick a strategy, solve in steps,
  verify, then give a clear `FINAL ANSWER: ...`.
- **Condition A** — bare question (no prompt): the baseline.
- **Condition B** — "Let's think step by step." — the classic control. If MSRF doesn't beat this,
  the extra structure adds nothing.
- **Condition C** — MSRF system prompt.
- **Condition E** — the ceiling: a strong model (deepseek-v4.1-flash) with no prompt.
- **Sealed eval** — the 40 test questions are locked; never used for training or tuning.
- **Grader / verifier** — code that pulls the answer out of the response and checks it against
  the known answer. Deterministic (no LLM judge), so every run is comparable.
- **Pilot vs confirmatory** — pilot is small (direction only); confirmatory is large and fresh.
- **Distillation (SFT)** — teach the small model by showing it good worked reasoning traces.
- **RL / GRPO / RLVR** — let the model solve problems itself and reward correct answers;
  RLVR = reinforcement learning with verifiable rewards (our exact-answer grader).
- **Why 4B (Qwen3.5-4B)** — small enough to fine-tune on the M4 Max with Unsloth, and
  Unsloth has official support + quantised versions for it.

## Key decisions and why
- **Prompt frozen before the test.** Iterating on the prompt after seeing results would be cheating
  on ourselves (overfitting). Changes only as a new version + commit.
- **No LLM judge.** The answer check is deterministic code → fast, free, repeatable, no drift.
- **Same verifier later becomes the RL reward.** What the test measures is exactly what RL optimises.
- **One variable at a time.** All conditions get the same questions, temp 0, same token budget;
  the only difference is the prompt.
- **Pilot then scale.** 40 items can't prove a 10-point difference; they can only tell us whether
  it is worth spending more. Confirmation needs n ≥ 120 on fresh questions.
- **Models chosen for the end goal** — latest, small, cheap to run and genuinely fine-tunable
  (Qwen3.5-4B + Gemma-4-E4B-it as the two local 4B pilot models; OpenRouter hosts the ceiling).
- **Held-out pools.** eval (40) / SFT train / RL train are disjoint; answers never appear in prompts.
- **RL prompt = query only** — the model must learn the reasoning itself; final eval is prompt-free.

## What "proven" means (pre-registered)
- MSRF beats baseline by ≥ +10 percentage points
- MSRF beats plain step-by-step by ≥ +3 points
- closes ≥ half the gap to the strong model
- ≥ 90 % of MSRF answers are correctly formatted (`FINAL ANSWER:` parseable)
All four → we scale. Format failure → fix prompt. No signal → stop, don't train.

## Where we are right now
- ✅ Prompt v3.0, design, stack pin, RL plan — committed & tagged (`msrf-gate1`, `msrf-gate2`)
- 🛠 Gate 3 in progress: 40-item dataset built (16 GSM8K · 8 MMLU · 8 counting · 8 logic);
  Qwen3.5-4B downloading into the local server; promptfoo installing; next: grader,
  promptfoo configs, preflight, 1-question smoke → commit `msrf-gate3`
