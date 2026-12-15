# Stack — latest Unsloth stack for M4 Max fine-tuning and RL (Dec 2026)

Pinned from PyPI on 2026-12-15 and from the official Unsloth docs (`unsloth.ai/docs`).

## Versions (latest on PyPI, 2026-12-15)

| package | version |
|---|---|
| `unsloth` | 2026.12.9 |
| `unsloth-zoo` | 2026.12.7 |
| `trl` | 1.20.0 |
| `transformers` | 5.27.1 |
| `torch` | 2.15.0 |
| `bitsandbytes` | 0.51.0 |
| `peft` | 0.22.0 |
| `datasets` | 5.2.0 |
| `mlx-lm` | 0.32.2 (fallback path) |

## Docs consulted

- Fine-tuning guide: https://unsloth.ai/docs/get-started/fine-tuning-llms-guide (`.md` + `/llms.txt`)
- RL / GRPO guide: https://unsloth.ai/docs/get-started/reinforcement-learning-rl-guide
- GRPO tutorial: .../reinforcement-learning-rl-guide/tutorial-train-your-own-reasoning-model-with-grpo
- Hyperparameters: .../fine-tuning-llms-guide/lora-hyperparameters-guide
- Datasets guide: .../fine-tuning-llms-guide/datasets-guide
- Model pages: `/docs/models/qwen3.5`, `/docs/models/gemma-4`, `/docs/models/qwen4`
- Requirements: `/docs/get-started/fine-tuning-for-beginners/unsloth-requirements`

## Current Unsloth workflow (docs, Dec 2026)

- `FastLanguageModel.from_pretrained(...)` -> `FastLanguageModel.get_peft_model(...)` -> `SFTTrainer`/`GRPOTrainer`.
- **QLoRA 4-bit** is the recommended starting point; prefer `unsloth/...-unsloth-bnb-4bit`
  (Unsloth dynamic 4-bit) over plain `bnb-4bit`. Train and serve in the same precision when possible.
- **Instruct models** are recommended for chat-template fine-tuning (fewer data than base).
- **RL = GRPO (also GSPO, DR-GRPO supported)**: reward functions/verifiers, prompt-only dataset,
  default ~8 generations per prompt, ~1 step per row/epoch. `GRPOConfig` knobs include
  `loss_type='gspo'|'grpo'|'dr_grpo'`, `epsilon`, `epsilon_high`, `delta`, `mask_truncated_completions`.
- **GRPO memory rule (docs)**: for QLoRA 4-bit the VRAM ~= model parameters; 4B fits comfortably
  on the 128 GB M4 Max. Long context dominates memory, so keep prompts/completions short in the prototype.
- Reward/verifier practice: exact-match verifier + small format reward; avoid reward hacking
  (format-only rewards teach tag spam without solving).

## Apple Silicon (M4 Max, 128 GB) notes

- Unsloth has Apple Silicon support via unslothai/unsloth PR #1289 ("Added Support for Apple
  Silicon") — marked **unoptimized**: triton and bitsandbytes built from source, no GGUF support.
- Plan A: Unsloth QLoRA/SFT on `unsloth/Qwen3.5-4B` (and/or Gemma-4-E4B-it) on MPS.
- Plan B (fallback): `mlx-lm` (0.32.2) LoRA on Apple Silicon — same data contract.
- Plan C: rent a small CUDA GPU if MPS throughput blocks RL.
- The 4B model is the sweet spot: QLoRA 4-bit ~3-5 GB, full bf16 LoRA ~10 GB (of 128 GB).

## Sources saved

- `/tmp/pi/unsloth_guide.md` (fine-tuning guide .md)
- `/tmp/pi/unsloth_rl.md` (RL guide .md)
- Finetuning-Experiments repo: `docs/references/qwen4-b300-finetuning.md`,
  `datasets/codex-corrections-v1/README.md` (our own earlier method notes)
