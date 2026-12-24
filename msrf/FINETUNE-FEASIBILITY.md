# Fine-tuning feasibility smoke (M4 Max 128 GB, MLX)

Environment: `/tmp/pi/qwen-ft-venv` (Python 3.13 via uv), `mlx-lm 0.32.2`; native
`mlx_lm.lora` QLoRA on MLX 4-bit checkpoints (no Unsloth/CUDA needed). 10/2-iteration
smoke on a 30-example CRUXEval chat set (mask-prompt, batch 1, seq 512, rank 8, 16
layers).

| Model | Iter time | Max RSS | Peak footprint | Trainable | Adapter | Result |
|---|---:|---:|---:|---:|---:|---|
| Qwen3.5-4B-MLX-4bit (2.9 GB) | 0.5–1.7 s | 3.8 GB | 16.4 GB | 8.1 M (0.193%) | 32 MB | works, 10 iters in 25.6 s |
| Qwen3.8-27B-4bit (15 GB) | 3.5–3.8 s | 16.6 GB | 32.4 GB | 14.6 M (0.054%) | 58 MB | works natively (Qwen3_5 VLM arch), 2 iters in 20.5 s |

Conclusions:
- **Fastest optimal local recipe:** QLoRA via `mlx_lm.lora` on 4-bit MLX models with
  `--mask-prompt`; 4B for rapid iteration, 27B QLoRA is feasible (~3.5 s/step, 32 GB
  peak) for a stronger demo. Unsloth is unnecessary for these sizes unless a 20-step
  throughput smoke shows a real win on the exact checkpoint.
- Both fit comfortably in 128 GB; unload oMLX/Splash before training (one GPU job).
- Training smoke only: no quality claim. A real demonstration still needs the verified
  train split, oracle+RB2 filtered teacher traces, prompt-free SFT, and fresh sealed
  evaluation.
