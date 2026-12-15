#!/usr/bin/env python3
"""Gate 8 — GRPO / RLVR pilot on Qwen3.5-4B (Unsloth MLX) with the shared verifier reward.

Reward = 1.0 if rl/rewards.py says the completion answers the prompt correctly, else 0.0.
Run via the process tool (Metal GPU).

env: MSRF_MAX_STEPS (default 4), MSRF_NUM_GEN (4), MSRF_MAX_COMPLETION (384),
     MSRF_PROMPTS (default 16 prompts), MSRF_OUT (/tmp/pi/msrf-build/grpo-pilot), MSRF_LR (1e-5)
"""
import importlib.util, json, os, random, time
os.environ.setdefault('HF_HOME', '/tmp/pi/hf-cache')
os.environ.setdefault('HF_HUB_CACHE', '/tmp/pi/hf-cache/hub')

from datasets import Dataset
from unsloth_zoo.mlx.loader import FastMLXModel
from unsloth_zoo.mlx.trainer import MLXGRPOTrainer, MLXGRPOConfig

REPO = '/Users/samue/Desktop/2-CODE-PROJECTS/Experiment-projects/Promptfoo-tests/LLM-TEST-HARNESS'
spec = importlib.util.spec_from_file_location('rewards', f'{REPO}/msrf/rl/rewards.py')
rw = importlib.util.module_from_spec(spec); spec.loader.exec_module(rw)

MODEL = '/Users/samue/.omlx/models/unsloth/Qwen3.5-4B'
OUT = os.environ.get('MSRF_OUT', '/tmp/pi/msrf-build/grpo-pilot')
MAX_STEPS = int(os.environ.get('MSRF_MAX_STEPS', '4'))
NUM_GEN = int(os.environ.get('MSRF_NUM_GEN', '4'))
MAX_COMP = int(os.environ.get('MSRF_MAX_COMPLETION', '384'))
N_PROMPTS = int(os.environ.get('MSRF_PROMPTS', '16'))
LR = float(os.environ.get('MSRF_LR', '1e-5'))
MAX_SEQ = int(os.environ.get('MSRF_SEQ', '2048'))

tmpl = open(f'{REPO}/msrf/eval/prompts/A_baseline.txt').read()
grader = {json.loads(l)['id']: json.loads(l) for l in open('/tmp/pi/msrf-build/grader.jsonl')}
rows_all = [json.loads(l) for l in open('/tmp/pi/msrf-build/train.jsonl')]
rng = random.Random(7); rng.shuffle(rows_all)
rows = []
for r in rows_all[:N_PROMPTS]:
    g = grader[r['id']]
    q = r['prompt'][0]['content']
    rows.append({'prompt': tmpl.replace('{{query}}', q), 'query': q,
                 'expected': g['expected'], 'expected_type': g['expected_type']})
ds = Dataset.from_list(rows)
print('RL prompts', len(ds), flush=True)


def reward_fn(prompts, completions, completion_ids=None, expected=None,
              expected_type=None, query=None, **kwargs):
    out = []
    for i, comp in enumerate(completions):
        text = comp[0]['content'] if isinstance(comp, list) else str(comp)
        r = rw.is_correct(text, expected[i], expected_type[i], query[i])
        out.append(1.0 if r['pass_'] else 0.0)
    return out


t0 = time.time()
model, tokenizer = FastMLXModel.from_pretrained(MODEL, max_seq_length=MAX_SEQ, load_in_4bit=False, text_only=True)
print('loaded in', round(time.time() - t0, 1), 's', flush=True)
model = FastMLXModel.get_peft_model(model, r=16, lora_alpha=16, lora_dropout=0.0,
                                    use_gradient_checkpointing=False)

args = MLXGRPOConfig(
    per_device_train_batch_size=NUM_GEN,
    gradient_accumulation_steps=1,
    num_generations=NUM_GEN,
    max_steps=MAX_STEPS,
    learning_rate=LR,
    max_completion_length=MAX_COMP,
    max_seq_length=MAX_SEQ,
    output_dir=OUT,
    logging_steps=1,
    save_steps=0,
    temperature=0.8,
    top_p=0.95,
    beta=0.0,
    log_completions=True,
    num_completions_to_print=4,
)
print('config: steps', MAX_STEPS, 'num_gen', NUM_GEN, 'max_comp', MAX_COMP, 'lr', LR, flush=True)
trainer = MLXGRPOTrainer(model=model, tokenizer=tokenizer, train_dataset=ds, args=args,
                        reward_funcs=[reward_fn])
trainer.train()
trainer.save_model(OUT)
print('saved GRPO adapter to', OUT, flush=True)
