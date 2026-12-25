# Research north star — do not drift

## Core question
Can carefully engineered **skills** plus **weight transfer** (QLoRA / RL) make a local
model match or beat frontier models on **real software-engineering review tasks**?

## Target task
**Real repository patch review** with an executable / hidden-test oracle — e.g. seeded or
real bug-fix commits, repo context, model must approve/reject and give a failing input or
bug explanation. Not synthetic authored `def f(x)` micro-functions, not CRUXEval code-output
prediction.

## Primary metrics
- Patch verdict accuracy (paired items, Wilson CI + exact McNemar)
- **False-approval rate** on broken patches (safety-critical; must not rise)
- Valid executable counterexample / witness rate
- Cost: eval seconds, tokens, training time; secondary explanation quality

## Evidence map (as of 24 Dec 2026)
| Question | Current evidence |
|---|---|
| Do prompt/skill guides help local models? | **No positive evidence.** RB1–RB3 guide route closed; guide neutral/negative; auto-discovery 0/4; CRUXEval v4 prompt external screen not sealed-confirmed. |
| Does QLoRA on oracle labels transfer to weights? | **Task-specific only.** Held-out CRUXEval 4B QLoRA +7.5pp, 3 seeds p<.05, sham collapses; public task; no cross-family claim. |
| Does it transfer to another executable family? | **No.** SynExec clean v3 REJECT; authored PatchReview binary ceiling / witness prompts + SFT negative; synthetic branch closed. |
| Does it work on real repo software-engineering review? | **Yes — clean fresh confirmation PASSED (internal claim-ready).** Base 4B 34/65 (52.3%, false approvals 75.6%) → clean QLoRA 3 seeds 60/59/62 (92.3/90.8/95.4%), all p<.05, mean false approvals 7.3%; sham collapses 41.5%; matches 35B local strong baseline (93.8%, FA 9.8%). Not yet frontier API or multi-file scope; external claim human-gated. |

## Direction rules
- **Allowed next work:** build a ~30-item real-repo patch-review pilot with hidden tests /
  executable oracle; run base Qwen3.5-4B + strongest available local/frontier model +
  majority baseline; target 40–70% base accuracy. Go/no-go before any train/split scaling.
- **Forbidden detours without explicit reopen:** more authored synthetic task variants,
  prompt-rule stacking, tiny witness-SFT sweeps, tuning on exposed sealed sets, new process
  tooling when no empirical decision is blocked on it.
- **Promotion gates:** prompt/skill must clear a paired fresh-split screen; weight transfer
  needs clean disjoint splits + ≥3 seeds + sham + pre-registered criterion; real-target
  claims need fresh private repo holdout.
- **Cadence:** every milestone updates `msrf/BRANCH-DECISIONS.md`; any 2 circling hints ⇒
  stop/close the branch instead of another variant.

## Autonomy & human gates (minimise asks)
- **Proceed autonomously** inside the active branch/north-star and pre-approved budget
  (single experiment ≤20 GPU-min; branch ≤2 GPU-hours; no paid API/model > $5 or >20 GB):
  splits, audits, screens, confirmations, training, eval, stats, sheets, registry, branch
  close/switch, **backtracking/reverting a failed step, changing hypothesis/direction within
  the north-star, scoping a new branch**, self-correction, docs/skills, commits. **Do not ask
  “should I continue?”**
- **Report only, then continue:** routine screen/confirm results, backtrack/redirect, branch
  status.
- **Ask human only for critical/step-change decisions:** change the north-star question or
  target task; declare external/public claim or deploy; change a criterion on the same
  exposed data to force a claim; delete/overwrite immutable evidence/sealed data; exceed
  budget; irreversible/external consent. Picking an internal next branch is not a human
  decision.

## Step-progress loop (only active branch)
1. **Build the real-repo pilot (30 items):** real repository patches + hidden
   tests/executable oracle; repo-file/function-disjoint; freeze manifest + audit.
2. **Baseline gate:** base Qwen3.5-4B + strongest available model (Qwen3.8-27B via oMLX
   or frontier API) + majority baseline; metrics = verdict accuracy, **false-approval
   rate**, valid witness, cost. Target base 40–70% with headroom.
3. **One intervention:** test one short review skill/checklist on the real pilot with a
   paired fresh split; safety gate = no rise in false approvals. If ceiling/floor or
   negative, adjust once and close/redesign — do not stack prompts.
4. **Only after a real signal:** build oracle-labelled QLoRA train/valid/sealed
   (function/repo-disjoint), 3 seeds + sham, pre-registered criterion, review sheet,
   compare against frozen frontier/strong baseline (gap closed %).
5. **Every loop:** update branch ledger + registry; stop when the remaining items cannot
   change the decision; no synthetic variants or process tools unless they block a step.
