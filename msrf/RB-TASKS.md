# Review Bench prioritised task list

Statuses: DONE · ACTIVE · NEXT · BLOCKED · OPEN

| # | Priority | Task | Gate | Status |
|---|---|---|---|---|
| 1 | P0 | Verify installed model IDs and oMLX server state | RB1 | DONE (3 IDs verified; ThinkingCap loaded, 0.8.8/Splash 1.9.1) |
| 2 | P0 | Run 4 matched rounds × both arms for the three installed models with per-call metrics, starting with small Qwen (ThinkingCap) | RB1 | DONE (ThinkingCap 55/50 exact; Swift incomplete cap; NemoChonk plain 60/60, guided 59/60) |
| 3 | P0 | Build visual RB1 report (scores, per-round stability, probes, contradictions, latency/tokens, uncertainty) | RB1 | DONE (`msrf/reports/rb1-all-models.html`) |
| 4 | P1 | Compile RB1 results into research note + ledger; update deficiency register | RB1 | DONE |
| 5 | P1 | RB2 blind explanation-quality rubric; C569/C835 regression checks; separate explanation grade from accuracy (small Qwen primary) | RB2 | DONE mechanical+sample (`msrf/RB2-REPORT.md`, blinded rows ready) |
| 6 | P1 | Phase 2: classify every miss; test automatic skill discovery vs explicit guide (small Qwen) | RB2/Phase2 | DONE (0/4 skill reads; advertised-only ≈ plain; see PHASE2-ABLATION.md) |
| 7 | P1 | Phase 2: controlled ablations of guide components (dev / root-cause / blindspot-audit) on small Qwen; scale only if proven | Phase2 | DONE (root-cause best secondary signal, none beats plain exact) |
| 8 | P2 | Phase 3: executable-oracle corpus + splits | RB3 | DONE — 40 sealed families / 120 rows frozen (hash 55e3b79f…) |
| 9 | P2 | Phase 3: run plain vs root-only confirmation | RB3 | DONE — **GATE FAILED** (plain 112/120 vs root 57/120, p<.0001) |
| 10 | P2 | External prompt-rule check (v4 bundle) | Phase2 | DONE — CRUXEval hard slice +9.96 pp p=.0117, sham passed; no sealed v2 yet |
| 11 | P2 | Fine-tune prompt-free proof on held-out oracle data | RB4-alt | **DONE** — Qwen3.5-4B QLoRA: 3 seeds 72–78/240 vs base 57/240, p<.05 each, sham 1.25%; report `msrf/reports/qwen35-4b-qlora-cruxeval.html` |
| 12 | P2 | Generalise beyond CRUXEval: fresh non-public executable task family + sealed set | RB4-alt | DONE — **NEGATIVE** clean SynExec v3 (global-disjoint balanced; base 65/240 vs 75/73/72, p=.229/.302/.401, sham 0/240; audit flagged BASE_OUT_OF_RANGE; REJECT; stop synthetic code-execution variants) |
| 12b | P0 | **PatchReview pilot** — executable code-review task (private authored functions, exact finite-domain oracle) | RB4-real | ACTIVE — v2 binary 81.6%; v3 binary 88.4% (preflight STOP); v4 binary 78.5% (preflight STOP); v4 witness fixed prompt graded 53.8% (exact 35.4%, verdict 72.3%, witness 3/35). Prompt checklists hurt (37.7%/25.4%); witness-SFT seed0 negative (graded 50.8%, witness 0/35; overfit format). Next: real-repo multi-file patches or enriched executable-rollout SFT; no claim |
| 13 | P3 | Review-Bench/RL training after new confirmed prompt or transfer test | RB4 | BLOCKED — RB3 Review-Bench gate failed |
| 10b | P3 | Evaluate older coding-agent skill-enforced session traces as a separate SFT/behaviour corpus (redaction, provenance, repo/time split, executable grounding where possible; never mix with sealed eval) | RB4 | OPEN, gated |
| 11 | continuous | Improve experimentation skills with each iteration (record reusable lessons) | all | ACTIVE (review-bench skill updated with local-run lessons)
