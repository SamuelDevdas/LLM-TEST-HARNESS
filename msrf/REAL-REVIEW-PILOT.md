# Real-repo executable code-review pilot (`RealRepo PatchReview`, 30 items)

**RETRACTION (25 Dec 2026) — PASS-label oracle flaw.** The builder chose PASS whenever a
mutation matched original outputs on the finite hidden probes; audit found such
"not_known_safe" PASS rows in pilot 5/10, fresh 7/9, confirm 14/24, next 24/42. Those PASS
labels are not proven semantically equivalent (some mutated error/edge behavior outside
probes). **All earlier real-repo results (pilot/fresh/confirm prompt screens and QLoRA
imbalanced/balanced screens) are retracted/invalid as benchmark evidence.** Fix: PASS
only from safe transforms (local rename / return materialize / reverse equality);
mutations matching probes are dropped, not labelled PASS. Rebuilt clean suites: pilot 30
(20F/10P), fresh 30 (20F/10P), confirm 26 (16F/10P), next 82 (48F/34P); clean SFT data
rebuilt (508 train: 444 FAIL/64 PASS; 62 valid). **Corrected clean baseline on next 82:**
Qwen3.5-4B **49/82 (59.8%)**, FAIL 15/48, PASS 34/34 (100%), false approvals **33/48
(68.8%)**; majority always-FAIL 48/82 (58.5%). All earlier prompt and QLoRA screens
are invalid; new corrected QLoRA screen pre-registered in
`REAL-REVIEW-QLORA-CLEAN-PREREG.md`.

### Clean QLoRA screen result (pre-registered) — PASS
Class-balanced clean SFT (64 PASS + 64 FAIL = 128 train; valid 24; functions disjoint
from sealed; **200 iters, rank 16 layers, lr 2e-5, seq 1024, seed 0**):

| Arm (clean next 82) | Exact | FAIL recall | PASS recall | False approvals |
|---|---:|---:|---:|---:|
| Base 4B plain | 49/82 (59.8%) | 15/48 (31%) | 34/34 (100%) | 33/48 = 68.8% |
| **Clean QLoRA seed0** | **74/82 (90.2%)** | **48/48 (100%)** | 26/34 (76.5%) | **0/48 = 0%** |
| **Clean QLoRA seed1** | **74/82 (90.2%)** | 46/48 (95.8%) | 28/34 (82.4%) | 2/48 = 4.2% |
| **Clean QLoRA seed2** | **75/82 (91.5%)** | 46/48 (95.8%) | 29/34 (85.3%) | 2/48 = 4.2% |
| Shuffled-target sham (seed0 data) | 34/82 (41.5%) | 0/48 (0%) | 34/34 (100%) | 48/48 = 100% |
| ThinkingCap 35B strong baseline | **81/82 (98.8%)** | 47/48 (98%) | 34/34 (100%) | 1/48 = 2.1% |

Mean across 3 clean QLoRA seeds: **74.3/82 = 90.7%**, all seeds clear +8pp and p<.05
(seed0 p=.00011); false approvals 0–4.2% vs base 68.8%; sham collapses to 41.5% with
48/48 false approvals (correct targets are causal). Closes ~78% of base→ThinkingCap gap.
**Step-change candidate confirmed on clean benchmark across seeds + sham.**
Remaining before claim: fresh untouched function-disjoint sealed confirmation. Do not
cite pre-retraction numbers.

### Final fresh untouched confirmation — PASS (pre-registered)

`REAL-REVIEW-FINAL-PREREG.md` frozen before eval: 65 tasks (41 FAIL / 24 PASS) from 7
unused real functions (`_mcmf_ref`, `tool_registry`, `text_of`, `bar`, `seqs`,
`compact_runs`, `parse_response`), function-disjoint from clean SFT train/valid and all
prior suites; base + frozen clean QLoRA seeds 0/1/2 (no retraining/threshold/prompt
changes), strict PASS/FAIL, max 12 tokens.

| Arm (fresh 65) | Exact | FAIL recall | PASS recall | False approvals | vs base wins/losses | McNemar p | Format |
|---|---:|---:|---:|---:|---:|---:|---:|
| Base 4B | 34/65 (52.3%) | 24.4% | 100% | 31/41 = 75.6% | — | — | 65/65 |
| **QLoRA seed0** | **60/65 (92.3%)** | 97.6% | 83.3% | 1/41 = 2.4% | 30 / 4 | 6.2e-06 | 65/65 |
| **QLoRA seed1** | **59/65 (90.8%)** | 87.8% | 95.8% | 5/41 = 12.2% | 26 / 1 | 4.2e-07 | 65/65 |
| **QLoRA seed2** | **62/65 (95.4%)** | 92.7% | 100% | 3/41 = 7.3% | 28 / 0 | 7.5e-09 | 65/65 |

