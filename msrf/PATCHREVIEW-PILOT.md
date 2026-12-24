# PatchReview pilot — executable code-review task family

**STATUS: CLOSED as a confirmatory research route (testbed only).** Binary variants hit
ceiling (78–88% base); witness prompt/SFT variants were negative and the 65-task sealed set
is exposed. No more authored-function variants, prompt screens or SFT runs. See
`msrf/BRANCH-DECISIONS.md`. The next active branch is a real-repo executable code-review
benchmark.


**Question:** can we build a private software-engineering *review* task with an exact
executable oracle (not code-output prediction) and measure headroom for local models?

## Construction
- `msrf/finetune/build_patchreview.py`: 16 small private authored Python functions across
  validation, pagination, retry/backoff, parsing, permissions, dedupe, ledger, escaping,
  clamping. Each has a documented finite valid-input domain.
- Candidate patches are AST mutations of the original (comparison/op/boundary/constant/
  call/attribute edits + equivalent boundary shifts) plus safe transformations.
- **Oracle:** execute original and patch on **every input in the finite domain**; label
  **PASS** iff outputs are identical on all inputs (any exception counts as different),
  **FAIL** otherwise with a concrete witness.
- Task prompt shows the contract, valid-input description, original and patched function;
  asks for exactly `PASS` or `FAIL`.

## Pilot result (pilot split seed 20261230; all authored functions; no train split yet)
105 tasks: **76 FAIL / 29 PASS**. Evaluated with prompt-only Qwen3.5-4B-MLX-4bit, greedy,
max 12 tokens, batch 8.

| Metric | Result |
|---|---:|
| Base exact | **81/105 (77.1%)** |
| FAIL recall | 59/76 (77.6%) |
| PASS recall | 22/29 (75.9%) |
| Predicted labels | 66 FAIL / 39 PASS |
| Always-FAIL majority baseline | 76/105 (72.4%) |

Base beats always-FAIL by only ~4.7 pp; accuracy is above the 40–70% calibration target,
so this pilot is **development-only** and not a confirmatory benchmark. The task family
is real executable review and fast (13.6 s / 105 items), with clear headroom, but needs a
harder / class-balanced v2 plus a function-disjoint train/valid/sealed split before any
prompt/skill/fine-tune claim.

## PatchReview v2 — expanded function-disjoint splits (still above calibration)

`build_patchreview.py` now has 24 private authored functions; explicit function-disjoint
splits (seed 20261231): train 9 fns / 56 tasks (44 FAIL, 12 PASS), valid 5 fns / 33 tasks
(29/4), sealed 10 fns / **98 tasks (60 FAIL, 38 PASS)**. Labels exact on finite domains.

Base Qwen3.5-4B on sealed: **80/98 (81.6%)**; FAIL 51/60 (85.0%), PASS 29/38 (76.3%);
predicted 60 FAIL / 38 PASS; always-FAIL majority baseline 60/98 (61.2%). Still above
the 40–70% calibration target — harder v3 needed (longer/stateful functions, subtler
semantic changes, better label balance). Splits saved under `results/patchreview-v2/`.

**Exploratory prompt screen** (same exposed sealed set; development only, not a claim):
prepending a 4-bullet review checklist (boundary ops, boolean/branch order, edge/exceptions,
equivalent refactors) moved base **80 → 86/98 (+6.1 pp; wins 9 / losses 3; exact McNemar
p=.146)**. Directional only; n=98 and the split is calibration-exposed; needs a fresh
harder sealed split and pre-registration before any claim.

## PatchReview v3 — harder stateful functions (preflight STOP: still too easy)

`build_patchreview_v3.py`: 12 new stateful/multi-branch functions (pipelines, commands,
routing, config merge, retry policy, scoring, frame decode, window sum, orders, first
-duplicate, scoring buckets, name cleanup). Function-disjoint audit passed (0 overlap):
train 24 (12/12), valid 16 (8/8), sealed 8 functions / **69 tasks (35 FAIL / 34 PASS)**.

Preflight (`preflight_split.py`) auto-ran base eval and correctly returned **STOP exit 2**:
base Qwen3.5-4B **61/69 (88.4%)**, outside the 40–70% target (`BASE_OUT_OF_RANGE`).
Longer/more-branched functions did not make the task harder for 4B; it is very good at
tracing short Python with obvious single-site mutations.

## PatchReview v4 — two-edit patches on v3 functions

