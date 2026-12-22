# Review Bench research note (living)

**Question.** Can carefully engineered skills enable local models to match or exceed
frontier models on real software-engineering review tasks, and can that capability later
move into model weights (SFT → RL)?

**Staged model path (decision 2026-12-22).** Start with the small Qwen as the primary
development reviewer and only scale to larger models after each gate is proved out.
Concretely: ThinkingCap-Qwen4-35B-A3B-MLX-4bit (3B active) is the primary small-Qwen
development model; Swift is the speed contrast; NemoChonk 95B is the larger-model check
run under RB1 but not used for iteration/ablations. Phase 2 ablations, RB2 rubric work and
Phase 3 case authoring run on the small Qwen first; promote to NemoChonk/cloud only after
the guide effect and expected behaviour hold.

**Scope.** Reuse the frozen Review Bench v1 in
`~/Desktop/1-QUICK REFERENCE/reference_projects/SD-PersonalToolbox/utils/review-bench/`
(commit `0ae34ea`). Do not edit its packets, key, scorer or archived evidence. All new
receipts live under `output/review-bench/` in that project and are copied/indexed here.

## Working definitions

- **Frontier reference:** DeepSeek v4.1 Flash (Codex CLI, 4 rounds × 2 arms) and
  Antigravity Neon High (4 rounds × 2 arms), saved in `evidence/cloud/`.
- **Local candidates (verified in Pi models.json / `pi --list-models`):**
  - `omlx/ThinkingCap-Qwen4-35B-A3B-MLX-4bit`
  - `omlx/Swift-Qwen4-35B-A3B-MLX-4bit`
  - `omlx/NemoChonk-Nano-95B-A7B-Preview-oQ3h-mtp`
- **Arms:** `plain` (no skill guide) vs `guided` (inline sanitised dev + root-cause +
  pipeline-blindspot-audit guide embedded in the packet). Pi is launched with
  `--no-skills --no-tools --no-extensions --no-mcp --no-context-files`, so this measures
  explicitly supplied guidance only; automatic skill discovery is Phase 2.
- **Preserved smoke test:** `evidence/pi/pi-0-{plain,guided}.json` (ThinkingCap, round 0)
  stays untouched and is reported separately from the new rounds.

## Evidence gates

| Gate | Criterion to advance | Status |
|---|---|---|
| RB1 Repeatability | 4 matched rounds/model × 3 models, both arms, complete receipts; paired differences + per-round stability reported; smoke kept separate | IN PROGRESS |
| RB2 Explanation/reward quality | Blind rubric: cited input demonstrates stated violation; C569/C835 regressions; explanation quality separated from executable accuracy | OPEN |
| RB3 Generalisation | Fresh unseen cases across mechanisms, dev/calibration/train/sealed split, ≥120 sealed items power plan; preregister ≥+8 pp exact reviews & paired p<.05 with no rise in false clearances | OPEN |
| RB4 Weight transfer | Only after RB3 confirms: prompt-free SFT on disjoint verified traces, compare unguided tuned vs unguided base on fresh sealed cases; RL separately | OPEN |

## RB1 protocol (pre-registered)

- Models: the three local IDs above, one at a time (one GPU workload).
- Rounds: 0–3, both arms, same protocol as `bench.py run` (alternating arm order,
  round-seeded shuffle, timeout 300 s, fresh empty cwd, tools/skills disabled).
- Metrics per call: receipt `seconds`, oMLX delta prompt/completion/cached tokens,
  requests, avg generation/prefill tps, loaded-model memory (`/health`), peak recorded
  across the run. Sidecars `metrics-<round>-<arm>.json`.
- Comparisons: paired plain vs guided per model (paired exact review counts, probe
  accuracy, contradictions, false alarms, explanation field completeness); each local
  model vs saved DeepSeek/Neon round distributions.
- Decision rule: RB1 passes if receipts are complete, repeated rounds are stable enough
  to report (no silent retries), and the guide effect is separated from run-to-run noise.
  No claim of superiority from RB1: 5 defect families × 4 rounds are correlated.

## RB1 results

