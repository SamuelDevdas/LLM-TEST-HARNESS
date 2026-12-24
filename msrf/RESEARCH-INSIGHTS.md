# Research insights (cross-experiment synthesis)

Living synthesis of what we learned across Review Bench RB1–RB3, prompt-rule screens,
CRUXEval, and the Qwen3.5-4B QLoRA proof. Detailed evidence lives in `RB-LEDGER.md`,
`CONSTRAINT-PROMPT-PLAYBOOK.md`, `FB2` (`RB2-REPORT.md`), `FINETUNE-4B-E2E.md`.
No claim here overrides the raw receipts/JSONs.

## 1. What actually moves behaviour

- **Prompt rules: small constraints can help, but stacking plateaus.** Short constraint
  rules (consistency, format, witness, state, literal) are the useful shape; long
  guides/rituals/toolkits repeatedly hurt (RB1 full guide 55→50 ThinkingCap; Nemo 60→59;
  RB3 root-only sealed 112→57/120).
- **v4 bundle (consistency+format+witness+state+literal)** was the only rule bundle
  with an external gain: adapted to CRUXEval output prediction, 148/231 (64.1%) vs plain
  125/231 (54.1%) on the 77-item hard slice, +9.96 pp, McNemar p=0.0117; same-length sham
  control was not significant vs plain (p=0.64), v4 > sham by +9.1 pp (p=0.076).
- **v4 on dev-hard** was +12.0 pp over 8 paired rounds (175/192 vs 152/192, p=0.00007),
  but did **not** generalize to easy fresh synthetic families (42/48 vs plain 44/48) and
  prompt stacking plateaued (v4+mutation 94/154 vs v4 100/154, p=0.48).
- **Automatic skill discovery does not happen:** 0/4 rounds read a skill even with the
  right skills advertised + a read tool. Explicit injection or forced routing only.
- **Verified supervision (fine-tune) is the clear win:** Qwen3.5-4B QLoRA on 500
  oracle-verified CRUXEval examples improved held-out 240 items from 57/240 (23.75%) to
  72–78/240 (mean 31.25%, +7.5 pp), all 3 seeds p<.05 (0.0005–0.0135); shuffled-target
  sham collapsed to 3/240 (1.25%); 400 iters underperformed 200. Details:
  `FINETUNE-4B-E2E.md`.

## 2. Error taxonomy (where plain ThinkingCap misses)

- RB3 sealed plain: 112/120 exact; **8/8 misses were wrong probe bits, 0 wrong
  verdicts**. Misses clustered in api_contracts (3), distributed_state (2),
  concurrency (2), temporal (1); zero in architecture/parsing/crash recovery/persistence.
- **Position 5/edge probes dominate** (5/12 wrong probes at position 5). State/ordering
  simulation is the weak skill, not boolean policy reading.
- **Contradictions** (`PASS` with own bits implying `FAIL`) appear across
  ThinkingCap/Nemo/DeepSeek/smoke; consistency rules target them but can trade false
  clearances/false alarms.
- **Format collapse** is real (dropped pipe fields in RB1 guided attempt 1 and RB3
  root-only packet 2); format rule helps completeness.

## 3. Explanation quality (RB2)

- Guide raised citation-style rates (ThinkingCap E1 51→59, E2 31→38, E4 25→36/40) without
  increasing accuracy; style and decisions dissociate.
- Even 100%-label Nemo plain cited a concrete falsifying input on only 36/40 FAIL rows;
  DeepSeek/Neon 40/40. Gate SFT corpora and rewards on E2/E4/E5, not labels alone.
- Frequent E2 failure: citing a matching/control probe instead of a differing probe.

## 4. Inference and harness

- Server defaults (T=1.0, thinking on) dominate variance/cost: ThinkingCap 5.7k–22.7k
  completion tokens, 38–150 s; Nemo 15k–22k, 179–263 s; Swift 7/8 hit 32k cap. Effective
  throughput ~160 tok/s ThinkingCap, ~80 Nemo; server `avg_generation_tps` is decode-only.
- **T=0 + enable_thinking=false is catastrophic** on ThinkingCap (1–9/96 exact, many
  contradictions/format failures across 6 arms): hidden thinking is essential. Settings
  restored (T=1.0, thinking on); T=0 with thinking ON remains untested.
- Harness fixes: PI_OFFLINE=1, stdin `/dev/null` (D38), Node 24 for context-mode (D41),
  exact skill restriction via `--no-skills --skill` (D44), unload serving model before
  training, Splash+DFlash for Qwen3.8-27B gave ~9.5× speedup (10.1 s vs 96.3 s/4-item packet).

## 5. Evaluation and statistics

- Difficulty bimodal: trivial dev 24/24, hardened dev 58%, RB3 sealed plain 93% — calibrate
  to 40–70% on a separate split. Families are correlated; rounds/permutations are not
  independent examples.
- Single rounds/smoke pairs are noise (guided smoke 15/15 vs fresh 50/60; round-0 prompt
  screen reversed over 4 rounds). Require multi-round/fresh-seed replication, Wilson CIs,
  paired exact McNemar, and controls (sham rule / sham training / seeds).
- Full fine-tune proof: 3 seeds + held-out n=240 + sham; training 147 s, 4 GB RSS,
  31 MB adapter.

## 6. What is proved vs not

- **Proved on CRUXEval held-out:** 4B QLoRA on oracle-verified examples yields a stable
  prompt-free gain (+7.5 pp, 3 seeds p<.05; sham collapses).
- **Promising external but not sealed-confirmed:** v4 constraint bundle (+9.96 pp on hard
  CRUXEval slice; sham passed).
- **Rejected:** long guides/rituals/toolkits, root-only sealed RB3, auto-discovery,
  thinking-off, mutation stacking, single-round prompt claims.
- **Still open:** fresh non-public executable task family for generalisation, fresh
  Review-Bench sealed v2 if pursuing prompt rules, 27B QLoRA scale-up, RL, and MSRF v5
  weight transfer (separate task).
