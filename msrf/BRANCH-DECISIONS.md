# Branch decisions — anti-circling log

**Direction check:** `msrf/NORTH-STAR.md` (real-repo executable code review). If you cannot
state how the proposed run tests the north-star question or its next gate, it is a detour.

Every research route is a branch. Status: **ACTIVE** · **CLOSED** · **POSITIVE-CLOSED** ·
**BLOCKED**. A closed branch cannot get another variant without an explicit reopen decision
(new independent variable / real data / new task family / stronger model) recorded here.
Family budget: max **2 development iterations** per synthetic/authored family.

| Branch | Attempts / evidence | Outcome | Status / reopen condition |
|---|---|---|---|
| **Prompt-guide / skill route (local models)** | RB1 3 models × 4 rounds; RB2 explanation rubric; Phase2 ablations + auto-discovery; RB3 sealed prompt confirmation; CRUXEval v4 prompt hard-slice screen | Guide neutral/negative for local models; RB3 sealed failed (plain 112/120 vs root-only 57/120, p<.0001); auto-discovery 0/4; v4 prompt +9.96pp external CRUXEval but no fresh sealed confirmation; prompt stacking plateaued | **CLOSED** for local prompt-guide claims; training on guide not allowed. Reopen only with a genuinely new prompt hypothesis + pre-registered new sealed v2 |
| **CRUXEval QLoRA (4B prompt-free)** | Held-out split 500/60/240; audit zero code/pair overlap; 3 seeds + sham | Base 57/240 → tuned 75/72/78/240 (+7.5pp mean; each seed p<.05; wrong-target sham 1.25%) | **POSITIVE-CLOSED (task-specific only)** — public task, no cross-family claim; do not tune further |
| **SynExec synthetic code-execution** | v1 (floor negative), v2 (skewed primary directional; balanced contaminated/retracted D45), v3 clean globally-disjoint balanced | v3 base 27.1% below target; seeds +4.2/+3.3/+2.9pp, p=.229/.302/.401; sham 0/240; REJECT | **CLOSED NEGATIVE** — no more SynExec variants. Reopen only with non-synthetic executable data |
| **PatchReview synthetic authored micro-functions** | v2 binary 81.6%; v3 stateful 88.4% (preflight STOP); v4 two-edit 78.5% (preflight STOP); witness fixed prompt graded 53.8% (exact 35.4%, verdict 72.3%, witness 3/35); 2 prompt screens negative (37.7%, 25.4%); witness-SFT seed0 negative (graded 50.8%, witness 0/35) | Binary ceiling, witness hard/format-overfit; prompt/SFT negative; sealed set exposed; 6+ iterations exceeded 2-iteration synthetic budget | **CLOSED as confirmatory route — testbed only** (gallery + scripts can debug). No more authored-function variants, prompt screens or SFT runs. Reopen only via real-repo tasks or a different intervention class |
| **Real-repo executable code-review benchmark** + clean QLoRA | Clean next82: base 59.8% → seeds 90.2/90.2/91.5%, FA 0–4.2%, sham 41.5%; clean next strong 98.8%. **Final fresh 65 (7 unused funcs, pre-registered): base 34/65 (52.3%, FA 75.6%) → seeds 60/59/62 (92.3/90.8/95.4%), all p<.05 (6.2e-6/4.2e-7/7.5e-9), mean 92.8% (+40.5pp), FA 2.4/12.2/7.3% (mean 7.3%), strict 65/65** | **Final fresh confirmation PASSED pre-registered criterion**; claim-ready internal result: clean real-repo QLoRA generalises to fresh function-disjoint sealed suite, replicates across 3 seeds, safe false-approval drop; sham causal | **CLAIM-READY (internal)** — external/public claim needs human gate; next optional strong/frontier baseline comparison on final suite |
| **27B / RLVR** | None | — | **BLOCKED** until a clean real-task signal with 4B exists |

## Standing rule
Before any new run: check this table → if branch is CLOSED, stop. If the proposed run would
just tweak a synthetic generator/mutation/prompt/SFT on a closed branch, it is a circle;
record the refusal and choose the next active branch. Update this table at every milestone.

**Automatic self-correction on circling hints (any 2):** repeated variants on a closed or
synthetic family; only generator/mutation/prompt/seed tweaks; ceiling/floor/outside-40–70
on 2 consecutive runs; 2+ negative screens on same branch; reuse of an EXPOSED sealed set;
>2 dev iterations or >30 GPU-min on synthetic family without a clean positive screen; or a
proposed run that cannot change a branch decision. **Action:** STOP before compute → add a
Correction row below → update RB-TASKS/AGENTS/DEFICIENCIES → switch to next active branch
(or BLOCKED + ask user) → tell the user plainly. Reopen only with new hypothesis + fresh data.

### Gate validation status
- `msrf/finetune/circle_gate.py` + `circle_gate_cases.jsonl`: **specification/unit test only**
  (dev 12/12, "holdout" 12/12) — cases and labels were authored by the same agent as the
  rule, so this proves the script implements the policy, **not** that the policy extrapolates.
- **Prospective extrapolation test (open):** freeze gate v1; log every real experiment
  proposal after 2026-12-24 with gate decision + human/agent rationale in
  `msrf/finetune/results/circle-gate-prospective.jsonl`; after ≥10 real proposals evaluate
  false stops, missed circles, and whether decisions changed; only then claim process
  extrapolation. No new synthetic proposals to generate a test set.

### Corrections log
| Date | Hint | Action | Compute saved |
|---|---|---|---|
| 2026-12-24 | SynExec v1→v2→v3 then authored PatchReview v2→v3→v4→witness prompts→witness SFT: repeated ceiling/floor/negative signals on same synthetic reality | Closed prompt-guide/SynExec/authored PatchReview branches; declared authored PatchReview testbed-only; next = real-repo executable pilot | Avoided further synthetic variants/seeds/sham/SFT runs (≥8 min/seed + docs); future GPU redirected to real-repo pilot |
| 2026-12-24 | Proposed witness prompt screens after sealed set already exposed for baseline + two prompt screens | Retired exposed set from confirmatory use; recorded prompt screens as development-only negative; no confirmation claim | Avoided a fresh 3-seed/sham run on an uninformative/saturated task |
