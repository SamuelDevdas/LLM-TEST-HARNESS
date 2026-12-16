#!/usr/bin/env python3
"""Gate 8 — GRPO / RLVR pilot on Qwen3.5-4B (Unsloth MLX) with the shared verifier reward.

Reward = 1.0 if rl/rewards.py says the completion answers the prompt correctly, else 0.0.
Run via the process tool (Metal GPU).

env: MSRF_MAX_STEPS (4), MSRF_NUM_GEN (4), MSRF_MAX_COMPLETION (384),
     MSRF_PROMPTS (16), MSRF_GRADER (JSONL, repo grader by default),
     MSRF_TMPL (prompt template path, default A_baseline.txt; e.g. msrf/prompts/msrf-v5.md),
     MSRF_STRUCT (0), MSRF_LEN_PEN (0; per 1k tokens when completion_ids present),
     MSRF_BETA (0), MSRF_OUT, MSRF_LR (1e-5)
"""
import hashlib, importlib.util, json, os, random, sys, time
os.environ.setdefault('HF_HOME', '/tmp/pi/hf-cache')
os.environ.setdefault('HF_HUB_CACHE', '/tmp/pi/hf-cache/hub')

from datasets import Dataset
from unsloth_zoo.mlx.loader import FastMLXModel
from unsloth_zoo.mlx.trainer import MLXGRPOTrainer, MLXGRPOConfig

REPO = '/Users/samue/Desktop/2-CODE-PROJECTS/Experiment-projects/Promptfoo-tests/LLM-TEST-HARNESS'
sys.path.insert(0, REPO)
from msrf.eval.provenance import is_reserved_holdout
spec = importlib.util.spec_from_file_location('rewards', f'{REPO}/msrf/rl/rewards.py')
rw = importlib.util.module_from_spec(spec); spec.loader.exec_module(rw)

MODEL = '/Users/samue/.omlx/models/unsloth/Qwen3.5-4B'
OUT = os.environ.get('MSRF_OUT', '/tmp/pi/msrf-build/grpo-pilot')
os.makedirs(os.path.dirname(OUT) or '.', exist_ok=True)
_CFG = json.loads(open(f'{REPO}/msrf/eval/eval_config.json').read())
EVAL_CAP = int(os.environ.get('MSRF_EVAL_CAP', _CFG.get('screen_max_tokens', _CFG.get('max_tokens', 3072))))
MAX_STEPS = int(os.environ.get('MSRF_MAX_STEPS', '4'))
NUM_GEN = int(os.environ.get('MSRF_NUM_GEN', '4'))
MAX_COMP = int(os.environ.get('MSRF_MAX_COMPLETION', str(EVAL_CAP)))
N_PROMPTS = int(os.environ.get('MSRF_PROMPTS', '16'))
LR = float(os.environ.get('MSRF_LR', '1e-5'))
MAX_SEQ = int(os.environ.get('MSRF_SEQ', str(max(4096, MAX_COMP))))
if MAX_COMP != EVAL_CAP:
    raise SystemExit(f'MSRF_MAX_COMPLETION={MAX_COMP} != eval/calibration cap {EVAL_CAP} — use the same cap in calib/train/eval (D24/D25)')
if MAX_SEQ < MAX_COMP:
    raise SystemExit(f'MSRF_SEQ={MAX_SEQ} < MSRF_MAX_COMPLETION={MAX_COMP} — prompt+completion must fit in seq')

TMPL_PATH = os.environ.get('MSRF_TMPL', f'{REPO}/msrf/eval/prompts/A_baseline.txt')
tmpl = open(TMPL_PATH).read()
GR_FILE = os.environ.get('MSRF_GRADER', f'{REPO}/msrf/datagen/data/grader.jsonl')
CALIB_MANIFEST = os.environ.get('MSRF_CALIB_MANIFEST', GR_FILE + '.manifest.json')
if os.environ.get('MSRF_REQUIRE_CALIB_MANIFEST') == '1' or 'band' in os.path.basename(GR_FILE):
    if not os.path.exists(CALIB_MANIFEST):
        raise SystemExit(f'calibration manifest missing: {CALIB_MANIFEST}; use pipeline.py calib (D28)')
    _cm = json.loads(open(CALIB_MANIFEST).read())
    _want = hashlib.sha256(tmpl.encode()).hexdigest()
    if _cm.get('template_sha256') != _want:
        raise SystemExit('calibration prompt hash != GRPO prompt hash (D22)')
    if int(_cm.get('max_tokens', -1)) != MAX_COMP:
        raise SystemExit('calibration cap != GRPO completion cap (D24/D25)')
    if (_cm.get('model') not in (MODEL, os.path.basename(MODEL))
            or float(_cm.get('temperature', -1)) != 0.8
            or float(_cm.get('top_p', -1)) != 0.95
            or int(_cm.get('top_k', -1)) != 0):
        raise SystemExit('calibration model/sampler != GRPO model/sampler (D28)')
gl = [json.loads(line) for line in open(GR_FILE)]
rng = random.Random(7); rng.shuffle(gl)
rows = []
if is_reserved_holdout(GR_FILE):
    raise SystemExit('reserved confirmation holdout: GRPO training is forbidden')
for g in gl[:N_PROMPTS]:
    q = g['query']
    rows.append({'id': g['id'], 'prompt': tmpl.replace('{{query}}', q), 'query': q,
                 'expected': g['expected'], 'expected_type': g['expected_type']})
STRUCT = float(os.environ.get('MSRF_STRUCT', '0'))
LEN_PEN = float(os.environ.get('MSRF_LEN_PEN', '0'))  # per 1k generated tokens (fallback chars//4)
BETA = float(os.environ.get('MSRF_BETA', '0'))
STEP_STATS = []


