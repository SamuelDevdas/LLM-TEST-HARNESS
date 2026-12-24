# PatchReview pilot — executable code-review task family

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

## Provenance / audit
- Retro-audit of CRUXEval splits (`results/crux-audit.json`): 0 train/valid/sealed
  function-code or pair overlaps; OK.
- Raw pilot files: `/tmp/pi/patchreview-pilot2/` (copy in `results/`), base eval
  `/tmp/pi/patchreview-base2.json` (copy in `results/`).
- Next: author harder v2 (subtle/multi-site mutations + non-trivial equivalent refactors),
  balanced labels, function-disjoint split, Stage-0 `preflight_split.py` gate, then compare
  plain vs reviewed-skill prompt and frozen stronger-model baseline.