- **ThinkingCap (small Qwen, fresh 4 rounds):** plain 55/60 exact (91.7%), guided 50/60
  (83.3%); paired guided−plain [−2,−2,+4,−5] (mean −1.25); 0 false alarms both arms;
  contradictions 2/60 both; median 118.2 s plain vs 68.2 s guided. The guide did **not**
  help in this sample, and the saved smoke (guided 15/15 vs plain 11/15) was not
  reproduced — run-to-run variance dominates the guide effect on 5 repeated families.
  See `msrf/RB1-THINKINGCAP.md` and `msrf/reports/rb1-thinkingcap.html`.
- **Swift (fresh 4 rounds):** 0/60 exact, all 8 calls incomplete — 7/8 hit the
  32,768-token cap (Pi `maxTokens`, stopReason ≠ stop, ~138–164 s, ~154–181 tok/s) and
  1/8 refused the task as malformed. Identical config to ThinkingCap; model-level
  capability/instruction failure under the frozen protocol. See `msrf/RB1-SWIFT.md`.
- **NemoChonk (fresh 4 rounds, plain r3 one documented repeat):** plain **60/60 exact
  (100%)**, 360/360 probes, 0 contradictions, 0 false alarms; guided **59/60 (98.3%)**,
  360/360 probes, **1 contradiction/false clearance** (U0 round 0 PASS while bits imply
  FAIL), 0 false alarms. Plain first attempt timed out at 300 s on r3; repeat completed
  15/15 in 275.8 s. Guide did not help; +~5% completion tokens. See
  `msrf/RB1-NEMOCHONK.md`.
- **RB1 cross-model summary:** the inline guide did not improve any local model on fresh
  rounds (ThinkingCap −5 exact rows; Swift both arms unusable; NemoChonk −1 exact row +
  1 contradiction). The saved smoke pair (guided lift) was not reproduced. Swift is
  unusable under the frozen protocol (7/8 capped at 32,768 tokens, 1 refusal).
- Full ledger: `msrf/RB-LEDGER.md`; combined report: `msrf/reports/rb1-all-models.html`.

## Historical dev-skill session mining (exploratory, 2026-12-22)

Metadata-only scan (`msrf/review-bench/mine_sessions.py`, index in `/tmp/pi/`,
committed aggregate in `msrf/review-bench/SESSION-MINING.md`):

- **Codex sessions:** 193 files reference dev-skill markers; **84** non-guardian user
  sessions actually loaded the dev `SKILL.md` (`gpt-6.3-astra`, dates 2026-10-13 →
  2026-12-22, projects `pinescript_algos` 64 / `6-SENKO` 20); **65** have a verification
  signal (passing tests or git commits), **61** qualify as candidate good; 56 report test
  passes, 47 commits, 36 saw both failures and later passes.
- **Pi sessions:** 3 dev-loaded user sessions (2 × `deepseek/deepseek-v4.1-flash-1214` on
  `6-SENKO` with passing tests; 1 × `gpt-6-luna-pro`).
- **Caveats:** literal `Dev gates active:` receipts are rare in real sessions; "loaded"
  means the agent read the skill, not that every step was faithful. Three Codex mega-
  sessions are 0.8–1.4 GB / 2.5–6.7 M output tokens and must be split by turn, not treated
  as single examples. `6-SENKO` and `pinescript_algos` are proprietary: use only redacted/
  abstracted procedure or local-only data with explicit approval; prefer public/own
  projects for shareable datasets. Still gated behind RB2 (quality filter) and RB3
  (generalisation) before any SFT/RL corpus use.

## Phase 2 — root-cause plan

For every miss in RB1/RB2: classify model capability vs missing context vs skill
selection vs skill content vs reasoning/instruction following vs truncation vs inference
config vs evaluator. Then run controlled ablations of the guide components (dev/type-proof,
root-cause, pipeline-blindspot-audit) individually and in pairs, plus automatic skill
discovery vs explicit guide.

## Phase 2 results (summary)

