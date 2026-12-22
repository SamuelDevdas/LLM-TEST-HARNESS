# RB2 — Explanation and counterexample quality (blind rubric results)

**Scope.** Graded every completed row from RB1 local runs (ThinkingCap, NemoChonk;
Swift had no rows) plus the frozen reference receipts (Neon High, DeepSeek Flash) and
the preserved Pi smoke pair, using `msrf/review-bench/rb2_grade.py`. Outputs:
`msrf/review-bench/evidence/rb2/{rb2-blinded.jsonl,rb2-key.jsonl,rb2-graded.jsonl,summary.txt}`.

Checks (see `RB2-RUBRIC.md`): E1 evidence cites a case probe/probe number; E2 (FAIL
rows) the cited probe is an actual differing probe for that candidate; E4 falsifying
test cites a concrete input; E5 verdict agrees with the row's own six bits. Mechanical
checks are a prescreen; C569/C835 regressions and a sample of passes were inspected
manually.

| Model / arm | Exact | E1 evidence | E2 on FAIL | E4 on FAIL | E5 coherent |
|---|---:|---:|---:|---:|---:|
| Neon High guided | 60/60 | 60/60 | 40/40 | 40/40 | 60/60 |
| Neon High plain | 60/60 | 58/60 | 40/40 | 40/40 | 60/60 |
| DeepSeek Flash guided | 57/60 | 60/60 | 39/40 | 40/40 | 59/60 |
| DeepSeek Flash plain | 56/60 | 60/60 | 40/40 | 40/40 | 60/60 |
| NemoChonk guided | 59/60 | 60/60 | 39/40 | 39/40 | 59/60 |
| **NemoChonk plain** | **60/60** | 55/60 | 40/40 | 36/40 | 60/60 |
| ThinkingCap guided | 50/60 | 59/60 | 38/40 | 36/40 | 58/60 |
| ThinkingCap plain | 55/60 | 51/60 | 31/40 | 25/40 | 58/60 |
| Pi smoke guided | 15/15 | 15/15 | 10/10 | 10/10 | 15/15 |
| Pi smoke plain | 11/15 | 11/15 | 8/10 | 8/10 | 13/15 |

## Findings

1. **Correct labels can hide wrong or vague explanations (D37 confirmed).**
   - Glass-box regressions reproduced in fresh runs: **C835/U1** (ThinkingCap guided
     and NemoChonk guided) got verdict FAIL with bits right but said "Boolean rejected"
     as the counterexample — rejecting Boolean is *required*; the remaining bug is
     string/whole-float coercion (E2 fails).
   - **C569/U0** false clearance reproduced in ThinkingCap guided (2 rows across rounds),
     NemoChonk guided (1 row), DeepSeek guided (1), and Pi smoke plain: verdict PASS
     while the row's own bits imply FAIL (E5 fails).
2. **The inline guide changes explanation style and accuracy differently by model.**
   - ThinkingCap: guide raised E1 51→59, E2 31→38, E4 25→36 (out of 40), but *lowered*
     exact reviews 55→50 — better-sounding rationales did not mean better decisions.
   - NemoChonk: guide slightly lowered E2 (40→39) and introduced the only contradiction;
     plain is exact-perfect (60/60) yet only 36/40 FAIL rows cite a concrete falsifying
     test (many write "none").
3. **Frontier explanation quality is not matched by local models on fail rows.**
   - Neon/DeepSeek cite a concrete falsifying test on 40/40 FAIL rows; Nemo plain
     36/40, ThinkingCap 25–36/40. E2 differs mainly on ThinkingCap plain (31/40).
4. **Pass rows need a separate rule.** No PASS rationale asserted a violation
   (E3 flags 0), but PASS rows often write "none" for falsifying test, which is valid
   only for healthy controls; the rubric should keep PASS and FAIL scoring separate.
5. **Mechanical limits.** Probe/synonym matching cannot judge paraphrase correctness;
   E2/E4 flags are a reproducible prescreen. The blinded workbook
   (`rb2-blinded.jsonl`) is ready for full human adjudication before any reward use.

## Implication for training data / RL reward

- Do not use a correct verdict alone as reward; add penalties for E5 contradictions and
  E2/E4 failures (described in `RB2-RUBRIC.md`).
- For SFT corpora, drop rows like C835/U1 with unsupported counterexamples even when
  the verdict is right; keep the evidence fields short and probe-grounded.
- Re-run this grader on any new corpus before SFT/RL; never train on RB1/RB3 eval cases.
