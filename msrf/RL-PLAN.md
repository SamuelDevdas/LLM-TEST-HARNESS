# RL implications for the process (Gate 8 preparation)

We will do RL (GRPO / RLVR) with Unsloth on the M4 Max, not just SFT distillation. Everything
upstream (eval dataset, grader, splits) must be built so that the same assets serve both SFT and RL.

## 1) One verifier for eval and reward

`eval/grader.js` (deterministic extraction + normalisation + exact compare) and
`rl/rewards.py` implement the **same spec**:

1. extract: `FINAL ANSWER: <x>` -> `\boxed{<x>}` -> "the answer is <x>" -> last number/letter
2. normalise: strip `$`, commas, `%`; numbers parsed; letters upper-cased; MC letter accepted
3. compare: exact match (number tolerance 1e-9)

The eval being the reward is the point: what the pilot measures is exactly what RL optimises.
No LLM judge anywhere.

## 2) Three disjoint pools (no leakage)

| pool | content | used by |
|---|---|---|
| `eval` (40 items, sealed) | query + expected + expected_type | gate 4/5/9 evaluation only |
| `sft-train` (gate 6) | query + teacher trace (full MSRF response) | completion-only SFT |
| `rl-train` (gate 8) | query only + expected kept in a keyed answer file | GRPO rollouts + verifier |

- The model NEVER sees the expected answer in a prompt.
- The eval ids must not appear in `sft-train` or `rl-train` (build check at each gate).
- Training prompts come from a fresh sample (different indices/subjects of GSM8K/MMLU + fresh curated items).

## 3) RL prompt format

- GRPO prompt = user query only (no MSRF system prompt) — RL is meant to internalise reasoning
  into weights, not to learn to copy the scaffold.
- Qwen3.5-4B is hybrid reasoning (thinking toggle) — decide at gate 8 whether rollouts run with
  thinking on or off; record it in the config and keep it constant for eval comparison (eval A = query only).
- Evaluation after RL is with prompt A only (query) on the sealed eval + a fresh confirmatory set:
  this is the proof that reasoning internalised rather than the prompt doing the work.

## 4) Reward function design

GRPO reward (`rl/rewards.py`):

- `+1.0` correct (verifier match against `expected`)
- `+0.1` format: contains all five tags AND a parseable `FINAL ANSWER:` line (small weight -> no tag spam)
- `-0.2` if overlong (> 1200 completion tokens) or no parseable answer
- no reward for mentioning the expected string outside an answer line
- optional "proximity" term only for numeric items (closer number -> partial reward) — off by default
  to keep eval and reward identical

Guardrails: log separately (a) exact accuracy (the eval metric) and (b) mean reward; if reward rises
while accuracy stalls -> reward hacking (format term) -> cut the format weight.

## 5) Training stages (gate 6-9)

1. **Gate 6 — teacher trace generation** (`datagen/`): `deepseek/deepseek-v4.1-flash-1214` +
   MSRF prompt on the `sft-train` pool -> keep only traces that pass the verifier + structure
   compliance -> `train.jsonl` = `{"prompt":[{role:user,content:query}], "completion":[{role:assistant,content:trace}]}`
   (completion-only SFT format; no grading notes in the row) + `grader.jsonl` with answers.
2. **Gate 7 — SFT** (`finetune/sft_unsloth.py`): Unsloth QLoRA (completion-only, chat template fixed),
   target `unsloth/Qwen3.5-4B`.
3. **Gate 8 — RL** (`rl/grpo_unsloth.py`): GRPO with `rl/rewards.py` on the prompt-only `rl-train`
   pool — optionally start from the SFT adapter (SFT->RL) and also test RL-from-base.
4. **Gate 9 — final eval**: sealed 40 + fresh confirmatory set, prompt A only; compare
   base vs SFT vs RL vs SFT+RL against the ceiling E.

## 6) RL compute reality on the M4 Max (128 GB)

- GRPO generates `num_generations` completions per prompt (use 4 in the prototype, 8 later).
- 4B QLoRA fits easily; context length is the memory driver -> keep `max_completion_length` 512-1024
  and prompts short for the prototype.
- MPS throughput is the bottleneck: start with ~100 prompts x 4 generations to measure step time
  before scaling rows or generations; if it is unusable, switch to a small CUDA GPU for RL only
  (data contract unchanged).
- Pin the stack (see `STACK.md`); Apple Silicon Unsloth support needs triton/bitsandbytes built
  from source — treat as a gate-7/8 risk with MLX-LM LoRA as fallback.
