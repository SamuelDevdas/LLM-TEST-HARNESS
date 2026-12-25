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

## 4B base + QLoRA
- Qwen3.5-4B weights re-downloaded via parallel range curl (3.03 GB) after `/tmp` cleanup.
- Base 4B eval running; QLoRA fine-tune planned next (500 train / 60 valid, 200 iters,
  lr 2e-5, seq 1024, mask-prompt; 240 sealed eval; false-approval safety gate).
