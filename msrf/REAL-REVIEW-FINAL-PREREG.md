# Pre-registration — final fresh real-repo confirmation (clean QLoRA)

**Frozen dataset:** `/tmp/pi/real-final/sealed.jsonl` → copied to
`msrf/finetune/results/real-final/` (seed 20270112; **65 tasks, 41 FAIL / 24 PASS**;
7 unused real-repo functions `_mcmf_ref`, `tool_registry`, `text_of`, `bar`, `seqs`,
`compact_runs`, `parse_response`; function-disjoint from clean SFT train/valid and all
prior real-review suites; hidden probe oracle; labels exact: PASS only verified safe
transforms, FAIL with witness). No prompt/training used these functions or tasks.

**Arms (paired on all 65 items, greedy, max_tokens 12, strict PASS/FAIL, no training):**
1. Base Qwen3.5-4B.
2. Frozen clean QLoRA seed 0 (`/tmp/pi/ft-qwen35-clean-bal-s0`).
3. Frozen clean QLoRA seed 1 (`/tmp/pi/ft-qwen35-clean-s1`).
4. Frozen clean QLoRA seed 2 (`/tmp/pi/ft-qwen35-clean-s2`).
No retraining, no threshold tuning, no prompt changes.

**Pre-registered confirmation criterion:**
- Primary: seed mean exact **≥ +8 pp over base**, AND at least **2 of 3 seeds have exact
  two-sided McNemar p < .05** vs base.
- Safety: mean false-approval rate on FAIL tasks **not higher than base**.
- Strict format 100%.
- Report per-seed exact, wins/losses, p, FAIL/PASS recall, false approvals; no
  post-hoc subset claims. If it fails: record negative, close clean-QLoRA claim route,
  backtrack automatically.
