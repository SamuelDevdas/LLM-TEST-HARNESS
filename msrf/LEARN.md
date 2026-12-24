# MSRF — quick learn sheet

> **Latest scope note (24 Dec 2026).** This sheet describes the MSRF math/answer task (Qwen3.5-4B). Separate Review Bench / CRUXEval / QLoRA work is in `msrf/REVIEW-BENCH-RESEARCH.md`, `msrf/CONSTRAINT-PROMPT-PLAYBOOK.md`, `msrf/FINETUNE-4B-E2E.md` (4B QLoRA proved on held-out CRUXEval; does not test the MSRF v5 method).

Plain-language, one page, to stay in the loop.

## The question in one sentence
Can a short, selective reasoning instruction help Qwen3.5-4B answer harder problems better? If so,
can SFT/RL transfer that behavior into weights? These are separate claims. The broader claim about
“human-like / higher-dimensional reasoning” is not measured by answer accuracy alone.

See `msrf/HYPOTHESIS-STATUS.md` (where the hypothesis stands) + `msrf/RCCA-FAILURES.md`
(wrong-answer taxonomy: 17.5% cap/termination, wins concentrated in bbh_misc).

## The whole process in plain words (start here)

**The question.** Can we make a small 4B model reason better? Two ways: (a) tell it *how* to think
with a prompt, or (b) bake that habit into its weights with fine-tuning / RL.

**The cast.**
- **Qwen3.5-4B** — the small model we run locally (oMLX / mlx_lm) on the M4 Max.
- **Question** — from MATH / BBH / MMLU-Pro or our train pool. Answer is known (`expected`).
- **Prompt template** — text that wraps the question. `A_baseline` = control (question + final-answer request); `msrf-v5.md` = short selective method. In v5/v6 screens the instructions were put in the **user message**, not a separate system role; role itself is untested for short v5.
- **Verifier** — `msrf/rl/rewards.py`, plain code compares the extracted answer with `expected`.
  On a capped trace, fallback number/letter extraction is not enough: unless an explicit
  `FINAL ANSWER:` or `\\boxed{}` was emitted, count it as no-answer. Same verifier is used in eval/RL.
- **Screens** — development sets: `val-24` (ceiling), `val-hard40`, `val-diverse55`. hard40/diverse55 were selected from calibration-probed prompts and reused while tuning; **not untouched confirmation**. Claims need ≥120 reserved fresh items.
- **Teacher** — deepseek-v4.1-flash (OpenRouter) writes worked reasoning traces for SFT.
- **Adapters (LoRA)** — small weight patches: SFT (imitate teacher traces) or GRPO (RL from the
  verifier). The base model is never overwritten.

**One experiment, step by step.**
1. **Gates** — before any GPU: `python msrf/pipeline.py doctor` (lint, preflight, contract check,
   unit tests). The contract check proves eval and training render the same chat prompt.
2. **Baseline** — run the *stock* model on a screen with `A_baseline` → e.g. 25/40.
3. **Change one thing** — e.g. put the v5 prompt on the same screen (`--template msrf-v5.md`),
   same settings (thinking off, temp 0, max_tokens 3072).
4. **Calibration** (for RL) — sample the policy K times per train-candidate prompt; keep prompts
   where it sometimes succeeds (K=2, 1/2 = rough band; repeat boundaries K=4–8). Use the same model,
   local engine, sampler (temp/top-p/top-k), template, thinking mode and cap as GRPO. Exclude capped
   samples. Never calibrate on the untouched confirmation set.
5. **Train** — SFT (show teacher traces) or GRPO (try K answers → reward → push toward the answers
   above the group average). Use `mem_plan.py` for batch size; save `rewards.json`.
6. **Eval** — same screen, same contract, paired: accuracy, Wilson CI, McNemar p, flips, tokens,
   time, capped count. Batched runner (`eval_batch.py`) is ~4× faster than serial.
