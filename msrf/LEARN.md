# MSRF — quick learn sheet

Plain-language, one page, to stay in the loop.

## The question in one sentence
Does a structured "thinking recipe" system prompt (MSRF) make small non-reasoning models much
better — enough to close most of the gap to a big capable model?

If yes: turn that reasoning into weights (distillation + RL) so a small 4B model gets it on its own.

## Review pad (fast review + decisions)

**Now:** Gate 3 (build the bench) is in progress — 40-item dataset built, promptfoo installed,
the two local 4B models are downloading; next: grader + configs + preflight + smoke.

| # | Decision made | Choice | Why |
|---|---|---|---|
| D1 | System prompt | MSRF v3.0: understand → plan (1-3 strategies) → solve → verify → answer | grounded in Pólya's 4 phases, self-verification, metacognition; fixes the contradictions of the old prompt |
| D2 | Control condition | B = "Let's think step by step" | shows whether the structure beats plain CoT |
| D3 | Grading | deterministic extractor/comparator (no LLM judge) | repeatable, free, no drift; same verifier becomes the RL reward |
| D4 | Dataset | 40 sealed items: 16 GSM8K · 8 MMLU · 8 counting · 8 logic/abductive | numeric + multiple-choice + letter counting + abduction; small pilot size |
| D5 | Models | pilot local Qwen3.5-4B + Gemma-4-E4B-it; ceiling deepseek-v4.1-flash-1214 | latest dense 4B, Unsloth-ready for the M4 Max fine-tune |
| D6 | Success criteria | Δ(C−A) ≥ 10 pp · C > B by ≥ 3 pp · gap-to-ceiling closed ≥ 50 % · compliance ≥ 90 % | fixed before running — no moving goalposts |
| D7 | Training plan | SFT distillation → RL (GRPO) with the same verifier; disjoint pools | keeps the eval sealed; reward = what we measure |
| D8 | Answer format | all conditions end with `FINAL ANSWER: <answer>` instruction | smoke showed naive "last number" grading mis-scored a correct baseline answer; equal format contract makes grading fair |

**Your decision needed now:** none — direction chosen: **proceed to data generation + RL pilot**
(the accuracy claim was falsified on 2026 4B models: A 94.8 % vs E 95.8 %, prompt *hurts* C 84.4 %).
Rapid iteration loop now: Gate 6 teacher traces -> SFT -> GRPO -> eval with **multi-metrics**
(quality + tokens + time-to-completion + compliance) on eval v2 **+ a real-work slice**.

**How to review a gate in 60 seconds:** (1) are the success criteria still the ones you agreed?
(2) do the models/tasks match the end goal (distil/RL a 4B on M4 Max)? (3) is anything expensive
or irreversible? If yes/no/no → reply `next`.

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
- ✅ Gate 1 prompt v3.0 — `msrf-gate1`
- ✅ Gate 2 design + stack + RL plan — `msrf-gate2`
- ✅ Gate 3 eval bench built & smoke-tested — `msrf-gate3`
  - 40-item dataset (16 GSM8K · 8 MMLU · 8 counting · 8 logic), 28 template / 12 natural
  - grader.mjs + rl/rewards.py (same spec) → 24/24 self-tests
  - preflight OK · promptfoo 0.128.0 configs valid
  - smoke: pilot 5/6 pass · ceiling 1/1 pass (1 question × 3 prompts × 2 local models)
- ✅ Gate 4 pilot (v1, 40 items) — `msrf-gate4` → PILOT FAIL (ceiling effect; A 90 · B 95 · C 95 · E 97.5)
- ✅ Gate 4b pilot (v2, 48 harder items: MATH L4-5, BBH, MMLU-Pro) — `msrf-gate4b` → **PILOT FAIL again**
  - A **94.8 %** · B 85.4 % · C 84.4 % · E 95.8 % · Δ(C−A) −10.4 pp · Δ(C−B) −1.0 pp · compliance 93.8 %
  - still at ceiling (1 pp headroom) **and the prompt hurts** (12 A→C flips wrong vs 2 right)
  - full numbers + options: `msrf/RESULTS-v2.md`
- ✅ **Gate 6** teacher data generation — 300 prompts -> deepseek-v4.1-flash-1214 + MSRF v3.0 traces
  -> filtered **269/300 kept** (89.7%): 16 wrong, 14 empty/token-cap, 1 non-compliant
  -> `datagen/data/train.jsonl` (user query -> assistant trace) + `grader.jsonl` (decontamination ✓;
  details `msrf/datagen/README.md`)