`build_patchreview_v4.py` composes a second AST edit on sampled variants (plus safe
transforms), keeps rare-witness FAILs and verified PASSes, balanced labels per function.
Splits: train 24 (12/12), valid 16 (8/8), sealed 65 (35 FAIL / 30 PASS); function-disjoint
audit passes. Preflight auto-eval: base **51/65 (78.5%)** — still outside 40–70%; preflight
correctly returned **STOP exit 2** (`BASE_OUT_OF_RANGE`). Two-edit mutations did not drop
binary PASS/FAIL difficulty enough for 4B.

**Witness-required variant:** `eval_patchreview_witness.py` asks `PASS` or `FAIL <args>`
where FAIL needs one valid-domain witness whose execution differs; verdict accuracy and
witness validity are scored separately. Base Qwen3.5-4B on v4 sealed: **exact 19/65
(29.2%)**; verdict-only 72.3% (PASS 17/30, FAIL verdict 30/35); **valid witness only 2/35
(5.7%)**. Most outputs were PASS guesses or malformed/out-of-domain witnesses. So binary
verdict is too easy (78.5%) and executable-witness exact is below target (29.2%); neither
is in the 40–70% calibration band. **Graded witness score** (defined before looking at
skill results): PASS task = 1 if PASS verdict; FAIL task = 0.5 correct FAIL verdict +
0.5 valid executable witness. This reflects real review (verdict + actionable failing
input) and puts v4 base at **50.8%** — inside the calibration band. Secondary: exact
witness 29.2%, verdict accuracy 72.3%, valid witness 2/35.

**Prompt fix (format was ambiguous):** evaluator now prints the positional-parameter
shape and a concrete JSON-array example (`FAIL [[1,2]]` for one list arg; `FAIL [3,"timeout"]`
for two args). Base v4 sealed with fixed prompt: **graded 53.8% (35/65)**, exact witness
**35.4% (23/65)**, verdict **72.3%**, valid witness **3/35 (8.6%)**. The witness-format
prompt is now well-specified; 53.8% graded is inside 40–70% and has real headroom.

**Prompt screens under fixed prompt (same exposed v4 sealed; development only):**
both prompt additions **hurt** — 3-bullet checklist graded **53.8% → 37.7%** (−16.1 pp),
verdict 60.0%, witnesses 6/35; verify-witness prompt graded **25.4%**, verdict 36.9%,
witnesses 4/35. Plain fixed prompt remains best (53.8%). Prompt-only witness guidance is
rejected as-is; test prompt-free fine-tuning next.

## Witness-SFT QLoRA pilot (seed 0) — NEGATIVE

Built function-disjoint witness SFT data (`build_patchreview_witness_data.py`): 11 train
functions (v2/v3 train/valid only; v4 sealed excluded), **128 train tasks (83 FAIL / 45
PASS)** and 50 valid tasks. Targets are `PASS` or `FAIL <json args>` with verified witnesses.
Trained 4B QLoRA seed 0: 200 iters, lr 2e-5, rank 8, mask-prompt, seq 1024 — **480 s**
(val loss 0.106; long prompts made this ~3× slower than CRUXEval).

| Arm (v4 witness sealed, 65 tasks) | Graded | Exact witness | Verdict | Valid witness |
|---|---:|---:|---:|---:|
| Base Qwen3.5-4B | **53.8%** | 23/65 | 72.3% | 3/35 |
| QLoRA witness SFT seed 0 | 50.8% | 23/65 | 66.2% | **0/35** |

**Negative:** tuned model overfit the output format (`FAIL ["save"]`, `FAIL ["validate"]`
style guesses) without learning executable witness semantics on unseen functions. Do not
scale seeds/sham; witness SFT needs much more diverse functions/executable rollouts or a
simpler verdict task; revisit after real-repo patches.

## Provenance / audit
- Retro-audit of CRUXEval splits (`results/crux-audit.json`): 0 train/valid/sealed
  function-code or pair overlaps; OK.
- Raw pilot files: `/tmp/pi/patchreview-pilot2/` (copy in `results/`), base eval
  `/tmp/pi/patchreview-base2.json` (copy in `results/`).
- Next: author harder v2 (subtle/multi-site mutations + non-trivial equivalent refactors),
  balanced labels, function-disjoint split, Stage-0 `preflight_split.py` gate, then compare
  plain vs reviewed-skill prompt and frozen stronger-model baseline.
