# RB3 sealed confirmation — RESULT: GATE FAILED (negative)

Frozen sealed set: 40 distinct hardened families × 3 variants = **120 rows**, 8 domains,
4 packets (`families[k::4]`), manifest hash `55e3b79f2e39be59…`
(`msrf/review-bench/rb3/SEALED-MANIFEST.json`). Primary model: ThinkingCap-Qwen4-35B-A3B
MLX-4bit. Arms: plain vs root-cause-only guide (pre-registered primary contrast).

| Arm | Exact | Verdicts | Probes | Contradictions | False alarms | False clearances | Complete packets |
|---|---:|---:|---:|---:|---:|---:|---:|
| plain | **112/120 (93.3%)** | 120/120 | 709/720 | 2 | 0 | 0 | 4/4 |
| root-only | **57/120 (47.5%)** | 89/120 | 450/720 | 12 | 1 | 0 | 3/4 |

- Paired exact: root-only wins **3**, plain wins **58**, exact McNemar **p < 0.0001**;
  delta **−45.8 pp** (even counting the incomplete packet as plain-side losses; plain
  dominates).
- Root-only packet 2 failed format completely: 30 rows with verdict/bits but the
  **pipe-delimited explanation fields dropped** (`C755 PASS 010111 control`), so 0/30
  covered. Packet 3 had all 30 verdicts right but only 4/30 exact (bits wrong, 10
  contradictions).
- Per packet exact — plain: [25, 27, 30, 30]; root: [25, 28, 0 (incomplete), 4].

## Decision (per pre-registration)

**Gate failed.** Root-cause-only guidance did **not** produce ≥ +8 pp exact with p<.05
and no rise in false clearances/contradictions; it produced a large negative effect and a
format collapse in one packet. Therefore:

1. **Do not start RB4 (SFT/RL) on this evidence.** No training data generation from this
   method is justified.
2. **Retire the claim "the current sanitised review guide improves local review
   accuracy"** for ThinkingCap under this harness. The directive skill-design hypothesis
   needs a new, materially different intervention (e.g., shorter format-locked guide,
   format enforcement, or procedural checks the model can actually apply) and a **new**
   frozen sealed set before any confirmation claim.
3. Keep RB3 v1 sealed cases out of training/tuning forever; they are now spent
   confirmation data.
4. Note the sealed set was harder than the trivial pilot but still easier than the dev
   hard set for plain (93.3% vs 58.3% dev) — future confirmation sets need difficulty
   calibration on a separate calibration split so plain sits ~50–80%, otherwise ceiling
   hides small effects (though here the observed root effect was strongly negative, not
   hidden).

## Evidence

SD `output/review-bench/rb3-sealed-{plain,root}-p{0..3}/` (receipts, metrics, oracle keys,
results) and copies under `msrf/review-bench/evidence/rb3/sealed/`.
