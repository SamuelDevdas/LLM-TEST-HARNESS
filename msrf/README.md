# MSRF — Multi-Strategy Reasoning Framework: experiment + distillation + RL

Goal: test whether the MSRF v3.0 system prompt raises the quality of small non-reasoning models
enough to close most of the gap to a capable model; if yes, turn the reasoning into weights —
distil (SFT) and/or RL (GRPO with verifiable rewards) a 4B model on the M4 Max (128 GB) with Unsloth.

## Gate map (one commit + tag per gate)

| Gate | Deliverable | Tag |
|---|---|---|
| 1 | prompt v3.0 frozen (`prompts/msrf-full.md`, `msrf-compact.md`, `RATIONALE.md`) | `msrf-gate1` |
| 2 | experiment design + model selection + stack + repo plan (`DESIGN.md`, this file, `STACK.md`, `RL-PLAN.md`) | `msrf-gate2` |
| 3 | eval bench built: dataset.yaml, promptfoo configs, `grader.js` (+ python mirror `rl/rewards.py`), `preflight.mjs`, `score.mjs`, smoke run | `msrf-gate3` |
| 4 | pilot run (A/B/C x 2 local 4B models + ceiling E) -> decision | `msrf-gate4` |
| 5 | confirmatory scale (fresh n>=120) + RL prompt pool + difficulty calibration (k-sample pass rate) | `msrf-gate5` |
| 6 | teacher data generation: deepseek-v4.1-flash-1214 + MSRF on separate prompt pool -> `train.jsonl` | `msrf-gate6` |
| 7 | Unsloth completion-only LoRA SFT on Qwen3.5-4B (M4 Max) | `msrf-gate7` |
| 8 | Unsloth GRPO / RLVR with the same verifier (`rl/rewards.py`) | `msrf-gate8` |
| 9 | final eval: sealed set, prompt A only (does reasoning internalise?) | `msrf-gate9` |

Stop rules: a gate is only opened after the previous gate's exit criteria pass. If the pilot
fails its pre-registered criteria, stop and do not build the training pipeline on it.

## Planned repo layout

```
msrf/
├── README.md            (this file: gate map, layout, run commands)
├── DESIGN.md            gate 2: hypothesis, conditions, models, dataset spec, grading
├── STACK.md             pinned Unsloth/TRL/Transformers stack + Apple Silicon notes
├── RL-PLAN.md           RL implications: verifier = grader, disjoint pools, reward design
├── prompts/             gate 1
│   ├── msrf-full.md
│   ├── msrf-compact.md
│   └── RATIONALE.md
├── eval/                gate 3-5
│   ├── dataset.yaml             40 sealed pilot items (id, category, style, query, expected, expected_type)
│   ├── build_dataset.py         reproducible builder (GSM8K sample + MMLU fetch + curated counting/logic)
│   ├── grader.js                deterministic extractor + comparator (promptfoo JS assertion)
│   ├── promptfooconfig.*.yaml   conditions A/B/C + ceiling E; smoke + pilot configs
│   ├── preflight.mjs            config/dataset/grader self-tests, no API calls
│   ├── score.mjs                accuracy, deltas, gap-closed, compliance, CI
│   └── results/                 raw + summary outputs
├── datagen/             gate 6
│   ├── train_prompts.yaml       separate pool, disjoint from eval
│   ├── generate_traces.py       teacher deepseek-v4.1-flash-1214 + MSRF -> filter pass -> train.jsonl
│   └── data/                    train.jsonl, grader.jsonl (answers separate)
├── finetune/            gate 7
│   └── sft_unsloth.py           completion-only LoRA SFT (Qwen3.5-4B)
└── rl/                  gate 8
    ├── rewards.py               verifier (same logic as grader.js) + format/length terms
    └── grpo_unsloth.py          GRPO/GSPO training on prompt-only dataset
```

Only the gate-3 files are created at gate 3. Later folders are created at their gate — no
placeholder files.

## Rules

- Prompt is frozen (gate 1). Any change is a new prompt version + new commit, never a silent edit.
- Eval items are sealed: the 40 items never appear in SFT or RL training.
- Grading is deterministic (no LLM judge); the same verifier is the RL reward function.
- One checkpoint commit + tag per gate; all experiment settings recorded in DESIGN.md before running.
