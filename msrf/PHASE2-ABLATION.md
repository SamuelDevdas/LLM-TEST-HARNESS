# Phase 2 — skill component ablations and discovery (ThinkingCap small Qwen)

Protocol: frozen Review Bench v1 cases/layout/oracle, same Pi runner settings as RB1
(tools/skills disabled, PI_OFFLINE=1, stdin /dev/null, Node 24, T=1.0, timeout 300 s).
Each ablation arm appends only the selected sanitised GUIDE component(s) to the packet;
the custom scorer is unit-tested bit-identical to `score.evaluate` on all 18 frozen
receipts (`ablate.py selftest`). Receipts: `output/review-bench/rb2-ablate-*` →
`msrf/review-bench/evidence/rb2/ablate/`.

## Component ablations (4 rounds each)

| Arm (guide components) | Complete rounds | Exact reviews | Per-round exact | Verdicts | Probes | Contradictions |
|---|---:|---:|---|---:|---:|---:|
| none / plain (RB1 reference) | 4/4 | **55/60 (91.7%)** | [15,14,11,15] | 59/60 | 350/360 | 2 |
| dev only | 4/4 | 42/60 (70.0%) | [11,13,5,13] | 59/60 | 340/360 | 3 |
| root-cause only | 4/4 | **55/60 (91.7%)** | [15,13,13,14] | 59/60 | **355/360** | **1** |
| blindspot-audit only | 3/4 (r0 incomplete) | 38/45 complete (84.4%) | [INCOMPLETE,13,11,14] | 56/60 | 266/270 | 3 |
| all three (RB1 guided reference) | 4/4 | 50/60 (83.3%) | [13,12,15,10] | 56/60 | 348/360 | 2 |

- **No component beat plain on exact reviews.** `root-cause` alone tied exact 55/60
  while improving probes (355 vs 350) and halving contradictions (1 vs 2).
- `dev` alone was the worst component (42/60, one 5/15 round with 3 contradictions);
  the full guide (all three) is also below plain and below root-only.
- `blind` alone failed format once (exit 65, incomplete) and had 3 contradictions.
- 4 rounds × 5 repeated families; per-round variance is ±4 items (plain 11–15). Treat
  these as directional screens only; no claim of a reliable component effect.

## Auto discovery vs explicit inline guidance (same 3 sanitised skill bodies)

| Arm | Mechanism | Tools | Exact | Verdicts | Probes | Contradictions | Skill reads |
|---|---|---|---:|---:|---:|---:|---:|
| plain | no guide, no skills | none | 55/60 | 59/60 | 350/360 | 2 | 0 |
| explicit guided | guide pasted in packet | none | 50/60 | 56/60 | 348/360 | 2 | n/a |
| tool-control | read tool, no skills | read | 28/30 complete cells (93.3%); 2 rounds incomplete | 26/30 complete cells | 178/180 | 1 (complete cells) | 0 |
| autodiscover | 3 skills advertised, read tool | read | **54/60 (90.0%)** | 56/60 | 352/360 | 3 | **0/4 rounds, 0 reads** |

Discovery result: **automatic discovery never activated the skills.** In all 4
`autodiscover` rounds the model made zero tool calls and read zero `SKILL.md` files; it
answered from the packet plus the skill *descriptions* only. Its exact score (54/60) is
indistinguishable from plain (55/60) and higher than explicit inline guidance (50/60) in
this small sample. `tool-control` had 2 formatting-incomplete rounds (r2 grouped rows on
one line → 12/15 covered; r3 used wrong field count → 6/15 covered), leaving 28/30 exact
on complete cells; its incomplete-rate shows the read-tool harness adds format variance.

Takeaways for Phase 2:
- The bottleneck is **skill selection/loading**, not just skill content: ThinkingCap
  ignores advertised skills even when a read tool is available.
- Explicit guide content does reach the model (E1/E2/E4 citation rates rise in RB2) but
  does not improve verdict/probe accuracy and can add contradictions.
- Root-cause alone is the only component with a positive secondary signal (probes,
  contradictions); test it on more rounds / models after RB3-style unseen cases.
- No claim of efficacy from 4 rounds of 5 repeated families; next valid step is RB3
  fresh executable-key cases with preregistered power.

Design notes:
- Skill bodies are byte-identical to the inline GUIDE components; only the presentation
  differs (discovery/advertisement vs explicit text).
- Pi only includes its `skills` system section when tools are enabled; `--no-tools`
  hides skills completely (verified: sections lacked `skills`). Therefore the meaningful
  contrast is `autodiscover` (3 skills + `read`) vs `tool-control` (`read`, no skills)
  so the harness change is controlled.
- Setup bugs found and fixed before the valid run: (1) with no `--skill` restriction Pi
  also discovered the whole `~/.agents/skills` palette; fixed with `--no-skills` plus
  `--skill <profile>/skills/<slug>` ×3 (verified advertised names = exactly dev,
  root-cause, pipeline-blindspot-audit); (2) a colon in an unquoted YAML description
  silently dropped root-cause; descriptions are now quoted. Earlier `advertised` /
  `autoload` runs are preserved as invalid setup attempts (autoload showed 0/4 skill
  reads even with the full real palette advertised).
- `autodiscover` also records every tool call/read path in `metrics-*.json`.
- Harness difference (`read` tool enabled) is explicit and must be reported as a new
  configuration, not pooled with RB1.