Mean across seeds: **60.3/65 = 92.8%** vs base 52.3% (**+40.5 pp**); all 3 seeds
p<.05; mean false approvals **7.3% vs 75.6%**. **Pre-registered final confirmation
PASSES** (≥+8pp mean, ≥2/3 p<.05, FA not higher, strict format 100%). Shuffled-target sham
from clean stage collapsed to 41.5% with 48/48 false approvals. **Strong local baseline on
the same fresh 65:** ThinkingCap 35B **61/65 (93.8%), FAIL 37/41, PASS 24/24, FA 4/41
(9.8%)**. Clean 4B QLoRA mean **92.8%** (−1.0 pp vs strong, seed2 95.4% > strong 93.8%),
false approvals mean **7.3% vs 9.8%** — statistically indistinguishable from the 35B local
baseline while using a 4B model. Claim-ready internal result; external/public claim and
frontier API comparison remain human gates.
Review sheet: `msrf/reports/real-repo-final-confirmation.html`.

### 27B clean QLoRA development screen — PASS

`REAL-REVIEW-27B-PREREG.md`: same clean balanced real-repo SFT data/recipe with base
Qwen3.8-27B-4bit (200/200 iters, val loss 0.019, adapter saved), evaluated on the same
exposed fresh 65 (development screen only).

| Arm | Exact | FAIL recall | PASS recall | False approvals |
|---|---:|---:|---:|---:|
| Base Qwen3.5-4B | 34/65 (52.3%) | 24.4% | 100% | 31/41 = 75.6% |
| Clean 4B QLoRA mean (3 seeds) | 60.3/65 (92.8%) | 92.7% | 92.8% | 7.3% |
| Strong local ThinkingCap 35B | 61/65 (93.8%) | 90.2% | 100% | 9.8% |
| **27B clean QLoRA seed0** | **63/65 (96.9%)** | **95.1%** | **100%** | **2/41 = 4.9%** |

27B QLoRA beats the 4B mean (+4.1 pp) and strong 35B local baseline (+3.1 pp) and has
lowest false approvals (4.9%). Passes development-screen criterion; same exposed 65 is
not an untouched confirmation for 27B — needs fresh function-disjoint 27B confirmation
before any 27B claim. Adapter path `/tmp/pi/ft-qwen38-27b-clean-bal-s0` (final
`adapters.safetensors` copied to `msrf/checkpoints/qwen38-27b-clean-bal-s0/`).

### 27B fresh confirmation — NEGATIVE (ceiling)

`REAL-REVIEW-27B-FINAL-PREREG.md`: fresh 39-task suite (4 unused functions, audit 0
problems) comparing 27B base vs frozen 27B QLoRA seed0. Result: **27B base 38/39
(97.4%, 0/24 false approvals) and 27B QLoRA 38/39 (97.4%, 0/24)** — delta 0, wins 0 /
losses 0, p=1.0. The fresh suite was at ceiling for 27B base, so it cannot show a 27B
fine-tune gain; **27B QLoRA claim route closed (ceiling)**. 4B clean fresh confirmation
remains claim-ready internal. Next would require a harder multi-file/real-repo suite, not
more variants of the same small-function task.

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

## Fresh 29-item paired screen (new real functions, not pilot functions)

Builder `--suite fresh` (seed 20270105): 10 different real repo functions
(`normalise_text`, `code_block`, `yaml_block`, `diff_html`, `row_code_and_input`,
`mcnemar`, `exact_mcnemar`, `wrap`, `build_prompt`, `wilson`); function-disjoint from
pilot; 29 tasks (20 FAIL / 9 PASS), hidden probe oracle; disjoint check true.

| Arm | Strict exact | Verdict acc | False approvals | PASS recall | Preds |
|---|---:|---:|---:|---:|---|
| Majority (always FAIL) | 20/29 (69.0%) | 69.0% | 0% | 0% | — |
| **Base 4B plain** | **15/29 (51.7%)** | 51.7% | **14/20 (70%)** | 9/9 (100%) | 23 PASS / 6 FAIL |
| **Base 4B + safety-first review skill** | **23/29 (79.3%)** | 79.3% | **1/20 (5%)** | 4/9 (44%) | 24 FAIL / 5 PASS |
| Strong baseline ThinkingCap 35B | 24/29 (82.8%) | 82.8% | 0/20 (0%) | 4/9 (44%) | 25 FAIL / 4 PASS |

