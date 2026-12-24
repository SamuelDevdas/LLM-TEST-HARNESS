# Branch decisions — anti-circling log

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
| **Real-repo executable code-review benchmark** | None yet | — | **NEXT / only active branch** — first deliverable: ~30 real-repo patch-review tasks with hidden tests/executable oracle, base 4B + strongest available model baseline, majority baseline, preflight range 40–70%; go/no-go before any train/3-seed proof |
| **27B / RLVR** | None | — | **BLOCKED** until a clean real-task signal with 4B exists |

## Standing rule
Before any new run: check this table → if branch is CLOSED, stop. If the proposed run would
just tweak a synthetic generator/mutation/prompt/SFT on a closed branch, it is a circle;
record the refusal and choose the next active branch. Update this table at every milestone.
