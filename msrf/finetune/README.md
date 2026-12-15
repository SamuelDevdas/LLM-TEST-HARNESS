# Gate 7 — Unsloth MLX LoRA SFT (Qwen3.5-4B, M4 Max 128 GB)

**Stack** (in `/tmp/pi/msrf-train-venv`, created with uv + `uv pip install unsloth`):
`unsloth 2026.12.9` · `unsloth-zoo 2026.12.7` (new MLX stack: `unsloth_zoo.mlx.loader.FastMLXModel`,
`unsloth_zoo.mlx.trainer.MLXTrainer`) · `mlx 0.32.5` · `mlx-lm 0.32.2` · `mlx-vlm 0.8.4` ·
`transformers 5.18.0` · `trl 1.19.0` · `torch 2.14.1` · `peft 0.22.0`

**Data:** `msrf/datagen/data/train.jsonl` — 269 rows, `prompt` = [user query],
`completion` = [assistant MSRF trace]; no system prompt. `train_on_completions=True` (loss on the
trace only; prompt/completion row format required by MLXTrainer).

**Important:** the bash sandbox blocks the Metal GPU (`AGXDeviceUserClient`), so training must run
outside it (the `process` tool was used) — `mlx.default_device()` is `Device(gpu, 0)` there.
Set `HF_HOME=/tmp/pi/hf-cache` inside the sandbox (the default cache is not writable).

**Config (`sft_mlx.py`):**
- base: `~/.omlx/models/unsloth/Qwen3.5-4B` (local 8.7 GB safetensors), `load_in_4bit=False`
- LoRA: r=16, alpha=16, dropout 0 → **32,464,896 trainable params (0.71 % of 4.57 B)**
- `per_device_train_batch_size` 2 · `gradient_accumulation_steps` 4 · `max_steps` 60 · lr 2e-4 (linear)
- `max_seq_length` 2048 · `train_on_completions=True` · gradient checkpointing `'mlx'` · `use_cce=False`
- peak memory ~11.9 GB · ~300 tok/s

**Smoke (2 steps, 30 s):** loss 1.1148 → 1.1520 (avg 1.1304), adapter saved (130 MB `adapters.safetensors`).

**Full run:** 60 steps (~15 min) → adapter at `/tmp/pi/msrf-build/sft-qwen35-4b`.

**Run:**
```
HF_HOME=/tmp/pi/hf-cache MSRF_MAX_STEPS=60 MSRF_OUT=/tmp/pi/msrf-build/sft-qwen35-4b \
  /tmp/pi/msrf-train-venv/bin/python msrf/finetune/sft_mlx.py
```