def reward_fn(prompts, completions, completion_ids=None, expected=None,
              expected_type=None, query=None, **kwargs):
    out, lens, toks, correct, trunc, capped_no_answer = [], [], [], [], [], []
    has_ids = completion_ids is not None and len(completion_ids) == len(completions)
    for i, comp in enumerate(completions):
        text = comp[0]['content'] if isinstance(comp, list) else str(comp)
        r = rw.is_correct(text, expected[i], expected_type[i], query[i])
        n_tokens = len(completion_ids[i]) if has_ids else max(1, len(text) // 4)
        is_capped = n_tokens >= MAX_COMP
        has_explicit_answer = r['via'].startswith(('final_answer', 'boxed'))
        # A lucky number/letter in an unfinished chain is not a completed answer.
        is_right = bool(r['pass_']) and not (is_capped and not has_explicit_answer)
        reward = 1.0 if is_right else 0.0
        if is_right and STRUCT and '[ROUTE]' in text and '[REOPEN]' in text and ('[Switching to' in text or '[Route confirmed' in text):
            reward += STRUCT
        if LEN_PEN:
            reward -= LEN_PEN * n_tokens / 1000.0
        out.append(reward)
        lens.append(len(text))
        toks.append(n_tokens)
        correct.append(int(is_right))
        trunc.append(int(is_capped))
        capped_no_answer.append(int(is_capped and not has_explicit_answer))
    n = len(out)
    mean = sum(out) / n if n else 0.0
    variance = sum((value - mean) ** 2 for value in out) / n if n else 0.0
    STEP_STATS.append({'call': len(STEP_STATS), 'n': n, 'mean_reward': round(mean, 4),
                       'reward_std': round(variance ** 0.5, 4), 'correct': sum(correct),
                       'mean_chars': round(sum(lens) / n, 1) if n else 0.0,
                       'mean_tokens': round(sum(toks) / n, 1) if n else 0.0,
                       'capped': sum(trunc), 'capped_no_answer': sum(capped_no_answer),
                       'capped_explicit_answer': sum(trunc) - sum(capped_no_answer),
                       'token_ids_available': has_ids,
                       'len_pen_per_1k_tokens': LEN_PEN,
                       'zero_variance': variance == 0.0, 'rewards': [round(x, 4) for x in out]})
    with open(OUT + '.rewards.json', 'w') as f:
        json.dump(STEP_STATS, f, indent=1)
    if len(STEP_STATS) <= 6:
        cap_ratio = sum(trunc) / max(1, n)
        limit = float(os.environ.get('MSRF_ABORT_CAP', '0.3'))
        if cap_ratio > limit:
            raise SystemExit(f'ABORT step {len(STEP_STATS)}: {cap_ratio:.0%} of rollouts capped at {MAX_COMP} tokens (limit {limit:.0%}) — raise cap or fix prompt/data')
    return out


t0 = time.time()
model, tokenizer = FastMLXModel.from_pretrained(MODEL, max_seq_length=MAX_SEQ, load_in_4bit=False, text_only=True)
print('loaded in', round(time.time() - t0, 1), 's', flush=True)
model = FastMLXModel.get_peft_model(model, r=16, lora_alpha=16, lora_dropout=0.0,
                                    use_gradient_checkpointing=False)

# Unsloth treats a plain-string prompt as already rendered. Match eval_adapter.py exactly.
def _chatfmt(text):
    messages = [{'role': 'user', 'content': text}]
    try:
        return tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True,
                                             enable_thinking=False)
    except TypeError:
        return tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)

for row in rows:
    row['prompt'] = _chatfmt(row['prompt'])
ds = Dataset.from_list(rows)
print('RL prompts', len(ds), 'struct', STRUCT, 'len_pen', LEN_PEN, 'beta', BETA,
      'chatfmt=on', 'grader', GR_FILE, 'tmpl', TMPL_PATH, flush=True)
def _sha(path):
    return hashlib.sha256(open(path, 'rb').read()).hexdigest()[:16]
manifest = {'template': TMPL_PATH, 'template_sha': _sha(TMPL_PATH), 'grader': GR_FILE,
            'grader_sha': _sha(GR_FILE), 'steps': MAX_STEPS, 'num_gen': NUM_GEN,
            'max_completion': MAX_COMP, 'seq': MAX_SEQ, 'lr': LR,
            'temperature': 0.8, 'top_p': 0.95, 'top_k': None,
            'len_pen_per_1k_tokens': LEN_PEN, 'beta': BETA, 'struct': STRUCT,
            'abort_capped_ratio': float(os.environ.get('MSRF_ABORT_CAP', '0.3')),
            'hypothesis': os.environ.get('MSRF_HYPOTHESIS', ''),
            'success_criterion': os.environ.get('MSRF_SUCCESS_CRITERION', '')}
json.dump(manifest, open(OUT + '.manifest.json', 'w'), indent=1)
print('MANIFEST', json.dumps(manifest), flush=True)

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
    beta=BETA,
    log_completions=True,
    num_completions_to_print=NUM_GEN,
)
print('config: steps', MAX_STEPS, 'num_gen', NUM_GEN, 'max_comp', MAX_COMP, 'lr', LR, flush=True)
trainer = MLXGRPOTrainer(model=model, tokenizer=tokenizer, train_dataset=ds, args=args,
                        reward_funcs=[reward_fn])
trainer.train()
trainer.save_model(OUT)
print('saved GRPO adapter to', OUT, flush=True)
