# Qwen3.5-4B QLoRA end-to-end (CRUXEval output prediction)

Status: end-to-end pipeline demonstrated; directional held-out gain (**+8.3 pp**, exact
McNemar p=0.110) — not a confirmatory claim yet.

## Feasibility smokes (M4 Max 128 GB, MLX; `mlx-lm 0.32.2`)

| Model | Iter time | Max RSS | Peak footprint | Trainable | Adapter |
|---|---:|---:|---:|---:|---:|
| Qwen3.5-4B-MLX-4bit (2.9 GB) | 0.5–1.7 s | 3.8 GB | 16.4 GB | 8.1 M (0.193%) | 32 MB |
| Qwen3.8-27B-4bit (15 GB) | 3.5–3.8 s | 16.6 GB | 32.4 GB | 14.6 M (0.054%) | 58 MB |

10 iters (4B) in 25.6 s; 2 iters (27B) in 20.5 s; both natively supported by
`mlx_lm.lora` QLoRA on 4-bit MLX (no Unsloth/CUDA needed). Fast path: 4B QLoRA.

## Setup
- Base: `mlx-community/Qwen3.5-4B-MLX-4bit` (2.9 GB), MLX 4-bit, chat template
  (`enable_thinking=False` at generation), greedy temp 0.
- Data: CRUXEval output prediction; 77 ThinkingCap prompt-tested hard items excluded.
  Deterministic seed 123 split: **500 train / 60 valid / 120 held-out eval** (disjoint).
  Prompts: function + input; target: literal output. Dataset provenance: CRUXEval
  public (contamination risk acknowledged).
- Training: `mlx_lm.lora` QLoRA (rank 8, 16 layers, batch 1, max-seq 512,
  `--mask-prompt`, lr 2e-5, 200 iters, seed 0). Adapter:
  `/tmp/pi/ft-qwen35-crux/adapters.safetensors` (31 MB; copy at
  `msrf/checkpoints/qwen35-4b-crux/`).
- Cost: **147 s** training (0.40–0.45 s/iter), max RSS **4.06 GB**, peak footprint
  **16.6 GB**. Evaluation: base 13.0 s, tuned 15.5 s for 120 items (~0.11–0.13 s/item,
  batch 8).

## Result (120 held-out CRUXEval items, greedy, prompt-free)

| Model | Exact | Parsed | Accuracy | Time |
|---|---:|---:|---:|---:|
| Qwen3.5-4B base | 37/120 | 119/120 | 30.8% | 13.0 s |
| + QLoRA (200 it) | **47/120** | 120/120 | **39.2%** | 15.5 s |

Paired row-level: tuned wins **21**, base wins **11**; delta **+8.3 pp**; exact McNemar
**p=0.110** (directionally positive, not significant at n=120). Parsing improved to
120/120. Training loss 0.30; val loss ~0.82.

## Expanded held-out eval (240 items; same 500-train adapter, no retraining)

The 240-item set = original 120 eval + the 77 hard items + 43 unused non-hard items,
all disjoint from the 500 training items.

| Model | Exact | Parsed | Accuracy | Time |
|---|---:|---:|---:|---:|
| Qwen3.5-4B base | 57/240 | 239/240 | 23.75% | 27.2 s |
| + QLoRA (200 it) | **75/240** | 240/240 | **31.25%** | 32.1 s |

Paired row-level: tuned wins **31**, base wins **13**, delta **+7.5 pp**, exact McNemar
**p = 0.0096** (significant at 0.05). Base Wilson 95% ~0.187–0.297; tuned ~0.255–0.378.

## Seed replication + controls (240 held-out items each)

| Run | Exact | vs base wins/losses | McNemar p | Notes |
|---|---:|---|---:|---|
| base Qwen3.5-4B | 57/240 (23.75%) | — | — | reference |
| QLoRA seed 0 (orig, 200 it) | 75/240 (31.25%) | 31 / 13 | 0.0096 | adapter saved |
| QLoRA seed 1 (200 it) | 72/240 (30.00%) | 24 / 9 | 0.0135 | replicates |
| QLoRA seed 2 (200 it) | 78/240 (32.50%) | 28 / 7 | 0.0005 | replicates |
| QLoRA seed 0, 400 it | 69/240 (28.75%) | 21 / 9 | 0.0428 | worse than 200 it |
| **Sham control** (shuffled wrong targets, 200 it) | **3/240 (1.25%)** | 3 / 57 | <0.0001 | wrong supervision destroys accuracy |

Across 3 training seeds at 200 iters: 75 / 72 / 78 exact (mean **75.0/240 = 31.25%**,
~±1 pp), all three paired McNemar p<.05 (0.0096, 0.0135, 0.0005). Effect is stable
(+7.5 pp average), not a lucky seed. Sham training collapses to 1.25% — the gain requires
correct verified targets. 400 iters overfits/does not improve.

## Fresh SynExec generalisation test — NEGATIVE

Built a fresh non-public synthetic code-execution task (SynExec: random compositions of 2–3
list/string/int/dict ops; unique functions; 500 train / 60 valid / 240 sealed, seed
20261224; target literal from trusted generator execution).

| Arm | Exact | Notes |
|---|---:|---|
| Base Qwen3.5-4B | **29/240 (12.1%)** | floor-ish; mostly dict/list items (13/40, 12/65); str 0/77, int 4/58 |
| QLoRA seed 0 (same recipe, 200 it) | **18/240 (7.5%)** | worse; base wins 17, tuned 6, exact McNemar p=0.035 |

The same recipe that worked on CRUXEval did **not** transfer to SynExec; it hurt. Likely
causes: SynExec baseline 12% is below the 40–70% calibration target (compositional random
functions are much harder), and 500 examples/200 iters is insufficient for a new family
of random compositions. The CRUXEval proof remains task-specific; a general claim needs a
*calibrated* fresh task family (base 40–70%) and likely more diverse training data.

## Verdict
- Pipeline works end-to-end on M4 Max: oracle split → QLoRA SFT → prompt-free held-out
  eval in ~3 min total compute.
- Result is a **development screen** only: one training run, 200 iters, public CRUXEval
  split (potential contamination), n=120, p=0.11. For a claim: scale train data/epochs,
  use a fresh non-public sealed oracle set, multi-round/eval and pre-register.
- Adapter/files: `/tmp/pi/ft-qwen35-crux/` (and seeds `-s1`, `-s2`, `-400`, `-sham`),
  scripts `msrf/finetune/{build_crux_split.py, eval_qwen35.py}`, eval JSONs
  `msrf/finetune/results/`.
