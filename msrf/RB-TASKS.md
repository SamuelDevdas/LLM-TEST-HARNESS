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
| 8 | P2 | Phase 3: author unseen executable-key cases across domains; dev/calibration/sealed split | RB3 | ACTIVE — engine + trivial (24/24 ceiling) and hardened dev families (14/24 = 58.3% headroom) validated |
| 9 | P2 | Phase 3: build ≥120 sealed items at hardened difficulty across 8 domains; freeze; run plain vs root-only confirmation | RB3 | NEXT |
| 10 | P3 | Phase 4: prompt-free SFT on disjoint verified examples, then RL if justified | RB4 | BLOCKED on RB3 |
| 10b | P3 | Evaluate older coding-agent skill-enforced session traces as a separate SFT/behaviour corpus (redaction, provenance, repo/time split, executable grounding where possible; never mix with sealed eval) | RB4 | OPEN, gated |
| 11 | continuous | Improve experimentation skills with each iteration (record reusable lessons) | all | ACTIVE (review-bench skill updated with local-run lessons)
