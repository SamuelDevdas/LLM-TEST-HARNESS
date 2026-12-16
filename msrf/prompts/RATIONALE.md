# MSRF v3.0 — design rationale (grounded in reasoning research)

The prompt is the independent variable. It encodes the standard problem-solving cycle and
strategy-selection methodology from cognitive science and mathematics education, in the order
they are usually executed.

## Stage structure (sequence) and research basis

| Stage | What it operationalises | Foundation |
|---|---|---|
| [UNDERSTAND] | Restate, list givens/constraints/unknowns, expose assumptions | Polya (1945, *How to Solve It*) phase 1 "understand the problem"; Newell & Simon (1972) problem-space specification |
| [PLAN] | Strategy selection from a bank, justify, produce numbered plan | Polya phase 2 "devise a plan"; Wang et al. (2023) Plan-and-Solve; Toulmin (1958) warrant = the "why it fits" line; Siegler (1996) strategy choice |
| [SOLVE] | Execute plan step-by-step with intermediate results, monitor against givens, switch strategy explicitly | Polya phase 3 "carry out the plan"; Wei et al. (2022)/Kojima et al. (2022) step-by-step prompting; Chi et al. (1989) self-explanation; Flavell (1979) metacognitive monitoring |
| [VERIFY] | Re-read the question, reverse-check (answer -> facts), recompute, look for counterexample | Polya phase 4 "look back"; Weng et al. (2023) self-verification; Popper (1959) falsification; Kahneman & Tversky bias checks |
| [ANSWER] | Decision commitment + calibrated confidence | Polya "final answer"; calibration literature |

## Strategy bank (the "components of reasoning")

Deductive (premises -> conclusion), inductive (pattern -> rule), abductive (best explanation,
Peirce), analogical (structure mapping, Gentner 1983), causal (Pearl 2000), probabilistic (base
rates / uncertainty), heuristic (Gigerenzer & Todd), counterfactual (what-if / falsification),
pragmatic (real-world context), intuitive (fast recognition, must be verified), metacognitive
(Flavell monitoring/regulation), creative (reframing).

Capping at **1-2 (max 3)** strategies is deliberate: Siegler's "overlapping waves" view is about
*choosing* among available strategies, not cycling through all of them; cycling all 13 was a
cost sink and degraded small-model compliance in the original prompt.

## Proportions (effort split)

10% understand - 10% plan - 55% solve - 15% verify - 10% answer

Rationale: most of the answer's value is created in the solve stage (where the actual computation
happens); verification is the highest-leverage addition for non-reasoning models per the
self-verification literature; understanding and planning should be enough to structure the work
without consuming the budget. Bias check and falsification are folded into [VERIFY].

## Guardrails

- no invented facts; ambiguity -> explicit assumption; multiple-choice -> letter + text
- "No filler; as short as the problem allows" (prevents verbosity reward-hacking)
- strict terminal line `FINAL ANSWER: <answer only>` (makes grading deterministic)
- "If stuck, return to [PLAN]; do not guess" (planner replan, bound to 3 strategies)

## What was removed from the original ("MULTI REASONING PROMPT")

- "iterate until the list is exhausted" (all 13 strategies) -> cap 1-3
- vague "emulate human reasoning / dynamic flexible thought process" -> concrete Polya stages
- "keep each stage < 3 sentences, do not overthink" contradiction -> per-step sentence cap only
- typos, "As an AI language model", missing verification and answer contract -> fixed

## v5 / v6 — theory kept, format shrunk (after empirical RCCAs)

What the experiments (pilot v3, v4.1 screen, v5/v6.1 screens, trace audit) showed:
- mandatory stage output (v3.0/v4.1) = 2.2× tokens, lower accuracy, 92 % "Route confirmed" — ritual, not judgement.
- adding more toolkit instructions in v6.1 also did not improve v5 (diverse55 38/55 vs 40/55 cap-safe, more tokens).
- the cited research is **theoretical motivation, not proof** that this prompt teaches human-like reasoning; current eval scores answer correctness, not process quality.
- keep the theory as a **cognitive policy**, not as required output labels; test a single short trigger at a time.

| theory | where it lives in v6 (`msrf-v6.md`) |
|---|---|
| Pólya: understand → plan → carry out → look back | Step 0 read the question; trigger → candidates/plan; solve; "verify once" |
| System-1/System-2 adaptive effort (Kahneman; compute-optimal reasoning) | default = quick direct answer; *trigger* (ambiguity, multi-step, stuck) → deliberate search |
| Siegler strategy choice (overlapping waves) | "2-3 candidate approaches, pick the most promising, switch if it clearly fails" |
| Strategy bank (deductive, inductive, abductive, analogical, causal, probabilistic, heuristic, counterfactual...) | vocabulary the model may use for candidates (not forced to name all) |
| Metacognition (Flavell): monitoring + regulation | "if it clearly fails, switch", "never repeat a step you already did", stop when checked |
| Self-verification / falsification (Weng et al.; Popper) | "re-read the question literally, recount any list, check units/constraints" |
| CoT (Wei et al.) | brief work shown when needed — no filler |
| calibration + evidence-based answer commitment | FINAL ANSWER line; "never invent numbers; if missing say so" |

Drop list (from v3.0): mandatory `[FRAME]/[ROUTE]/[REOPEN]` labels, probing/switch tags, percentages
of effort, 1-3 strategy caps — they were format, not reasoning.
Keep list: route choice, verification once, stop rule, budget, one-line `FINAL ANSWER:` contract.
