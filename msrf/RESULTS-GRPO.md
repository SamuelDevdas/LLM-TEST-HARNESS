# Gate 8 — GRPO / RLVR pilot (Unsloth MLX, verifier reward)

**Setup:** Qwen3.5-4B base + LoRA r16; reward = `rl/rewards.py` (1.0 if the extracted answer matches
expected, else 0.0); 16 prompts from the train pool × **num_generations=4**, `max_completion_length=768`,
`max_seq_length=2048`, temperature 0.8, top_p 0.95, beta 0.0, lr 1e-5 linear, **8 optimizer steps**,
batch 4 completions/step. `grpo_mlx.py` via Unsloth `MLXGRPOTrainer` + `MLXGRPOConfig`.
Runtime 186.6 s, ~9–13 GB peak, 23,717 tokens.

## What happened

- Rewards recorded on 32 rollout rows: **14 × 1.0, 18 × 0.0** → 44 % correct rollouts.
- **Advantage non-zero on 8/32 rows** — most groups were all-0 or all-1 (zero variance → no gradient).
  Only 1 of 8 steps had a non-zero loss (step 6: −0.0620).
- First smoke (`max_completion=256`) had **all rewards 0 → advantage 0 → loss 0** because completions
  truncated before the answer; fixed by `max_completion=768`, `max_seq_length=2048`.
- Adapter saved: `/tmp/pi/msrf-build/grpo-pilot` (88 MB).

## Interpretation

- The RLVR loop works end-to-end (generate → verifier → group advantage → clipped policy loss).
- With 8 steps and 16 prompts the update is tiny; no evaluation was run — this is a **pipeline pilot**,
  not evidence of improvement.
- To actually test RLVR: more steps (hundreds), more prompts (full 269 / fresh RL pool), larger
  `num_generations` for group variance, and reward shaping (format bonus / partial credit) for
  groups with zero variance.

Files: `msrf/rl/grpo_mlx.py`, log `/tmp/pi/msrf-build/grpo-pilot.log`.