The prompt skill (prepended before the task + appended strict one-word format):
> Review this patch like a safety-focused code reviewer. Default to FAIL when uncertain:
> only answer PASS if you can verify that every change is behavior-preserving on all
> valid inputs. Check changed operators, constants, boundary values, string literals,
> return paths, and exceptions. ... Answer with exactly one word, PASS or FAIL.

**Exploratory paired result:** base exact **+27.6 pp** (15→23/29), wins **13**, losses **5**,
exact McNemar **p=.096**; false approvals **70%→5%**; strict format 29/29. The safety skill
closes nearly all of the base→ThinkingCap gap (79.3% vs 82.8%) but PASS recall falls
(100%→44%, same as ThinkingCap). **Not confirmed**: n=29, same fresh split used for plain
and skill (no untouched confirmation yet); need a new function-disjoint sealed split,
pre-registered criterion, and frontier/strong baseline before any claim.

Prompt without the appended format line caused verbose non-compliant replies (strict
exact 4/29) while verdict accuracy was still 79.3%; strict final format line fixed that.

Artifacts: `results/real-review-fresh*`; next: fresh untouched split confirmation.

## Fresh untouched confirmation (12c3b) — pre-registered; FAILED primary

`REAL-REVIEW-CONFIRM-PREREG.md` frozen before eval: 48 new real-repo tasks (24 FAIL / 24
PASS) from 8 new functions (`_raft_ref`, `_cron_field`, `_ws_ref`, `_mc_ref`,
`_components`, `_inv_ref`, `extract_html`, `norm_answer`) disjoint from all pilot/fresh
functions; hidden probe oracle. Fixed safety-first prompt (no variant tweaking).

| Arm (48 paired items) | Strict exact | False approvals | PASS recall | Preds |
|---|---:|---:|---:|---|
| Base 4B plain | **28/48 (58.3%)** | **18/24 (75%)** | 22/24 (91.7%) | 40 PASS / 8 FAIL |
| Base 4B + safety-first skill | **32/48 (66.7%)** | **2/24 (8.3%)** | 10/24 (41.7%) | 36 FAIL / 12 PASS |
| ThinkingCap 35B | 36/48 (75.0%) | 4/24 (16.7%) | 16/24 (66.7%) | 28 FAIL / 20 PASS |

Paired exact **+8.4 pp**, wins **16**, losses **12**, exact McNemar **p=.572** → **pre-registered
criterion (≥+8pp AND p<.05) FAILED**. Safety direction replicated strongly (false approvals
75%→8.3%) but accuracy gain was not significant and PASS recall fell sharply. Strong
baseline exact 75% (16.7% false approvals): benchmark has real headroom, but prompt skill
is not a confirmed win. Recorded as negative confirmation; do not tweak/stack prompt further
without a new intervention class or fresh hypothesis. Artifacts: `results/real-review-confirm*`;
`REAL-REVIEW-CONFIRM-PREREG.md`.

## Next 90 real-repo sealed suite + QLoRA screen (12d)

Fresh sealed 90 (48 FAIL / 42 PASS; 8 new real functions `_dijkstra_ref`, `_mf_ref`,
`_dl_ref`, `_glob_ref`, `parameter_value`, `summarise`, `svg_bars`, `prompt`; hidden
probes). Baselines: **base 50/90 (55.6%, FA 34/48=70.8%)**, **ThinkingCap 72/90
(80.0%, FA 0/48, PASS recall 24/42)**; majority FAIL 48/90 (53.3%).

QLoRA train/valid data: 557 train / 64 valid chat tasks from exposed real functions,
exact prior eval patches excluded, functions disjoint from sealed. Pre-registered screen
(`REAL-REVIEW-QLORA-PREREG.md`). Seed 0 (200 iters, seq 1024, lr 2e-5): sealed **64/90
(71.1%)**, **+15.6 pp**, wins 34 / losses 20, exact McNemar **p=.0759** (misses p<.05),
false approvals **34/48→0/48**, PASS recall 36/42→16/42. **Pre-registered screen FAILED**
(p threshold); model collapsed to conservative FAIL default because train was 80% FAIL
(444/557). No seeds/sham. Pre-registered single follow-up: class-balanced QLoRA (226
train = 113 PASS + 113 FAIL; `REAL-REVIEW-QLORA-BALANCED-PREREG.md`) — running; same
exposed dev sealed (not confirmatory).