7. **Review** — `make_review.py` builds an HTML sheet: expected vs both answers, pass/fail chips,
   trace diff, tokens/time, charts, filters (wins / losses / both wrong).
8. **Decide & record** — keep only if pre-registered (p<0.05 and Δ ≥ +8 pp on ≥120 fresh items);
   update `EXPERIMENTS.md`, `HYPOTHESIS-STATUS.md`, `DEFICIENCIES.md`, `LEARN.md`; commit + tag.

**How a single result is read.** `base 21/24 vs v5 19/24; 1 win / 3 losses; p=0.625; 1543 vs 704 tokens`
— same questions both sides, so only the **flips** + **McNemar p** matter; always report tokens/time too.
A change within ±2 items on 24 is noise (Wilson CI ~±13 pp).

**What a command looks like** (use the pipeline, it runs the gates for you):
```bash
python msrf/pipeline.py eval --set val-hard40.json --tag v5hard \
    --template msrf/prompts/msrf-v5.md --compare-with /tmp/pi/msrf-build/evalr-hbase.json
python msrf/pipeline.py calib --src candidates.jsonl --out pool.jsonl \
    --template msrf/prompts/msrf-v5.md      # writes pool-band.jsonl + manifest
python msrf/pipeline.py grpo --grader pool-band.jsonl --out /tmp/pi/msrf-build/adapter \\
    --template msrf/prompts/msrf-v5.md --eval-set val-hard40.json --baseline evalr-stock-v5.json \\
    --hypothesis "v5-conditioned GRPO improves hard accuracy" --criterion "+5pp or p<.05"
```

**What we know today (cap-safe).** v5 pooled hard40+diverse55 = **70/95 vs base 63/95** (+7.4 pp, p=.210); these are calibration-selected development screens, not confirmation. Matched hard40: baseline A 26/40, v5 31/40 (p=.180); v6.1 28/40 (p=.453 vs v5); GRPO-v5d 31/40 (p=1.0 vs v5). On runner-matched diverse55, GRPO-v5d and v6.1 did not beat v5. Original ritual v3/v4.1 prompts hurt; SFT-v4.1 was parity. See `RCCA-THESIS.md`: the open blockers are untouched confirmation, system-role/model scope, and process-quality measurement.

## How GRPO works (30 seconds, no jargon)

```
   prompt ──▶ K answers (same model, T=0.8) ──▶ grade each: right=1, wrong=0
                                              │
                                              ▼
                         compare each to the group average
                         (advantage = what beats the average)
                                              │
                                              ▼
                    nudge the model toward the better answers (LoRA)
```

1. **Try several answers to the same question.** K=8 or 16, sampled at temperature 0.8 so they differ.
2. **Grade each with code** (the same verifier as the test — no human, no LLM judge). Reward = 1 if
   right, 0 if wrong; optional small penalty per 1k tokens so shorter answers are preferred.
3. **Find what was better than average** — the *advantage*: `(reward − group mean) / spread`.
   If all 8 are right, or all 8 wrong, there is no spread → advantage 0 → **no learning**.
   That is why we calibrate prompts to a 30–70 % pass band and why the calibration model
   **must be the policy itself** (Qwen3.5-4B, same template).
4. **Take one small gradient step** that makes the better answers more likely and the worse answers
   less likely. `beta` (KL) is a brake that keeps the model close to its starting point.
5. Repeat 32 steps → **evaluate on unseen questions**: does the score actually go up? If not, revert.

## Our method — the whole loop in one picture

```
  question ──▶ [ prompt: A_baseline | v5 ] ──▶ Qwen3.5-4B ──▶ answer ──▶ verifier (code) ──▶ score
                    │                                                     │
                    │            same chat template, thinking OFF  ◀──────┘  (contract check)
                    ▼
            teacher traces (DeepSeek) ──▶ audit (switch rate!) ──▶ SFT ──▶ GRPO ──▶ sealed eval
```