- ⏭ **Gate 7** Unsloth QLoRA SFT Qwen3.5-4B — **Gate 8** GRPO/RLVR — **Gate 9** eval v2 + real-work
  slice, reporting **quality · tokens · time-to-completion · compliance**

---

## What the dataset looks like (real examples from `eval/dataset.yaml`)

Format: a plain YAML list, one block per item. Fields:

| field | role |
|---|---|
| `id` | short unique name (`gsm8k_01`, `mmlu_03`, `count_02`, `logic_04`) |
| `category` | which of the 4 task families |
| `style` | `template` = clean question; `natural` = same kind with a chatty prefix |
| `query` | **the text the model sees** — the question only, no hint of the answer |
| `expected` | the correct answer — used ONLY by the grader, never shown to the model |
| `expected_type` | `number` / `letter` / `text` — tells the grader how to compare |

**1 — math word problem (16 of 40, GSM8K)**
```yaml
- vars:
    id: "gsm8k_01"
    category: "math_gsm8k"
    style: "template"
    query: |-
      Tom's ship can travel at 10 miles per hour.  He is sailing from 1 to 4 PM.  He then travels back at a rate of 6 mph.  How long does it take him to get back?
    expected: "5"
    expected_type: "number"
```

**2 — multiple choice (8 of 40, MMLU)**
```yaml
- vars:
    id: "mmlu_01"
    category: "knowledge_mmlu"
    style: "template"
    query: |-
      If a pentagon P with vertices at (– 2, – 4), (– 4, 1), (–1, 4), (2, 4), and (3, 0) is reflected across the line y = x to get a new pentagon, P’, then one of the vertices of P’ is

      A. (0, – 3)
      B. (4, 1)
      C. (2, 2)
      D. (– 4, –2)

      Answer with the letter of the correct option.
    expected: "D"
    expected_type: "letter"
```

**3 — counting puzzle (8 of 40, strawberry-style)**
```yaml
- vars:
    id: "count_01"
    category: "counting"
    style: "template"
    query: |-
      How many times does the letter "r" appear in the word "strawberry"?
    expected: "3"
    expected_type: "number"
```

**4 — logic / abductive (8 of 40) — note the `natural` style prefix**
```yaml
- vars:
    id: "logic_01"
    category: "logic_abductive"
    style: "natural"
    query: |-
      Help me out with this one: All engineers who worked on the bridge are licensed. Maya worked on the bridge. Is Maya licensed? Answer YES or NO.
    expected: "YES"
    expected_type: "text"
```

Lengths (approximate tokens, 1 token ≈ 4 chars):

| category | n | question size (chars) | ≈ tokens |
|---|---|---|---|
| math (GSM8K) | 16 | 123 – 696 (median 192) | ~48 |
| knowledge (MMLU) | 8 | 141 – 474 (median 272) | ~68 |
| counting | 8 | 63 – 90 (median 68) | ~17 |
| logic / abductive | 8 | 58 – 176 (median 130) | ~33 |

## The same question under each condition

The model always receives the identical `query`. Only the prompt wrapper changes:

| condition | what is sent |
|---|---|
| **A** baseline | user message = `query` |
| **B** simple CoT | user message = `Let's think step by step.\n\n` + `query` |
| **C** MSRF | system message = `msrf/prompts/msrf-full.md` · user message = `query` |
| **E** ceiling | strong model, user message = `query` (no system prompt) |

What a good **C** answer looks like (shortened):
```
[UNDERSTAND] ... [PLAN] ... [SOLVE] ... [VERIFY] ...
[ANSWER]
[Summary] ...
[Confidence] 0.9
FINAL ANSWER: D
```
The grader reads the `FINAL ANSWER:` line (or `\boxed{}`, or “the answer is …”, or last number)
and compares it to `expected` — `D` == `D` → pass.

## Small jargon, decoded

- **promptfoo** — the test runner: takes a list of prompts × models × test questions, calls the APIs,
  and records pass/fail per assertion (we use it as our bench).
- **vars** — the per-question variables from the dataset that get substituted into `{{query}}`.
- **assertion** — the pass/fail check attached to each response (`grader.js`).
- **temperature 0** — model samples deterministically (same input → nearly same output) so re-runs
  are comparable.
- **max_tokens** — the generation budget; kept generous and equal across conditions so no condition
  runs out of tokens and scores 0 by accident.
- **preflight** — a script that checks the dataset/config/grader before spending any money on API calls.
- **smoke test** — run 1 question through every condition to prove the wiring works before the full run.
- **sealed** — the 40 eval questions are held out: never shown during prompt work, SFT or RL.
