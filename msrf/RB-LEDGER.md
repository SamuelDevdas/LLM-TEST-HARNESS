# Review Bench experiment ledger

One row per verified milestone. Raw receipts and metrics live in the SD-PersonalToolbox
`output/review-bench/<run-id>/` directory and are referenced by path.

| Date | Gate | Change / contrast | Model(s) | Result | Evidence | Verdict |
|---|---|---|---|---|---|---|
| 2026-12-22 | RB0 | Original single paired smoke test (preserved separately) | ThinkingCap 4-bit (oMLX) | plain 11/15 exact, 14/15 verdicts, 86/90 probes, 2 contradictions; guided 15/15 exact, 90/90 probes, 0 contradictions | SD `utils/review-bench/evidence/pi/pi-0-*.json` | operability only (1 pair) |
| 2026-12-22 | RB1 ThinkingCap (a2, 4 rounds both arms) | fresh matched rounds 0–3, frozen protocol, PI_OFFLINE=1 + stdin /dev/null, Node 24 | ThinkingCap-Qwen4-35B-A3B-MLX-4bit | plain **55/60 exact (91.7%), 59/60 verdicts, 350/360 probes, 2 contradictions, 0/20 false alarms**, median 118.2 s; guided **50/60 exact (83.3%), 56/60 verdicts, 348/360 probes, 2 contradictions, 0/20 false alarms**, median 68.2 s; paired guided−plain = [−2,−2,+4,−5], mean −1.25 | `msrf/review-bench/evidence/rb1/thinkingcap/`; `msrf/reports/rb1-thinkingcap.html`; `msrf/RB1-THINKINGCAP.md` | guide did not help on fresh sample; smoke (guided 15/15) not reproduced; high run-to-run variance |
| 2026-12-22 | RB1 attempt 1 (documented, preserved) | First fresh round 0 pair at frozen settings; stopped per protocol on incomplete guided reply | ThinkingCap 4-bit | plain 12/15 exact, 13/15 verdicts, 89/90 probes, 2 contradictions, 0 false alarms (32.4 s, 6162 completion tok); guided emitted 15 rows but no pipe-delimited explanation fields (format non-compliance, 250 tok, 2.05 s) → evaluator incomplete | SD `output/review-bench/rb1-thinkingcap-20261222/` | guided format failure; repeated cells protocol: keep receipt, run fresh a2 dir, max one documented repeat |