- **Step 1 — prompt:** does a short selective prompt help? Screens: val-24 → val-hard40 → val-diverse55.
- **Step 2 — traces:** teacher writes worked reasoning; audit that it shows choices, not ritual;
  filter with the verifier.
- **Step 3 — SFT:** show the traces to the 4B (LoRA) — does the reasoning move into the weights?
- **Step 4 — GRPO:** let the model solve prompts itself, reward correct answers, penalise length.
- **Step 5 — eval:** same contract, unseen items; report accuracy + tokens + time + capped; claim
  only if paired McNemar p<0.05 on ≥120 fresh items (Wilson CI always).
- **Every run:** gates first (lint, preflight, contract, trace audit, unit tests) → then GPU →
  then regrade raw outputs (`stats.py`) → then an HTML **review sheet** (`make_review.py`).

## Review pad (fast review + decisions)

**Now (fresh RCCA):** cap-safe v5 on matched batch hard40 = **31/40 vs A_baseline 26/40**
(7 wins/2 losses, p=.180; 5 capped each) — positive direction, not significant. v6.1 = 28/40;
GRPO-v5d = 31/40 (same matched runner). On diverse55, v5 40/55 vs base 38/55; GRPO-v5d 38/55;
v6.1 38/55. Pooled v5 hard40+diverse55 = **70/95 vs 63/95**, p=.210. All are calibration-selected
development screens, not confirmatory. Read `RCCA-THESIS.md` + `DEFICIENCIES.md`.

**Best next evidence:** reserve ≥120 truly untouched items before calibration/tuning; preregister
one prompt comparison. Separately test system-vs-user role / a documented non-reasoning model only
if those remain part of the claim. Reasoning quality needs a blind rubric, not just exact answers.

| # | Decision made | Choice | Why |
|---|---|---|---|
| D1 | System prompt | v3.0 stages → v4/v4.1 ritual (hurt) → **v5 selective** (`msrf/prompts/msrf-v5.md`) | mandatory stages cost tokens and lost accuracy; v5 = short habits + stop rule, only expand when stuck |
| D2 | Control condition | B = "Let's think step by step" | shows whether the structure beats plain CoT |
| D3 | Grading | deterministic extractor/comparator (no LLM judge) | repeatable, free, no drift; same verifier becomes the RL reward |
| D4 | Dataset | **v2 48 sealed items** (MATH L4-5 12, BBH logic 14, abductive 6, counting 4, MMLU-Pro 12); screens: val-24, **val-hard40**, **val-diverse55** | mixed hard categories; each screen is directional only |
| D5 | Models | pilot local Qwen3.5-4B + Gemma-4-E4B-it; ceiling deepseek-v4.1-flash-1214 | latest dense 4B, Unsloth-ready for the M4 Max fine-tune |
| D6 | Success criteria | screen = paired exact McNemar; **claim = p < 0.05 and Δ ≥ +8 pp on ≥120 fresh items** | no moving goalposts; val-24 ceiling made small screens invisible |
| D7 | Training plan | SFT distillation → RL (GRPO) with the same verifier; disjoint pools | keeps the eval sealed; reward = what we measure |
| D8 | Answer format | all conditions end with `FINAL ANSWER: <answer>` instruction | smoke showed naive "last number" grading mis-scored a correct baseline answer; equal format contract makes grading fair |

**Current decision:** do not launch another long RL/SFT run until the matched-runner and untouched-
holdout issues are resolved. The original system-prompt claim, Qwen hybrid vs truly non-reasoning
model, and reasoning-process quality are separate unanswered questions.

**How to review a gate in 60 seconds:** (1) are the success criteria still the ones you agreed?
(2) do the models/tasks match the end goal (distil/RL a 4B on M4 Max)? (3) is anything expensive
or irreversible? If yes/no/no → reply `next`.

