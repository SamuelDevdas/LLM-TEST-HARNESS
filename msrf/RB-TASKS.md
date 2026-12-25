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
| 12b | P0 | **PatchReview synthetic authored functions** | RB4-real | **CLOSED as confirmatory route (testbed only)** — v2 binary 81.6%; v3 88.4% preflight STOP; v4 78.5% preflight STOP; witness fixed prompt graded 53.8% (exact 35.4%, verdict 72.3%, witness 3/35); checklists hurt (37.7%/25.4%); witness-SFT seed0 negative (50.8%, witness 0/35). Exceeded 2-iteration synthetic budget; no more authored-function variants/prompts/SFT |
| 12c | P0 | **Real-repo executable code-review benchmark (30-item pilot)** | RB4-real | **DONE (pilot go/no-go PASS)** — 10 real repo functions × 3 tasks (20 FAIL/10 PASS), hidden probe oracle; base 13/30 (43.3%, in band) false approvals 16/20=80%; ThinkingCap 24/30 (80.0%) false approvals 1/20=5%; majority 66.7%. See `msrf/REAL-REVIEW-PILOT.md` |
| 12c1 | P0 | Select 30 real-repo patches/functions with hidden tests or executable oracle; build task rows + freeze split | RB4-real | DONE — builder + frozen `results/real-review-pilot/` |
| 12c2 | P0 | Baseline gate: base Qwen3.5-4B + strongest available model + majority baseline; false-approval rate | RB4-real | DONE — base 43.3%/80% false approvals; ThinkingCap 80%/5%; majority 66.7% |
| 12c3 | P1 | One concise review-skill/checklist test on real pilot with fresh paired split + false-approval safety gate | RB4-real | **POSITIVE SCREEN** (exploratory): fresh 29 real funcs; base 15/29 (51.7%, FA 14/20=70%) → safety-skill 23/29 (79.3%, FA 1/20=5%; +27.6pp, 13W/5L, p=.096; PASS recall 4/9); ThinkingCap 24/29 (82.8%, FA 0/20). Strict format fixed by suffix. Not confirmed (n=29, same split both arms) |
| 12c3b | P1 | Fresh untouched function-disjoint confirmation (48 tasks, pre-registered; exact≥+8pp & p<.05; false approvals not higher) plain vs safety-skill | RB4-real | **DONE — FAILED primary criterion**: plain 28/48 (58.3%, FA 18/24=75%) vs skill 32/48 (66.7%, FA 2/24=8.3%); +8.4pp, 16W/12L, p=.572; ThinkingCap 36/48 (75%, FA 16.7%). Safety direction replicated; accuracy not; PASS recall 92→42%. Prompt-skill route closed |
| 12d | P1 | Real-repo clean QLoRA screen (after PASS-label retraction/fix) | RB4-real | **SCREEN PASS** — clean balanced QLoRA seed0 74/82 (90.2%) vs base 49/82 (59.8%): +30.5pp, 33W/8L, exact p=.00011; FAIL 48/48, PASS 26/34, false approvals 33/48→0/48; strict format 82/82 |
| 12e | P0 | Confirm clean QLoRA: seeds 1–2 + shuffled-target sham + fresh untouched function-disjoint sealed | RB4-real | **DONE — ALL PASS** — clean next82 seeds 74/74/75 (90.2/90.2/91.5%), sham 34/82 (41.5%, FA 48/48), strong 81/82 (98.8%). Final fresh 65: base 34/65 (52.3%, FA 75.6%) → seeds **60/59/62 (92.3/90.8/95.4%)**, all p<.05, mean **92.8% (+40.5pp)**, FA mean 7.3%, strict 65/65. Claim-ready internal result |
| 12f | P2 | Strong/frontier baseline on final fresh 65 + review-sheet/artifacts commit | RB4-real | **DONE** — ThinkingCap 35B 61/65 (93.8%, FA 9.8%, PASS 24/24, FAIL 37/41); clean 4B QLoRA mean 92.8% / FA 7.3% statistically indistinguishable, safer; review sheet committed |
| 12g | P2 | 27B QLoRA screen on clean real-repo balanced data (same fresh 65) | RB4-real | **SCREEN PASS** — 27B QLoRA 63/65 (96.9%), FAIL 39/41, PASS 24/24, false approvals 2/41 (4.9%); beats 4B 92.8% and strong 35B 93.8% |
| 12h | P2 | Fresh function-disjoint 27B QLoRA confirmation | RB4-real | **DONE — NEGATIVE (ceiling)**: 39 fresh tasks (4 unused funcs, audit 0 problems): 27B base 38/39 (97.4%, FA 0) = 27B QLoRA 38/39 (97.4%, FA 0), p=1.0 → 27B claim route closed; 4B claim-ready remains |
| 12c4 | P1 | Oracle-labelled QLoRA 4B on real-repo patches (function/repo-disjoint 500/60/240); 3 seeds + sham; compare frontier/strong baseline | RB4-real | gated after 12c3 signal; no training before real pilot clears |
| 13 | P3 | Review-Bench/RL training after new confirmed prompt or transfer test | RB4 | BLOCKED — RB3 Review-Bench gate failed |
| 10b | P3 | Evaluate older coding-agent skill-enforced session traces as a separate SFT/behaviour corpus (redaction, provenance, repo/time split, executable grounding where possible; never mix with sealed eval) | RB4 | OPEN, gated |
| 11 | continuous | Improve experimentation skills with each iteration (record reusable lessons) | all | ACTIVE (review-bench skill updated with local-run lessons)
