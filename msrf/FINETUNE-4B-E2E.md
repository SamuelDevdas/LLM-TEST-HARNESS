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

## Fresh SynExec v2 — calibrated generalisation test (RETRACTED: split leakage)

**RETRACTION (2026-12-24):** `audit_split.py` found **167/240** balanced-eval function
sources present in train/valid (161 train + 6 valid) and 6 exact `(code,input)` pairs in
train. The v2 generator deduped function code only within each split, not globally; the
balanced "pass" is invalid as an unseen-function generalisation claim and must not be
counted. (The primary skewed draw also had 10/240 train code overlap; it was directional
only anyway.) Fix: `msrf/finetune/build_synexec_v3.py` uses one global seen set across all
splits + `msrf/finetune/audit_split.py` exit-nonzero gate (`msrf/finetune/results/syn2b-audit.json`
shows the rejection).

Simpler parameterized SynExec v2 generator (1–2 ops, random constants, 500 train / 60 valid /
240 sealed unique functions; calibration seed 20261225 base **101/240 = 42.1%** — inside
the 40–70% target). Sealed seed 20261226, adapters/decisions frozen before eval:

| Arm (sealed 240, skewed 143 int / 51 str / 37 list / 9 dict) | Exact | Δ vs base | Wins/Losses | McNemar p |
|---|---:|---:|---:|---:|
| Base Qwen3.5-4B | 64/240 (26.7%) | — | — | — |
| QLoRA seed 0 | 80/240 (33.3%) | +6.7 pp | 40 / 24 | 0.060 |
| QLoRA seed 1 | 77/240 (32.1%) | +5.4 pp | 31 / 18 | 0.085 |
| QLoRA seed 2 | 64/240 (26.7%) | 0.0 pp | 32 / 32 | 1.0 |
| Sham (shuffled targets) | 0/240 (0.0%) | −26.7 pp | 0 / 64 | <0.0001 |

Directionally positive on 2/3 seeds but below the pre-registered +8 pp / p<.05 threshold on
this first sealed draw; sham collapsed completely. Because the generator skewed to `int`
items (143/240), ran an independent fresh **type-balanced** sealed extension (seed 20261227,
60 each list/str/int/dict; adapters already frozen, no retraining or tuning):

| Arm (balanced sealed 240) | Exact | Δ vs base | Wins/Losses | McNemar p |
|---|---:|---:|---:|---:|
| Base Qwen3.5-4B | 97/240 (40.4%) | — | — | — |
| QLoRA seed 0 | **126/240 (52.5%)** | **+12.1 pp** | 51 / 22 | **0.0009** |
| QLoRA seed 1 | **117/240 (48.8%)** | **+8.3 pp** | 31 / 11 | **0.0029** |
| QLoRA seed 2 | **115/240 (47.9%)** | **+7.5 pp** | 37 / 19 | **0.0222** |
| Sham (shuffled targets) | 1/240 (0.4%) | −40.0 pp | 0 / 96 | <0.0001 |

**INVALID/RETRACTED:** the balanced numbers above are not valid unseen-function
evidence due to the 167/240 train/valid function-code leakage (D45). Do not cite them as
generalisation. The review sheet `msrf/reports/syn-exec-v2-qlora.html` carries a retraction
banner. Clean test: SynExec v3 (`build_synexec_v3.py`, seed 20261228, balanced 125/15/60
per type, global code disjointness + audit gate) — results added below when complete.

## Verdict
- Pipeline works end-to-end on M4 Max: oracle split → QLoRA SFT → prompt-free held-out
  eval in ~3 min total compute. CRUXEval held-out: all 3 seeds improve (+7.5 pp mean,
  p<.05; sham 3/240) — real held-out item generalisation within that public task family.
- Cross-family generalisation is **not yet established**: SynExec v1 negative (floor);
  SynExec v2 primary directional-only; SynExec v2 balanced **retracted** (D45 leakage).
  SynExec v3 clean globally-disjoint balanced split is the first valid cross-family test
  (running). Do not claim cross-family transfer until v3 + independent confirmation pass.
- Remaining caveats: CRUXEval is public (contamination risk); one model size (4B), 500
  train items, 200 iters. After v3: independent untouched confirmation, 27B/RLVR.
- Adapter/files: `/tmp/pi/ft-qwen35-crux/` (seeds `-s1`, `-s2`, `-400`, `-sham`),
  `/tmp/pi/ft-qwen35-syn2-{s0,s1,s2,sham}`; scripts
  `msrf/finetune/{build_crux_split.py,build_synexec_split.py,build_synexec_v2.py,build_synexec_v3.py,audit_split.py,eval_qwen35.py}`;
  eval JSONs `msrf/finetune/results/`; review sheet `msrf/reports/syn-exec-v2-qlora.html`
  (RETRACTED banner).
