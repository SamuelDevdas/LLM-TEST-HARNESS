# Experimentation skill improvements (living log)

Reusable lessons extracted during the Review Bench research; folded into the shared
skills after they were verified in a run.

| # | Iteration | Lesson | Skill / file updated |
|---|---|---|---|
| S1 | RB1 setup | Local Review Bench runs inside the sandbox hang at Pi startup (0% CPU, no request): root cause was Pi waiting on non-TTY inherited stdin; `PI_OFFLINE=1` additionally avoids sandbox-blocked `pi.dev` startup calls. Fix: detach stdin to `/dev/null` and set `PI_OFFLINE=1` in the runner; record both in run config. Never change model/inference settings to work around it. | `msrf/review-bench/run_with_metrics.py`; `/Users/samue/.agents/skills/review-bench/SKILL.md` updated (Local Pi run lessons) |
| S1b | Env fix | context-mode hook fails under Node 22.16.0 (`NODE_TOO_OLD`), blocking the bash tool. NVM default switched to installed v24.15.0 (backup `~/.nvm/alias/default.bak-20261222`); spawned Pi runners prepend that bin dir. Current agent session keeps its Node 22 until restarted. | nvm alias default; runner PATH |
| S2 | RB1 instrumentation | Frozen receipts carry seconds and text only. Wrap `collect.record` + `bench.pi_run` unchanged and snapshot oMLX `/admin/api/stats` + `/health` before/after each call for tokens, cache, throughput, memory; keep a `run-config.json` with model settings/engine/env. | `review-bench/SKILL.md` + `msrf/review-bench/run_with_metrics.py` |
| S3 | RB1 provenance | Preserve the original paired smoke test untouched; run fresh rounds in a new output dir; one GPU model at a time with an administrative unload/load helper. | `review-bench/SKILL.md` + `msrf/review-bench/omlx_model.py` |
| S4 | Phase 2 ablation design | For guide-component ablations, reuse frozen cases/layout/key and only substitute the guide section; unit-test the custom scorer against all frozen receipts so scoring equivalence is provable before running GPU calls. | `msrf/review-bench/ablate.py` (selftest + run mode) |
| S5 | RB1 ThinkingCap result | Fresh 4-round result (plain 55/60 vs guided 50/60) contradicts the saved single smoke pair (11/15 vs 15/15): 5 repeated families produce large run-to-run variance; never promote a single paired round, report per-round ranges. | `review-bench/SKILL.md`; `msrf/RB1-THINKINGCAP.md` |
| S6 | Session mining | Historical dev-skill usage is detectable via `skill_read` (SKILL.md loaded) + test/commit signals; the literal `Dev gates active:` receipt is rare (1/84), so don't gate mining on it. Exclude guardian/subagent traffic and split mega-sessions. | `msrf/review-bench/mine_sessions.py`; `SESSION-MINING.md` |
