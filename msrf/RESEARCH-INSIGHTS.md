# Research insights (cross-experiment synthesis)

Compiled from RB1 (3 local models + frontier), RB2 explanation grading, Phase 2
ablations/discovery, RB3 dev/sealed executable-oracle results, and MSRF lessons.

## 1. What actually moves a local reviewer

- **Short output-contract rules: initial signal collapsed on paired repeats.** Round 0
  on hardened dev looked strong (plain 14/24 → consistency+format 20/24; root+cf 18/24),
  but a 4-round paired screen (96 rows) was a **tie on exact: plain 73/96 vs cf 73/96**.
  cf improved probe bits (553 vs 539/576) and format completeness (4/4 vs 3/4 complete
  rounds) but worsened contradictions (9 vs 6), false clearances (2 vs 0) and false
  alarms (3 vs 1). Full 3-skill GUIDE hurt in RB1 (ThinkingCap 55→50; Nemo 60→59 with a
  new false clearance) and root-only collapsed in RB3 sealed (57/120 vs 112/120).
  **No prompt version has yet beaten plain exact over multiple paired rounds; the only
  consistent benefit is format completeness.** Treat any single-round gain as noise.
- **The useful mechanism is enforcement, not knowledge:** (a) verdict must agree with
  the row's own six bits (`E5`), (b) output format lock (one line per ID, three
  non-empty `|` fields), (c) probe-order fidelity. Content hints ("dev/type-proof",
  "blindspot audit", long toolkits) add tokens, format risk and contradictions.
- **Automatic skill discovery does not happen** (0/4 rounds read a SKILL.md with the
  right skills advertised and a read tool). Any real skill use needs explicit
  injection or a forced router; do not count on model-initiated skill loading.

## 1b. v3 (state rule) gain did NOT replicate

Adding `state` (simulate literally in printed probe order, track state, judge actual not
intent, report FINAL state, re-check boundaries) to consistency+format+witness gave
84/96 vs plain 73/96 on rounds 0–3, but on fresh seeds 4–7 plain 79/96 vs cfws 76/96.
Per-round diffs cfws−plain across 8 rounds: [+4,+7,0,0,−4,0,−2,+3]. Combined: plain
152/192 vs cfws 160/192 (+4.1 pp) but false clearances 3 vs 8. **Rejected.**

Lesson: even 4 paired rounds on 8 repeated families is underpowered; half-sample
selection produces apparent +11 pp. Also, state simulation rules alone cannot fix
errors where the model's simulated bits are themselves wrong (false clearances). No
prompt has yet passed a confirmed, safety-clean gate.

## 1c. v4 (adds literal-evaluation rule) — strong dev signal

8 paired rounds on dev-hard: v4 175/192 exact (91.1%) vs plain 152/192 (79.2%)
(+12.0 pp, exact McNemar p=0.00007, 28 wins vs 5 losses), bits 1139 vs 1084,
contradictions 5 vs 12, false clearances equal 3 vs 3, false alarms worse 5 vs 2,
format complete 8/8 vs 6/8. Per-round [20,23,23,23,23,21,20,22] vs
[14,15,22,22,21,19,21,18]. Still repeated dev families; **fresh unseen-family test** (`families_fresh.py`: sharded
counter, Raft vote, outbox recovery, percent-path) **did not replicate**: plain 44/48
(91.7%) vs v4 42/48 (87.5%); contradictions 0 vs 2; false clearance 0 vs 1. The fresh
set was also near ceiling (plain 92%), so it lacks power — but there is no gain and
safety is worse. v4 is dev-family-specific; do not claim general effect.

## 1d. External-suite replication on CRUXEval (hard slice) — positive

Full CRUXEval output-prediction scan (800 items, 1 round plain): 723/800 = 90.4%,
77 failures (all literal simulation/order/arithmetic errors). On those 77 hard items
over 3 paired rounds (231 rows): **plain 125/231 (54.1%) vs adapted-v4 148/231 (64.1%)
= +9.96 pp; v4 wins 50 / plain 27; exact McNemar p=0.0117**; per-round plain
[39,43,43] vs v4 [48,52,48]; all parsed, all packets complete. This is the first
unseen *external* suite gain; caveats: hard slice selected from plain failures via a
single screening round (prompt not tuned on CRUXEval), one model, no sham rule yet,
public benchmark contamination risk. Needs sham control, second model and fresh
sealed confirmation (e.g., split-half hard selection). **Sham control done:** on the same
77 hard items (2 rounds, 154 rows), a same-length generic sham rule scored 86/154 vs
plain 82/154 (+2.6 pp, p=0.64); v4 scored 100/154 vs sham (+9.1 pp, v4 wins 34/20,
p=0.076). The gain is rule content, not prompt length.

## 2. Error taxonomy (where plain ThinkingCap actually misses)

- **RB3 sealed plain: 112/120 exact; 8/8 misses are wrong probe bits, 0 wrong
  verdicts.** Misses concentrate in api_contracts (3), distributed_state (2),
  concurrency (2), temporal (1); zero in architecture, parsing, crash recovery,
  persistence.
