# RCCA — evaluation bugs (compounding time-wasters, 2026-12-15)

## Problem
A run of eval-script defects repeatedly invalidated or slowed the benchmark, each costing a
re-run (10–30 min): temp kwarg crash, missing prompt template in one runner, 3072-token cap
truncations, raw-output text false-pass, Yes/No vs True/False mismatch, hard-coded max_tokens in
another script, uncaught generate error, resume mixing different eval sets.

## Root cause (five whys)
1. **Four eval scripts duplicated the same loop** (eval_adapter / eval_realwork / eval_visual /
   eval_robust) → every fix had to be made in N places, one was always missed (max_tokens hard-coded
   in eval_visual; template only in eval_robust; try/except missing in eval_visual).
2. **Config lived in code defaults** (3072 literal, template path, sampler) → changed in one script
   only; no single source of truth.
3. **No test gate for an eval script before spending GPU** — `preflight.mjs` validated the *puzzle*
   config/dataset/grader, never the eval runners (caps, templates, error handling, resume keys).
4. **Each bug was fixed at the symptom** (edit one number) instead of the shared cause.
5. **Systemic root**: the eval runner layer was never consolidated — four copied loops with no
   schema, no config file, no lint. Every new dimension (realwork, visual) copied the loop again.

## Corrective actions (systemic)
- **One config file**: `msrf/eval/eval_config.json` — `max_tokens 16384`, `temperature 0`,
  `prompt_template prompts/A_baseline.txt`, `val_set val-24.json`; all runners read it (env overrides).
- **Lint gate** `msrf/eval/lint_eval.py` (runs in preflight): fails if any eval script contains a
  bare `max_tokens=<number>` literal or `temp=` kwarg (must come from config), and requires
  `try/except` around `generate(`.
- **Preflight already checks** grader 28/28 + dataset + configs + decontamination; add lint (above).
- **Rule**: any new eval dimension = data + grade function only; never copy the runner loop.
  One runner (`eval_robust.py`) handles any task list (dataset, realwork, visual).

## Prevention
- Before any eval run: `python3 msrf/eval/lint_eval.py && node msrf/eval/preflight.mjs`.
- Record each eval bug in this file; if the same class recurs twice → refactor, don't patch.
