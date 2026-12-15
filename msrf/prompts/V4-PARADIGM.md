# MSRF v4 — the paradigm (adaptive multi-method reasoning)

## What the intended idea is

Most reasoning prompts and RL datasets are **one-dimensional**: they show one chain of thought,
usually deductive, from a single perspective. A model trained on that learns *a* procedure, not the
ability to choose one. Human problem solving does the opposite:

1. **Classify the problem** (what kind of reasoning does it need?),
2. **Consider several reasoning modes** (deductive, abductive, analogical, probabilistic,
   counterfactual, heuristic, creative ...) and their trade-offs,
3. **Choose the optimal route** for *this* problem — not a fixed template,
4. **Adapt dynamically**: change route when the current one fails,
5. **Look from other perspectives** (skeptic, adversary, independent cross-check) before committing.

v3.0 mentioned a strategy bank, but in practice the teacher traces rarely named a strategy or
switched methods — the data came out as the same generic `UNDERSTAND/PLAN/SOLVE/VERIFY` template
(0/269 traces contained `[Switching to ...]`). So the student only learned a format, not a method.

## v4 prompt (`msrf-v4.md`) — what changed vs v3.0

| stage | v3.0 | v4 |
|---|---|---|
| 1 | FRAME (restate/given/unknown/assumptions) | FRAME + **[Type] problem classification** |
| 2 | PLAN (pick 1-3 strategies) | **ROUTE**: [Candidates] 2-3 options with trade-off + [Route] the optimal one + [Plan] with fallback |
| 3 | SOLVE (steps; switch if stuck) | **REASON**: explicit `[Route failed: …]` → `[Switching to <strategy>]`, check each step |
| 4 | VERIFY (re-read, reverse check) | **REOPEN**: [Skeptic] literal reading · [Adversary] counterexample · [Cross-check] independent second route |
| 5 | ANSWER (summary, confidence, FINAL ANSWER) | same |

Required markers in every training trace (enforced by filter):
`[FRAME]`, `[ROUTE]`, `[REASON]`, `[REOPEN]`, `[ANSWER]`, `FINAL ANSWER:`.

## Data consequence — the training data must show the paradigm

For SFT/RL data generation with deepseek + v4:

- each trace must contain a real `[Candidates]` list + `[Route]` choice (not just one unstated path),
- at least some traces should show a failed route and a `[Switching to …]` (negative → adaptation),
- `[REOPEN]` must appear (perspective thinking),
- filter: verifier correct **AND** all required markers present,
- optionally sample diversity: cover each problem type (math, logic, abductive, probabilistic,
  pattern, verbal) so the student sees **routing decisions across types**, not one template.

## RL consequence

- Reward = correctness (verifier) + small structure term (all required sections present,
  `[Route]`/`[REOPEN]` present) — so RL pushes both correctness and the adaptive method.
- RL prompts remain query-only (method must internalise), but the training trace format is v4.
- Also add a small penalty for a trace with no route selection (model must choose a method).

## Next actions

1. Regenerate teacher traces with v4 on the 300-prompt train pool (deepseek-v4.1-flash-1214),
   filter by verifier + v4 structure; rebuild `train.jsonl`.
2. SFT 1-epoch (aligned prompt = eval prompt) and/or RL (GRPO) with the structure-aware reward.
3. Evaluate on val-24 + sealed 48 (plus real-work and visual slices).
