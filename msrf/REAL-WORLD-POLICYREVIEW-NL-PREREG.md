# Pre-registration — PolicyReview NL QLoRA screen

**Dataset:** `msrf/finetune/results/policyreview-nl/` (seed 20270115): 500 train /
60 valid / 240 sealed (120 APPROVE / 120 REJECT); plain-English expense claim narratives
with the same deterministic policy oracle; sealed SHA-256 `eb267572…`.

**Base Qwen3.5-4B on sealed 240:** verdict acc **192/240 = 80.0%** (strict 80.0%);
false approvals **9/120 = 7.5%**; APPROVE recall 67.5%, REJECT recall 92.5%.
More room than structured PolicyReview (86.25%); natural-language claim reading is harder.

**Arm:** Qwen3.5-4B QLoRA seed 0; 500 train / 60 valid; 200 iters, lr 2e-5, rank 8/16
layers, seq 1024, mask-prompt; same prompt template; score with `score_policyreview.py`.

**Pre-registered screen criterion:**
- Verdict accuracy **≥ +8 pp over base** (≥ 212/240 = 88.3%) AND exact two-sided McNemar
  **p < .05**; safety gate false approvals **≤ base 7.5%**; strict format ≥ 99%.
- Pass → seeds 1–2 + sham + fresh untouched confirmation before claim. Fail → record
  negative and backtrack automatically; no seed/sham spend.
