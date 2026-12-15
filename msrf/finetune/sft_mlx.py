#!/usr/bin/env python3
"""Gate 7 — Unsloth MLX LoRA SFT on Qwen3.5-4B (M4 Max).

Trains on msrf/datagen/data/train.jsonl (user query -> assistant MSRF trace; no system prompt).
Run via the process tool (needs Metal GPU outside the bash sandbox):
  HF_HOME=/tmp/pi/hf-cache /tmp/pi/msrf-train-venv/bin/python sft_mlx.py
"""
import json, os, time

os.environ.setdefault('HF_HOME', '/tmp/pi/hf-cache')
os.environ.setdefault('HF_HUB_CACHE', '/tmp/pi/hf-cache/hub')

from datasets import Dataset
from unsloth_zoo.mlx.loader import FastMLXModel
from unsloth_zoo.mlx.trainer import MLXTrainer, MLXTrainingConfig

BASE = os.environ.get('MSRF_BASE_MODEL', '/Users/samue/.omlx/models/unsloth/Qwen3.5-4B')
TRAIN = os.environ.get('MSRF_TRAIN', '/Users/samue/Desktop/2-CODE-PROJECTS/Experiment-projects/Promptfoo-tests/LLM-TEST-HARNESS/msrf/datagen/data/train.jsonl')
OUT = os.environ.get('MSRF_OUT', '/tmp/pi/msrf-build/sft-qwen35-4b')
MAX_STEPS = int(os.environ.get('MSRF_MAX_STEPS', '60'))
SEQ = int(os.environ.get('MSRF_SEQ', '1024'))
BS = int(os.environ.get('MSRF_BS', '8'))
GA = int(os.environ.get('MSRF_GA', '2'))
LR = float(os.environ.get('MSRF_LR', '2e-4'))

rows = [json.loads(l) for l in open(TRAIN) if l.strip()]
ds = Dataset.from_list([{'prompt': r['prompt'], 'completion': r['completion']} for r in rows])
print('train rows', len(ds), flush=True)

t0 = time.time()
model, tokenizer = FastMLXModel.from_pretrained(
    BASE, max_seq_length=SEQ, load_in_4bit=False, text_only=True)
print('loaded model in', round(time.time() - t0, 1), 's', flush=True)

GC = os.environ.get('MSRF_GC', '0') == '1'
CCE = os.environ.get('MSRF_CCE', '1') == '1'
PACKING = os.environ.get('MSRF_PACKING', '1') == '1'
print(f'gc={GC} cce={CCE} packing={PACKING}', flush=True)
model = FastMLXModel.get_peft_model(
    model, r=16, lora_alpha=16, lora_dropout=0.0,
    use_gradient_checkpointing=('mlx' if GC else False))

args = MLXTrainingConfig(
    per_device_train_batch_size=BS,
    gradient_accumulation_steps=GA,
    max_steps=MAX_STEPS,
    learning_rate=LR,
    warmup_steps=5,
    logging_steps=1,
    output_dir=OUT,
    max_seq_length=SEQ,
    packing=PACKING,
    gradient_checkpointing=GC,
    train_on_completions=True,
    use_cce=CCE,
    save_steps=0,
)
print(f'config: BS={BS} GA={GA} seq={SEQ} steps={MAX_STEPS} lr={LR}', flush=True)
trainer = MLXTrainer(model=model, tokenizer=tokenizer, train_dataset=ds, args=args)
trainer.train()
trainer.save_model(OUT)
print('saved adapter to', OUT, flush=True)
