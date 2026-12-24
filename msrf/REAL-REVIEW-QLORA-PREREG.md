# Pre-registration — real-repo QLoRA review screen (12d)

**Intervention class:** oracle-labelled QLoRA fine-tuning on real repository patch-review
tasks (new intervention after safety-prompt confirmation failed; no prompt tweaks).

**Frozen data:**
- Sealed: `/tmp/pi/real-review-next/sealed.jsonl` copied to
  `msrf/finetune/results/real-review-next/` (seed 20270107; 90 tasks, 48 FAIL / 42 PASS;
  8 real repo functions `_dijkstra_ref`, `_mf_ref`, `_dl_ref`, `_glob_ref`,
  `parameter_value`, `summarise`, `svg_bars`, `prompt`; never used in SFT train/valid).
- Train/valid: `msrf/finetune/results/real-review-sft-data/` — 557 train / 64 valid chat
  tasks from exposed real functions; exact prior eval patches excluded; function-disjoint
  from sealed (`sealed_excluded` in split_meta).

**Baselines on sealed 90 (plain prompt):**
- Qwen3.5-4B base: 50/90 (55.6%), false approvals 34/48 (70.8%), PASS recall 36/42.
- ThinkingCap 35B strong context: 72/90 (80.0%), false approvals 0/48, PASS recall 24/42.

**Arm:** Qwen3.5-4B QLoRA seed 0 (rank 8, 16 layers, lr 2e-5, 200 iters, batch 1, seq
1024, mask-prompt; same prompt template as base eval; strict PASS/FAIL output).

**Pre-registered screen criterion:**
- exact verdict accuracy ≥ +8 pp over base (≥ 64/90 = 71.1%) AND exact two-sided McNemar
  p < .05; strict format 100%; false approvals not higher than base (≤ 70.8%; target much
  lower).
- If screen passes: run seeds 1–2 + shuffled-target sham and pre-register confirmation
  wording; if screen fails: record negative, close this data setup, backtrack/redesign
  automatically; no seed/sham spending.
