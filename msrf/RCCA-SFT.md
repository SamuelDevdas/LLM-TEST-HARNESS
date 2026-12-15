# RCCA — SFT pipeline vs intended goal (2026-12-15)

## Problem
Intended goal: SFT a 4B model on MSRF teacher traces so it reasons better **without** a system prompt,
then RL with the verifier. Observed: SFT-60 **regressed** val-24 (0.875 → 0.625); SFT-1ep only
**parity** (0.875). No gain, and RL pilot showed no accuracy change.

## Evidence (interface diff)
1. **Teacher call**: `system = MSRF v3.0` (method, rules, strategy bank) · `user = query` → trace.
2. **SFT row**: `user = query` only (system prompt dropped) · `assistant = trace` → the student never
   sees the method described — only 269 demonstrations.
3. **Eval prompt (A)**: `query` + `Give your final answer on its own line as: FINAL ANSWER: <answer>`
   — an instruction line the student never saw in training (train/improv mismatch).
4. **Trace inconsistency**: all 269 have the 5 tags + FINAL ANSWER, but formatting drifts —
   181/245 FINAL ANSWER lines in the aligned split were non-canonical (e.g. `10 animals` vs expected
   `10`), `Confidence: 0.95` vs `[Confidence]: 0.95`, minimal vs full traces, MC rule not followed
   (letter only, not letter+text).
5. **Recipe**: 60 steps on 269 rows = 3.6 epochs → overfit (6 flips to wrong, 0 to right).

## Five Whys
| Why | Layer | Defence (action) |
|---|---|---|
| WHY1: SFT no gain / 60-step regresses | Detection | val-24 held-out eval + strict verifier (already added); any future run must pass `preflight_finetune.py` (epochs ≤ 2.5) |
| WHY2: 60 steps overfit; 1-epoch parity | Barrier | cap 1 epoch in preflight; early stop on val (next iterate) |
| WHY3: train prompt ≠ eval prompt (extra FINAL ANSWER line at eval) | Safeguard | **align the SFT prompt to the eval prompt exactly** (`align_sft.py`) |
| WHY4: trace labels not canonical (FINAL ANSWER `10 animals`, Confidence label drift) | Safeguard | canonicalise traces: FINAL ANSWER = expected, `[Confidence]:` |
| WHY5 (root): no single contract across data-gen → SFT → eval; method defined only in the teacher prompt but never in the student's input | Systemic | one contract: **prompt = eval prompt (A_baseline) in train and eval**, traces canonical; document in `datagen/README.md` |

## Corrective action implemented
- `datagen/align_sft.py` → `train-aligned.jsonl` (245 rows): prompt = exact eval prompt (A_baseline),
  FINAL ANSWER canonicalised (181/245 changed), `[Confidence]:` normalised.
- Retrain E2 with the same safe recipe as E1: 17 steps (1.1 epochs), lr 1e-4, BS 8 × GA 2, CCE on,
  GC off → adapter `/tmp/pi/msrf-build/sft-v3-aligned`.
- Evaluate on val-24 with the same prompt (eval_robust.py uses A_baseline) vs base 0.875 / E1 0.875.

## Verification
- [ ] E2 val-24 accuracy vs base
- [ ] flips count
- [ ] record result in RESULTS-SFT.md / LEARN