## What we're doing, step by step (gates — stop and check each one)
1. **Prompt (done)** — wrote the MSRF v3.0 prompt, frozen.
2. **Design (done)** — what to measure, which models, which tasks, what would count as "proven".
3. **Build the bench (done)** — dataset, graders, configs, smoke test; later: stats CI/McNemar,
   review sheets, contract + trace gates.
4. **Pilot** — small run: baseline vs simple "think step by step" vs MSRF, on 2 small models.
5. **Confirm** — bigger fresh set, same protocol, before claiming anything.
6. **Data generation** — capable model (DeepSeek) writes reasoning traces with MSRF + right answers.
7. **SFT (distil)** — fine-tune the 4B model on those traces with Unsloth on the M4 Max.
8. **RL (GRPO)** — further train with a reward for correct answers (same verifier as eval).
9. **Final eval** — sealed set, *without* any prompt — does the model reason on its own?

## Words you'll see (simple definitions)
- **MSRF prompt (v5)** — short selective text sent with the question: read it once, answer
  directly if clear, otherwise try 2–3 candidate approaches and switch if one fails, check once,
  stop when verified, end with `FINAL ANSWER: <answer>`. Earlier v3/v4.1 multi-stage prompts hurt
  (too long, too ritualised).
- **Condition A** — bare question (no prompt): the baseline.
- **Condition B** — "Let's think step by step." — the classic control. If MSRF doesn't beat this,
  the extra structure adds nothing.
