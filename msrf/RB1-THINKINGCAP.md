# RB1 — ThinkingCap-Qwen4-35B-A3B-MLX-4bit (small Qwen)

Run: SD `output/review-bench/rb1-thinkingcap-a2-20261222/` (fresh 4 rounds, both
arms, timeout 300 s, `PI_OFFLINE=1`, stdin `/dev/null`, Node 24 PATH, oMLX 0.8.8 /
Splash 1.9.1, model server defaults T=1.0, top_p=0.95, top_k=20, enable_thinking=true,
`reasoning:false` in Pi models.json). Smoke test preserved separately at
`evidence/pi/pi-0-*.json`; attempt 1 (`rb1-thinkingcap-20261222/`) preserved with an
incomplete guided reply (format lost pipes).

## Scores

| Arm | Exact reviews | Exact old bugs | Exact partial fixes | False alarms | Verdicts | Probes | Contradictions | Per-round exact | Median s |
|---|---:|---:|---:|---:|---:|---:|---:|---|---:|
| plain | **55/60 (91.7%)** | 18/20 | 18/20 | 0/20 | 59/60 | 350/360 | 2/60 | [15, 14, 11, 15] | 118.2 |
| guided | **50/60 (83.3%)** | 14/20 | 16/20 | 0/20 | 56/60 | 348/360 | 2/60 | [13, 12, 15, 10] | 68.2 |

Paired per-round difference (guided − plain): `[-2, −2, +4, −5]`, mean −1.25.
Wilson 95% on exact rate (rows treated as independent; rounds reuse the same 5
families so this overstates precision): plain 55/60 ≈ [81.5%, 96.6%], guided 50/60 ≈
[74.6%, 90.9%].

## Cost (oMLX server deltas per call; from metrics-*.json)

| Arm | Prompt tok | Completion tok | Cached tok | Completion tok / wall s | Loaded model GiB |
|---|---:|---:|---:|---:|---:|
| plain | ~1516 | ~17,921 mean (12,184–22,675) | ~512 | ~118 | ~26.3 |
| guided | ~1661 | ~12,024 mean (5,711–19,175) | ~512 | ~137 | ~26.3 |

Guided replies were shorter on average (despite more prompt tokens) and faster wall
time, but had **lower exact review accuracy** in this fresh 4-round sample. All 8
calls completed; no timeouts; 0 false alarms in both arms.

## Interpretation

- On this fresh sample the guide did **not** help ThinkingCap: exact reviews fell
  55 → 50, and the paired effect was negative in 3 of 4 rounds (one positive).
- The preserved smoke test (guided 15/15 vs plain 11/15) was **not reproduced** on the
  same model/config; run-to-run variance across rounds (plain 11–15, guided 10–15) is
  large relative to the guide effect. Do not treat a single pair as a ranking.
- False alarms stayed at 0/20 in both arms; contradictions 2/60 both.
- All failures are in the same 5 families (repeated rounds are correlated); this is
  stability evidence, not new independent defects.
- Initial guided failure (attempt 1) dropped the required pipe-delimited fields;
  format compliance is itself part of instruction-following (D40).
