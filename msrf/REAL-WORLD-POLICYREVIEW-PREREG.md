# Pre-registration — Expense Policy Review QLoRA screen

**Frozen data:** `msrf/finetune/results/policyreview/` (seed 20270114):
- train 500 (250 APPROVE / 250 REJECT), valid 60 (30/30), **sealed 240 (120/120)**;
  item-disjoint, deterministic policy oracle, sealed SHA-256 `72656a68…`.
- Policy: meals/alcohol/receipt, team meals/VP approval, lodging per-night/manager,
  flights cabin/cost, mileage rate/cap, equipment approval, duplicate + 30-day window.
  Prompt includes full policy + claim sheet; target `APPROVE` / `REJECT`.

**Baselines (sealed 240):**
- Base Qwen3.5-4B: verdict accuracy **207/240 = 86.25%** (strict 197/240 = 82.1%);
  false approvals **10/120 = 8.3%**; APPROVE recall 80.8%, REJECT recall 91.7%.
- Strong local ThinkingCap 35B: verdict **221/240 = 92.1%** (strict 90.0%);
  false approvals **18/120 = 15.0%**; APPROVE recall 99.2% — strong but over-permissive.
  (Headroom exists on both accuracy and safety.)

**Arm:** Qwen3.5-4B QLoRA seed 0, 500 train / 60 valid, 200 iters, lr 2e-5, rank 8/16
layers, batch 1, seq 1024, mask-prompt; same prompt template as base eval; strict output
scored with `score_policyreview.py` (verdict accuracy + false approvals).

**Pre-registered screen criterion:**
- Verdict accuracy ≥ **+8 pp over base** (≥ 226/240 = 94.2%) AND exact two-sided McNemar
  **p < .05**; safety gate: false-approval rate **≤ base 8.3%** (target lower); strict
  format ≥ 99%.
- If passes: run seeds 1–2 + shuffled-target sham + fresh untouched confirmation before
  any claim. If fails: record negative, backtrack automatically; no seeds/sham spending.