- **Probe position bias:** 5/12 wrong probes were position 5, and positions 5–6
  (boundary/edge probes) dominate. The model gets the verdict policy but mis-simulates
  the last/edge probe (e.g., rate-limit window boundary, clock-skew inclusive
  tolerance, token-bucket refill cap, idempotency duplicate probe).
- **State/ordering simulation is the weak skill**, not boolean policy reading.
  Hard-dev misses cluster in crash-recovery transaction rollback, persistence
  manifest/fsync, architecture cycle/transitive edges, and temporal watermark/cap.
- **Contradiction class (`PASS` with bits implying `FAIL`)** persists across models
  (ThinkingCap, Nemo guided, DeepSeek guided, Pi smoke) — a concrete self-check target;
  `consistency+format` reduced contradictions from 4 to 2 on dev screen.
- **Format collapse is a real failure mode:** full guide (RB1 attempt 1) and root-only
  (RB3 sealed packet 2) dropped the pipe fields; a format rule fixed it in dev screen.

## 3. Explanation quality (RB2)

- The guide raises citation-style metrics (ThinkingCap E1 51→59, E2 31→38, E4 25→36
  out of 40) **without improving accuracy** — style and decision quality dissociate.
- Even 100%-label Nemo plain only cites a concrete falsifying input on 36/40 FAIL rows;
  DeepSeek/Neon are 40/40. Never use label accuracy alone as reward; gate SFT corpora
  and RL rewards on E2/E4/E5.
- Frequent E2 failure is citing a control/valid probe instead of a *differing* probe.
  A minimal "cite a probe whose actual result differs from policy" rule is a candidate
  next variable (test separately from format/consistency).

## 4. Inference and harness insights

- Server defaults (T=1.0, `enable_thinking=true`) dominate variance and cost:
  ThinkingCap completion 5.7k–22.7k tokens, 38–150 s; Nemo 15k–22k tokens, 179–263 s;
  Swift 7/8 hit the 32k Pi cap. Effective throughput ≈160 tok/s (ThinkingCap) and
  ≈80 tok/s (NemoChonk); server `avg_generation_tps` is decode-only and misleading.
- **Config test result (T=0 + enable_thinking=false on ThinkingCap): catastrophic.**
  On dev-hard, 4 rounds × 6 arms: plain 1/96 exact (2/4 complete rounds), consistency
  2/96, format 8/96, cf 3/96, witness 3/96 (0/4 complete), cfw 9/96; contradictions
  16–37, false clearances up to 3. Disabling hidden thinking destroys state-simulation
  accuracy and format compliance even though wall time drops to ~5–7 s/run.
  Original server settings restored and verified (T=1.0, enable_thinking=true).
  Do not use thinking-off for this reviewer task; T=0 with thinking ON is still
  untested (separate variable).
- Sandbox pitfalls fixed and recorded: PI_OFFLINE=1, stdin `/dev/null` (D38), Node 24
  for context-mode (D41), exact skill restriction via `--no-skills --skill` (D44).

## 5. Evaluation/statistical insights

- Difficulty is bimodal: trivial dev 24/24; hardened dev 14/24 (58%); RB3 sealed plain
  112/120 (93%). Sealed must be calibrated on a separate split to land in 50–80% or
  effect size is unmeasurable; family-level dependency means repeated rounds are not
  independent examples.
- A single smoke pair is not reproducible (smoke guided 15/15 vs fresh guided 50/60);
  report per-round ranges and paired flips.
- `+8 pp` on n=120 needs ~25–35 discordant pairs favouring the change; small samples
  mostly produce noise. Pre-register one contrast, one primary metric, safety gates
  (false clearances/contradictions) and leak-free splits.

## 6. Training / distillation insights

- The failed guide should not be distilled. If distilling capability, use the
  strongest oracle-verifiable teacher (DeepSeek Flash / NemoChonk), capture auditable
  reasoning, filter by executable oracle + RB2, and train a supported small Qwen
  (Qwen3.5-4B LoRA stack) prompt-free, then test on fresh sealed families.
- Real historical traces exist (84 Codex sessions dev-loaded, 65 verification-signal;
  2 DeepSeek Pi sessions with passing tests) but are mostly proprietary/uneven and lack
  oracle labels; treat as auxiliary sanitized corpus, not the primary demo.
- No weight training until a fresh sealed prompt/config contrast passes; otherwise
  the model learns unverifiable behaviour.

## 7. Ranked next experiments

1. Confirm `consistency+format` on a NEW frozen sealed set (new families; RB3 v1 is
   spent) with paired plain vs cf; add row-order/bit-order contract.
2. Test T=0 / thinking-off as a config variable on dev + new sealed (variance/cost,
   not a prompt claim).
3. Add a `witness` component ("for FAIL cite probe N whose actual differs from
   policy; for PASS control") and test as one variable; measure RB2 E2/E4 + accuracy.
4. Add state-tracking micro-rule ("evaluate operations sequentially and report the
   FINAL state/op; recompute boundary probes") adapted to edge-case misses; check it
   does not become a ritual.
5. Only after a confirmed prompt/config gain: oracle-filtered teacher traces → small
   Qwen SFT (prompt-free sealed eval) → RLVR if SFT transfers.