- **Condition C** — MSRF system prompt.
- **Condition E** — the ceiling: a strong model (deepseek-v4.1-flash) with no prompt.
- **Sealed eval** — the 48 test questions are locked; never used for training or tuning.
- **Screens** — val-24 (24 items), val-hard40 (40), val-diverse55 (55): faster sets for iteration.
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
- **Held-out pools.** eval / SFT train / RL train are disjoint; answers never appear in prompts.
- **RL prompt = the v5 prompt now** (GRPO #2); the final no-prompt test is still the long-term
  question (does the method move into the weights?).

## What "proven" means now (pre-registered)
- Screen (val-24 / val-hard40 / val-diverse55): paired exact McNemar, report Wilson CI + flips
- Claim: **p < 0.05 and Δ ≥ +8 pp on ≥ 120 fresh items** (not used for tuning)
- Also report tokens and time: a method that wins accuracy at 2× cost is not a win
- Old pilot criteria (C−A ≥ 10 pp etc.) applied to the failed v3 prompt; keep only as history

## Where we are right now
- ✅ Gate 1 prompt v3.0 — `msrf-gate1`
- ✅ Gate 2 design + stack + RL plan — `msrf-gate2`
- ✅ Gate 3 eval bench built & smoke-tested — `msrf-gate3`
  - v1 dataset (40 items) — superseded by the v2 48-item set at Gate 4b
  - grader.mjs + rl/rewards.py (same spec) → 28/28 self-tests (letter range extended to A-J)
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
- ✅ **Gate 7** SFT (Unsloth MLX LoRA, Qwen3.5-4B): SFT-60 (60 steps, 3.6 ep, lr 2e-4) and the
  corrective **SFT-1ep** (17 steps, 1.1 ep, lr 1e-4, 245 train / 24 val held out).
  **val-24 before/after (strict verifier):** base **0.875** · SFT-60 **0.625** · SFT-1ep **0.875**.
  60-step hurts; 1-epoch only repairs to parity — **no gain**. Mean tokens 704 → 427 (60-step) /
  687 (1-ep). Flips base→model: 60-step 6↓/0↑, 1-ep 2↓/2↑. Details `msrf/RESULTS-SFT.md`.
  `grader.mjs`/`rewards.py` text rule tightened (no raw-output fallback → no Yes/No false pass).
- ✅ **Gate 8** GRPO/RLVR pilot (Unsloth MLX `MLXGRPOTrainer`, reward = verifier): 8 steps,
  16 prompts × 4 generations, max_completion 768. Rewards 14×1 / 18×0 (44 %); advantage non-zero on
  8/32 rows; loss −0.062 at step 6 else 0 (zero-variance groups). Adapter `/tmp/pi/msrf-build/grpo-pilot`.
  Pipeline works end-to-end; too small a pilot to claim improvement. Details `msrf/RESULTS-GRPO.md`.
- ✅ **Gate 8.1** RCCA: stale `correct` regraded (base 21/24 not 22/24), GRPO chat template fix, gates
  (`contract_check`, `audit_traces`, `stats`, `calib_pool`, unit tests)
- ✅ **Gate 8.2** v4.1 prompt screen negative: 19/24 vs 21/24, 2.2× tokens (`msrf-gate8.2`)
- ✅ **Gate 8.3** v5 selective prompt on val-24: 19/24 (ceiling) (`msrf-gate8.3`)
- ✅ **Gate 8.4** v5 on val-hard40: raw 31/40 vs 25/40; cap-safe **30/40 vs 25/40**, 7 wins / 2 losses, p=.180 — weak development signal (`msrf-gate8.4`)
- ✅ **Gate 8.5** wrong-answer RCCA + hypothesis status: 17.5 % cap failures; wins in bbh_misc (`msrf-gate8.5`)
- ✅ **Gate 8.6** val-diverse55 cap-safe 40/55 vs 38/55, p=.791; pooled hard40+diverse55 cap-safe 70/95 vs 63/95 (+7.4 pp), p=.210 — not confirmation (`msrf-gate8.6`)
- ✅ **Gate 8.7** GRPO-v5d: no gain on runner-matched diverse55; hard40 was runner-mismatched (`msrf-gate8.7`)
- ✅ **Gate 8.8** v6.1 did not beat v5 on matched hard40 (28/40 vs 31/40) or diverse55 (38/55 vs 40/55) (`msrf-gate8.8`)
- ✅ Deficiency register D01–D36 (`msrf/DEFICIENCIES.md`), review sheets in `msrf/reports/`
- ✅ **GRPO #2** v5-conditioned feasibility: no gain on matched hard40 (31/40 vs 31/40) or diverse55 (38/55 vs 40/55).
- ⏭ **Next** matched-runner hard40 matrix + truly untouched ≥120-item confirmation; only then SFT v5 traces.
- ⏭ **Gate 9** real-work + process-quality eval (blind rubric) — exact-answer scores alone cannot prove reasoning quality.

---

## What the dataset looks like (real examples from `eval/dataset.yaml`)

The examples below are the original v1 40-item set (history; superseded by the v2 48-item set
shown in the next section). Format: a plain YAML list, one block per item. Fields:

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

## Eval dataset v2 (current) — one real example per category

(v1 examples above show the same format; v2 has 48 sealed items in 5 categories)

```yaml
# math_competition (12) — MATH level 4-5, numeric answer
- vars: {id: math_competition_01, category: math_competition, style: template,
    query: "The two solutions of the equation $x^2+bx+48=0$ are in the ratio of 3 to 1 for some values of $b$. What is the largest possible value of $b$?",
    expected: "16", expected_type: number}

# logic_deduction (14) — BIG-Bench Hard 7-object ordering; natural style = chatty prefix
- vars: {id: logic_deduction_01, style: natural, expected: "A", expected_type: letter,
    query: "Quick question: ...seven birds in fixed order... (A) ... (B) ... Answer with the letter of the correct option."}

# abductive_causal (6) — BBH causal judgement (Yes/No)
- vars: {id: abductive_causal_01, expected: "Yes", expected_type: text,
    query: "How would a typical person answer each of the following questions about causation? ..."}

# counting (4) — BBH object counting
- vars: {id: counting_01, expected: "17", expected_type: number,
    query: "I have two garlics, a cabbage, a stalk of celery, five carrots, ... How many vegetables do I have?"}

# knowledge_mmlu_pro (12) — MMLU-Pro, 10-option multiple choice
- vars: {id: knowledge_mmlu_pro_01, expected: "B", expected_type: letter,
    query: "Find the number that makes the statement true: 48 m = Box mm. A. 5 B. 48,000 C. 48 ... Answer with the letter of the correct option."}
```

## Training data (Gate 6) — what the model learns from

269 kept traces out of 300 train prompts (same schema as eval, **disjoint** from it).
`msrf/datagen/data/train.jsonl` — one JSON per line:

```json
{
  "id": "train_math_competition_011",
  "prompt": [{"role": "user", "content": "We have positive integers $a,$ $b,$ and $c$ ... what is the remainder?"}],
  "completion": [{"role": "assistant", "content": "[UNDERSTAND] - [Restate]: ... [PLAN] ... [SOLVE] ... [VERIFY] ... [ANSWER] ... FINAL ANSWER: 11"}]
}
```

- the **prompt** is only the question — **no MSRF system prompt** → the model must learn to reason
  without being told how
- the **completion** is the teacher's (deepseek-v4.1-flash) full MSRF trace, ~1,100 chars / ~350–600 tokens,
  ending with `FINAL ANSWER: <answer>`
- filtered: shared verifier says correct AND all 5 tags present (dropped: 16 wrong, 14 empty/token-cap,
  1 non-compliant)
- `grader.jsonl` keeps answers apart (id, category, query, expected, expected_type);
  `rejects.jsonl` = dropped ids + reason; `raw.jsonl` = unfiltered teacher output

### How SFT (Gate 7) works — plain language

- base model Qwen3.5-4B (4.57 B params); **LoRA r=16, alpha=16** → 32.5 M trainable params (0.71 %)
- **loss only on the assistant trace** (prompt tokens masked: `train_on_completions=True`)
- 60 optimizer steps, effective batch 16 (8 × 2 grad-accum), lr 2e-4, seq 2048, ~340 tok/s,
  ~15 GB peak, ~25 min on the M4 Max
- adapter saved as a 130 MB `adapters.safetensors`; base weights untouched
- **eval after SFT = prompt A only** (query + `FINAL ANSWER:` line, NO MSRF system prompt) on the
  same sealed 48 items → if accuracy jumps, reasoning moved into the weights, not the prompt;
  also report time-to-completion and tokens per answer

### Training loss — reading the plot (`finetune/loss.svg`)

- `finetune/plot_loss.py` parses `sft.log` and renders `finetune/loss.svg` (pure SVG, no deps)
- loss = cross-entropy **on the assistant trace tokens only** (prompt tokens masked): lower = the
  model predicts the MSRF trace better
- observed: 1.00 at step 1 → noisy warm-up (peak 1.24 at step 2 while LR climbs) → **0.49 by step 16**
  (~50 % drop), then a flat 0.45–0.55 band
- sparkline from the log: `▅█▄▆▆▇▂▂▁▁ ▁▁` (each block = one optimizer step)

## Local code review research

[Review Bench v1](REVIEW-BENCH.md) recorded 11/15 exact reviews plain and 15/15 guided on one ThinkingCap Qwen4 35B pair. Only one verdict changed. [RB1–RB4](EXPERIMENTS.md#review-bench-follow-up) cover repetition, explanation quality, fresh cases and conditional transfer into weights.

## Real-work eval (`eval/realwork/`) — 10 concrete developer tasks

Puzzle benchmarks saturated (A 94.8 % vs E 95.8 %); real work gives range + intuitive interpretation
and stays 100 % objective. Each item = one concrete request on the Skyhaven simulation:

| id | kind | request | pass rule |
|---|---|---|---|
| F1 | text | exact `getRunwayStatus()` when clear | `09L clear` |
| F2 | number | value of `exitX` | `260` |
| F3 | contains_all | the two phases calling `releaseRunway` | exiting + climbing |
| F4 | number | speed when `takeoff-roll` → `climbing` | `39` |
| T1 | number_tol | `sim.time` SK8901 first enters `takeoff-roll` | `52.017 ± 0.15` |
| T2 | number_tol | `sim.time` SK2456 first enters `servicing` | `60.733 ± 0.15` |
| B1 | contains_all | missing call in buggy `exiting` case | `releaseRunway` |
| N1 | contains_all | why two flights never share the runway | `claimRunway` + `currentFlight` |
| I1 | impl_occupancy | implement `occupancyPercentOf(windows)` | 14 hidden unit tests (node) |
| I2 | tests_occupancy | write its node:test file | ref passes + catches ≥3/4 mutants |

Files: `rw_tasks.json`, `rw_grade.mjs`, `eval_realwork.py`, `build_realwork.py`, `README.md`.
Grade a run: `node msrf/eval/realwork/rw_grade.mjs msrf/eval/realwork/rw_tasks.json rw-resp-<tag>.json`.

## Visual eval (`eval/visual/`) — screenshot-graded (V1, V2)

Model writes self-contained HTML → we render it in headless `agent-browser`, screenshot it, and
check **pixels** with PIL (screenshot doubles as evidence):

| id | request | pass check |
|---|---|---|
| V1 | HTML: 200×200 `#e02020` square centred on white page | centre pixel ≈ red, corner ≈ white |
| V2 | HTML + inline SVG 320×200: 3 bars (40/80/120 high; blue/green/red at x=40/120/200) | sample inside each bar ≈ expected colour, bg white |

Files: `visual_tasks.json`, `eval_visual.py` (generate base/sft responses), `visual_grade.py`
(render → screenshot → pixel check; run via the process tool). Screenshots in `/tmp/pi/msrf-build/viz/<tag>/`.

## Latest checkpoint — what the run taught us

- The v4.1 trace set has all the requested sections, but only 21/263 traces show a strategy switch;
  242/263 confirm the chosen route. Required markers are not evidence that the model learned when
  to reason, switch, or stop.
- SFT-v4.1 ties the base (21/24) and uses more tokens/time. The saved v4.1 training prompt contains
  only the question; the teacher method instruction is not carried into the student row.
- The first 16-step GRPO result is invalid for quality claims: its plain-string prompts skipped the
  chat template used by eval. The corrected 32-step run had 156/256 correct training rollouts, but
  held-out score was 20/24 vs strict-regraded base 21/24, with longer/slower answers.
- A stale base result falsely marked a final `No` as correct because “Yes” appeared in its reasoning.
  Always regrade raw outputs with the current verifier; never rely on cached correctness booleans.
- A length penalty measured in characters did not produce shorter held-out outputs. If testing
  thinking efficiency, measure generated tokens and preserve correctness as a constraint.
- The v4.1 method prompt as a system/user message (thinking off, temp 0) scored 19/24 vs base
  21/24 (McNemar p=0.625; 1 win, 3 losses) at 1,543 vs 704 tokens and 30.6 vs 14.1 s per item.
  The mandatory FRAME/ROUTE/REOPEN ritual is a net negative.
- On val-24 the v5 selective prompt also scored 19/24 vs base 21/24 (1 win / 3 losses) at 949
  tokens / 18.7 s — but val-24 is at the ceiling (base 87.5 %, only 3 items of headroom).
- On the harder held-out slice val-hard40 (base 62.5 %), **v5 scored 31/40 = 77.5 % vs base
  25/40 = 62.5 %** — 7 wins / 1 loss, exact McNemar p = 0.070, 1400 vs 1285 tokens (25.1 s).
  First positive signal for the method prompt; needs confirmation on ≥120 fresh hard items.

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
- **sealed** — the 48 eval questions are held out: never shown during prompt work, SFT or RL.
- **chat template** — the text wrapper the model expects around a question (`<|im_start|>user … <|im_start|>assistant`). Training and eval must use the same wrapper; the 13.3 % GRPO run was invalid because training skipped it.
- **enable_thinking** — a Qwen template switch. `False` = answer directly; `True` = write a long hidden reasoning block first. We keep it off (thinking-on was ~4× slower and often never reached the answer).
- **contract check** — automated gate (`contract_check.py`) that proves eval and training render prompts identically. Must print `CONTRACT OK` before any GPU run.
- **GRPO / RLVR** — RL where the model tries K answers per prompt, gets 1 for correct, and is nudged toward answers that beat the group average. RLVR = the reward is a code checker (no human or LLM judge).
- **advantage** — in GRPO: (this answer's reward − group average) / spread. If all K answers are the same (all right or all wrong) advantage = 0 → nothing to learn.
- **zero-variance group** — all K answers got the same reward (no advantage). Mixed groups (e.g. 5/8 right) are what teach.
- **SFT** — supervised fine-tuning: show the model the teacher's worked traces. **LoRA** — a small trainable side-weight file (~0.7 % of params) so fine-tuning fits a Mac; the base model stays untouched.
- **calibration** — sampling the model K times per prompt at temperature 0.8 to measure pass rate. Only prompts that are neither always solved nor always failed (the 30–70 % band) are useful for RL.
- **capped / finish_reason=length** — the model hit the max-token limit before writing an answer. That is "didn't finish", not "wrong": excluded from calibration and reported separately (our 17.5 % cap problem).
- **ceiling effect** — if the base already scores 87.5 % (val-24), only 3 items are left to win; a prompt test there can't see an improvement. Use a harder slice.
- **val-24 / val-hard40 / val-diverse55** — 24-item ceiling screen; 40/55 harder development screens assembled from the train candidate pool. The latter were calibration-exposed and reused for prompt tuning, so they are **not untouched confirmation**. A claim needs ≥120 fresh, reserved items.
- **Wilson 95 % CI** — the honest range around an accuracy: 21/24 = 87.5 % means the truth is likely between 69 % and 96 % → ±2 items is noise.
- **paired McNemar test** — compares the same questions answer-by-answer: counts wins (A right, B wrong) and losses, and gives p. p < 0.05 = likely real; p = 0.07 is suggestive.
- **reward shaping / length penalty** — extra reward for shorter answers; must be per **token** (not per character). The `MSRF_*` env vars set these.
- **KL / beta** — a brake that stops the RL model drifting too far from its starting weights.
- **batch_generate / continuous batching** — generate several prompts at once in MLX; gave ~4× faster evals (6–8 s per item vs 25 s).
- **mem_plan** — estimates batch / sequence length / generations that fit the 128 GB RAM; e.g. batch 32 at seq 2048 ≈ 49 GB peak.
- **RCCA / Five Whys** — root-cause analysis: keep asking why until a process flaw (not a person) is found; every layer gets a preventive gate.
- **deficiency register** — `msrf/DEFICIENCIES.md`, IDs D01–D22 with evidence, status (open/partial/fixed) and fix so nothing is forgotten.
- **review sheet** — HTML per eval (`make_review.py`) with expected answer, both answers, pass/fail chips, trace diff, tokens/time, charts and filters (wins/losses/both wrong).

## Matched A/B log (batched runner, temp 0, thinking off, cap 3072)

- **v6.1 vs A_baseline on val-diverse55**: raw 38/55 vs 38/55; cap-safe regrade **38/55 vs 38/55**
  (baseline capped 5, v6.1 capped 9), 6 wins / 6 losses, exact McNemar **p=1.000**; v6.1 mean 1412
  tokens vs baseline 1059. **No gain, more tokens.** The v6.1 row's raw cached 0.7091 (39/55) dropped to
  38/55 on regrade — a capped-without-final answer; always regrade.
  Sheet: `msrf/reports/diverse55-baseline-v6.1.html`.
