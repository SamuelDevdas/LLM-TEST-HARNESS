# Expense Policy Review — universal private benchmark

**Use case:** an AI reviews one employee expense claim against an explicit company policy
and replies `APPROVE` or `REJECT`. Everyone understands it: invalid expenses should not be
paid. No code, no jargon.

## Dataset
- `msrf/finetune/build_policyreview.py`: deterministic rule oracle over 7 categories
  (meal, team meal, lodging, flight, mileage, equipment, cross-cutting duplicate/30-day
  window). Claims are rendered as plain-language claim sheets; policy is included in prompt.
- Balanced item-disjoint splits: **500 train / 60 valid / 240 sealed** (120 APPROVE /
  120 REJECT sealed); seed 20270114; sealed SHA-256 `72656a68…`; `/tmp/pi/ft-policyreview/`.

## Strong baseline (ThinkingCap 35B, sealed 240)
- Verdict accuracy **221/240 = 92.1%** (strict 216/240 = 90.0%).
- REJECT recall 102/120 (85%), APPROVE recall 119/120 (99.2%), **false approvals 18/120 = 15.0%**.
- Strong model is still permissive on policy violations; clear headroom.

## 4B base + QLoRA (structured claims)
- Base 4B: **207/240 = 86.25%** verdict accuracy (strict 197/240), false approvals 10/120 = 8.3%.
- QLoRA seed0: 213/240 = 88.75% (+2.5 pp), false approvals 11/120 = 9.2% → fails screen; too easy/no safety gain.

## PolicyReview NL (plain-English claim narratives) — screen PASS
`build_policyreview_nl.py`: same policy/oracle; 500 train / 60 valid / 240 sealed balanced
(seed 20270115); claim written as natural narrative.

| Arm (sealed 240 NL) | Verdict accuracy | Strict fmt | False approvals | APPROVE recall |
|---|---:|---:|---:|---:|
| Base Qwen3.5-4B | 192/240 (80.0%) | 240/240 | 9/120 = 7.5% | 67.5% |
| **QLoRA seed 0** | **214/240 (89.17%)** | **240/240** | **6/120 = 5.0%** | **83.3%** |

**+9.17 pp**, wins 27 / losses 5, exact McNemar **p=.00011**; false approvals fall
7.5%→5.0%; PASS pre-registered screen (`REAL-WORLD-POLICYREVIEW-NL-PREREG.md`).
Seeds 1–2 + shuffled-target sham are running; if they replicate, this is the universal
“Would you approve this expense?” wow case with an offline interactive demo:
`msrf/reports/policyreview-interactive-demo.html`.