- **Component ablations (ThinkingCap, 4 rounds):** none beat plain exact (55/60).
  root-cause only tied 55/60 with better probes (355 vs 350) and fewer contradictions
  (1 vs 2); dev only 42/60; blindspot only 38/45 complete cells; all three 50/60.
- **Automatic discovery:** with the 3 sanitised skills advertised and a `read` tool,
  ThinkingCap made **0 tool calls / 0 skill reads in 4 rounds**; score 54/60 exact vs
  tool-control 28/30 complete cells (2 format-incomplete rounds) and plain 55/60. Discovery fails at
  the selection/loading step; explicit inline guidance at least puts content in context
  but does not improve accuracy. Details: `msrf/PHASE2-ABLATION.md`.

## RB3 sealed confirmation result (2026-12-22) — GATE FAILED

Frozen 40 hardened families / 120 rows (manifest `55e3b79f…`) on ThinkingCap:
- **plain 112/120 exact (93.3%)**, 120/120 verdicts, 709/720 probes, 2 contradictions,
  0 false alarms/clearances, 4/4 complete packets.
- **root-cause-only 57/120 (47.5%)**, complete packets 57/90, 89/120 verdicts,
  450/720 probes, 12 contradictions, 1 false alarm, 3/4 packets (one packet dropped the
  pipe-delimited fields = full format collapse).
- Paired exact: root wins 3, plain wins 58, exact McNemar p<0.0001, Δ−45.8 pp.

**Decision:** gate failed → no RB4 training, no teacher-corpus generation from this
method; retire the current-guide claim for this model/harness. The sealed v1 cases are
spent and never enter training. A new hypothesis needs a materially different
intervention plus a new sealed set; the sealed set also still sat high for plain (93%)
vs dev hard (58%), so future sealed sets need calibration on a separate split. Details:
`msrf/RB3-RESULT.md`.

## Phase 3 — generalisation plan

New executable-key cases across concurrency, distributed state, crash recovery,
persistence, temporal correctness, API contracts, architecture and multi-file reasoning.
Split development/calibration/training/sealed. Pre-register success before running.

## Phase 4 — weight-transfer plan

**Direction (2026-12-22):** skill-forced (guided) traces are intended fuel for smaller
models — first as SFT distillation data, then as RL rollouts/reward, gated on RB2/RB3.
Two designs are in scope, kept as separate experiments:

1. **Distil then RL (primary).** Collect skill-guided (guide-enforced) traces from the
   latest DeepSeek Flash (secondary: Neon High) as teacher on disjoint training cases,
   filtered by executable exactness and RB2 explanation evidence, filter by executable exactness AND RB2 explanation evidence, SFT a small
   model (e.g. Qwen3.5-4B / small Qwen) on disjoint training cases, then evaluate
   prompt-free on fresh sealed cases. Only if prompt-free SFT shows a transferable
   effect, run RLVR from that adapter with the audited verifier.
2. **Skill-in-the-loop RL then anneal (secondary).** RL the small model with the guide
   present (rollouts under guided prompt) and anneal/evaluate without the prompt. This
   tests whether habit enters the weights rather than teaching prompt dependence.

**Additional candidate corpus (2026-12-22):** older coding-agent sessions (Codex, Claude,
Pi, etc.) that ran with dev/review skills loaded. Usable only as a *separate* data
source with its own gate: provenance/consent, secret + proprietary-source redaction,
split by repo/time/session so sealed eval cannot leak, and executable grounding where
possible (real bug + failing test → passing test gives an RL-verifiable item). Session
traces without executable ground truth can only be behaviour/SFT corpus after RB2-style
blind quality filtering, never reward data. Do not mix them with RB1/RB3 evaluation
families or sealed cases.

Guardrails (existing MSRF lessons apply): verified-only traces (no learned bad
rationale like C835), strict disjoint train/dev/calibration/sealed splits and
decontamination, cap-safe reward, contract check (chat template), reward must not pay
for label guessing or contradicting the trace (RB2 findings gate the reward terms).
Small-scale SFT/GRPO in MSRF already showed parity/no-gain at tiny step counts, so
phase 4 starts only after RB3 confirms the skill effect on unseen cases.
