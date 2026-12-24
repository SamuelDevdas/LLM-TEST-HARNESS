# Real-repo executable code-review pilot (`RealRepo PatchReview`, 30 items)

**Active branch:** real-repo executable code review (`msrf/NORTH-STAR.md`).

## What was built
- `msrf/finetune/build_real_review_pilot.py` extracts **10 real repository functions**
  from actual files (`msrf/eval/build_holdout.py`, `finetune/eval_qwen35.py`,
  `review-bench/rb3/cruxeval_run.py`, `finetune/make_ft_review.py`, `reports/make_review.py`,
  `eval/visual/visual_grade.py`, `rl/rewards.py`) — not authored micro-functions.
- Each function has a **hidden probe suite** (6–12 boundary/realistic inputs); labels are
  exact by executing original vs patched on every probe (exception counts as a difference).
  PASS variants are behavior-preserving transforms (local rename / return materialization /
  reversed equality); FAIL variants are single AST edits with a concrete witness.
- 30 frozen tasks: **10 functions × 3** (2 FAIL + 1 PASS each) → **20 FAIL / 10 PASS**.
  Raw: `msrf/finetune/results/real-review-pilot/sealed.jsonl` + `meta.json` (SHA-256);
  builder frozen seed `20270104`. Pilot only; no train/valid split yet.

## Baseline gate
Task: contract shown implicitly by real function + file path; decide whether the patch
preserves behavior on the hidden repository probes. Reply `PASS` or `FAIL`.

| Model | Exact | FAIL recall | PASS recall | False approvals (PASS on FAIL) | Preds |
|---|---:|---:|---:|---:|---|
| Majority (always FAIL) | 20/30 (66.7%) | 20/20 | 0/10 | 0% | — |
| **Qwen3.5-4B base** | **13/30 (43.3%)** | 4/20 (20%) | 9/10 (90%) | **16/20 = 80%** | 25 PASS / 5 FAIL |
| **ThinkingCap 35B-A3B (strong local baseline)** | **24/30 (80.0%)** | 19/20 (95%) | 5/10 (50%) | **1/20 = 5%** | 24 FAIL / 6 PASS |

- Base is **inside the 40–70% calibration band** (43.3%) with a real safety failure:
  it approves **80%** of broken patches by guessing PASS.
- Strong local baseline closes most of the gap (80.0% exact, 5% false approvals); the
  remaining headroom is real (base vs strong = −36.7 pp), and the safety metric is
  exactly the right one (false approvals must fall without collapsing PASS recall).
- This pilot is small (30 tasks) and baseline-exposed; it is a go/no-go gate, not a
  confirmatory benchmark.

## Next
1. Expand/repo-disjoint split (train/valid/sealed ≥120 total, real functions with hidden
   probes) after fixing task generation lessons.
2. Test **one** concise review skill/checklist on a fresh paired split; primary metric =
   exact + no rise in false approvals; then frozen frontier/strong baseline comparison.
3. Only if the real signal is clean: QLoRA on oracle-verified real-repo patches
   (repo/function-disjoint 500/60/240; 3 seeds + sham).

Artifacts: `msrf/finetune/results/real-review-pilot/`, `real-review-base.json`,
`real-review-thinkingcap.json`, `eval_omlx_chat.py`; task status `RB-TASKS.md` 12c.
