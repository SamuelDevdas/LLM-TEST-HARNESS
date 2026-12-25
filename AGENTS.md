# AGENTS.md — MSRF (always loaded)

Read `msrf/LEARN.md` (state, jargon) + `msrf/HYPOTHESIS-STATUS.md` (evidence verdict) + `msrf/RCCA-THESIS.md` (thesis validity) + `msrf/RCCA-FAILURES.md` (error taxonomy) + `msrf/DEFICIENCIES.md` (open deficiency register) before changing anything.
Speed matters, but only on experiments that can still change the decision.

## Default entry point: the pipeline (gates are automatic)
`python msrf/pipeline.py doctor` · `… calib --src … --out … --template msrf/prompts/msrf-v5.md` ·
`… eval --set … --tag … --template … [--compare-with evalr-….json]` ·
`… grpo --grader pool-band.jsonl --out adapter --template … --eval-set … --baseline … --hypothesis … --criterion …` · `… grpo-plan`.
It runs a batch of gates then the batched/fast path, then stats + review sheet — use it instead of ad-hoc scripts.

## Hard gates (before any GPU run; all must pass)
```bash
python3 msrf/eval/lint_eval.py
node msrf/eval/preflight.mjs
python3 msrf/eval/contract_check.py          # must print CONTRACT OK
/tmp/pi/msrf-train-venv/bin/python -m unittest discover -s msrf/tests -p 'test_*.py'
python3 msrf/datagen/audit_traces.py msrf/datagen/data/train-v41.jsonl --min-switch 0.15
```

## Rules learned the hard way (each = a real past failure)
1. **Regrade raw outputs, never trust cached `correct`.** Use `msrf/eval/stats.py --dataset <ds.json>` (re-runs current `rewards.py`). A base answer `No` (expected `Yes`) was once stored `correct:true`. Keep `out`, `expected`, `expected_type`, `out_tokens`, `capped` in every result row; capped + no explicit final/boxed answer = no-answer (never award via fallback-last-number).
2. **Train/serve contract = identical text.** Eval and RL render the same chat template with `enable_thinking=False`. Unsloth GRPO passes plain-string prompts *as-is* → pre-render via `apply_chat_template` (`_chatfmt` in `grpo_mlx.py`). The 16-step GRPO 13.3 % run was invalid: template skipped.
3. **One variable per run; name the hypothesis.** Baseline prompt on the base checkpoint = baseline RL, never a test of MSRF. Record prompt/checkpoint/dataset/grader/decoding/cap in `msrf/EXPERIMENTS.md`.
4. **Traces must show judgement, not ritual.** v4.1: 8 % `[Switching to` vs 92 % `[Route confirmed`. Gate: `audit_traces.py --min-switch 0.15`.
5. **Calibration ignores capped samples.** `finish_reason=length` = no answer in budget. K=2 is only a screen; use `msrf/rl/calib_batch.py` with the *same engine/sampler/template/cap* as GRPO; HTTP `calib_pool.py` is legacy/serial.
6. **Rewards earnable + target unit.** Length penalty per 1k **tokens** (`MSRF_LEN_PEN`), not chars; log correctness/length/capped/reward mean-std in `OUT.rewards.json`; structure bonuses off unless the policy can emit the markers.
7. **Screen ≠ claim.** val-24 (≥20) directional only: report Wilson CI + paired exact McNemar (`stats.py --compare`). Claims need ≥120 fresh sealed items. Don't stop early to cherry-pick; do stop when remaining items can't change the decision. Never call calibration-selected/reused prompts an untouched confirmation set.
8. **Record every experiment.** Update `msrf/LEARN.md` + `msrf/EXPERIMENTS.md` with raw numbers, commit, tag `msrf-gateN[.M]`. Never `git add promptfooconfig.yaml` (pre-existing edit).
9. **Prompt lesson.** Mandatory stage rituals hurt: v3 pilot C 84.4 vs A 94.8; v4.1 prompt 19/24 vs base 21/24 at 2.2× tokens/time. Use a short **selective** prompt (stop rule; expand only on ambiguity/stuck route), tested as one variable (val-24, temp 0, thinking off).
10. **No scaling (data flywheel / long RL) before a clean aligned test shows a gain.** Also: don't parse rewards from truncated stdout — use the JSON dumps.
11. **Every A/B or fine-tune comparison gets a review sheet (each run).** MSRF/math pair: `python msrf/reports/make_review.py --a <A.json> --b <B.json> --dataset <ds.json> --out msrf/reports/<name>.html`. Fine-tune/multi-run: `python msrf/finetune/make_ft_review.py --results msrf/finetune/results --out msrf/reports/<name>.html` (hypothesis, recipe, Wilson CI + paired McNemar, seed/sham controls, per-type breakdown, filtered win/loss prompt+answer diffs). Commit it. The human must be able to judge from one screen; follow the shared `experiment-review` skill for the full loop.

12. **Deficiency register.** Every RCCA finding gets an ID + status in `msrf/DEFICIENCIES.md` (open/partial/fixed) — review the register at each gate so open items are not lost.
13. **Proceed when the gates are in place.** After a full RCCA round + fixes, the next step is the next empirical test, not another analysis round. Run a new RCCA only if a new failure class appears (zero-variance rewards, capped > 30 %, contract fail, stale metrics). Pre-register the criterion, then act.
14. **A/B validity is machine-checked.** Use `pipeline.py eval` / `stats.py`; compare manifests. Runner (serial vs batch), model, chat template, thinking mode, sampler, cap, dataset and grader must match; only the declared independent variable may differ. Do not use `--allow-legacy` for claims.
15. **Calibration matches the trainer.** Same model, chat template, local engine, sampler (temp/top-p/top-k), cap and thinking mode as GRPO; K=2 only screens. Confirm boundaries at K=4–8. Calibrate on train candidates only, never confirmation data.
16. **No circling.** Before any new run check `msrf/BRANCH-DECISIONS.md`; a CLOSED branch gets no new variant without an explicit reopen (new variable/real data/new intervention/stronger model). Max 2 development iterations per synthetic/authored family, 30-item strongest-baseline/ceiling gate before train/splits, exposed sealed sets retired; repeat-generator/prompt/tiny-SFT loops are circles and must be refused.

## Environment (MacBook Pro M4 Max, 128 GB)
- **Use the 128 GB RAM.** Don't starve the GPU with one serial stream: raise `per_device_train_batch_size`, `num_generations` (e.g. 8→16–32), `max_seq_length`, run several model replicas/vLLM-style parallel sampling, or `batch_generate` for eval/calibration sweeps. Benchmark a small fixed workload first (throughput, not a guess), then scale. One GPU job at a time.
- **Auto-size params from available VRAM.** Estimate the peak from the actual budget before a run: `python msrf/rl/mem_plan.py --model-gib 9 --seq 2048` prints recommended `batch × seq × num_gen` for the free unified memory (keep peak ≤ ~70 %). Record chosen batch/seq/gen and measured peak in the manifest; if peak is far below budget, scale up on the next run. Prefer more generations over longer sequences.
- Metal blocked in bash → MLX train/eval only via the **process tool**, `HF_HOME=/tmp/pi/hf-cache HF_HUB_CACHE=/tmp/pi/hf-cache/hub`. One GPU job at a time; poll and report step/loss/reward/ETA.
- oMLX `http://127.0.0.1:8000`; bearer = `~/.omlx/settings.json` auth.api_key; admin POST `/admin/api/models/<id>/unload|load`; Qwen3.5-4B `enable_thinking:false`.
- Calibration: use `msrf/rl/calib_batch.py` (batched, ~4× faster) — the HTTP `calib_pool.py` is serial and takes ~28 min for 260×2.
- Work dir `/tmp/pi/msrf-build/`; repo data `msrf/datagen/data/{train-v41,grader-v41}.jsonl`, `msrf/rl/rl-pool-band.jsonl`.
- Fast fine-tune env: `/tmp/pi/qwen-ft-venv` (mlx-lm 0.32.2), Qwen3.5-4B MLX 4-bit at `/tmp/pi/qwen35-4b`; 4B QLoRA ~147 s/200 iters, 4 GB RSS, 31 MB adapter (see `msrf/FINETUNE-4B-E2E.md`). Qwen3.8-27B-4bit + DFlash2 draft installed under `~/.omlx/models` with Splash enabled.

## Known negative results (do not repeat)
- SFT v3/v4.1 = base parity (21/24), no token/time win.
- Corrected GRPO from base (32 st) = 20/24 vs 21/24 (1 loss / 0 gains, p=1.0), +20 % tokens.
- v4.1 prompt at inference = 19/24 vs 21/24 (p=0.625), 2.2× tokens/time.
- v5 selective prompt on val-24 = 19/24 vs 21/24 (p=0.625) — but val-24 is at ceiling (base 87.5 %).
- On legacy val-hard40 serial, cap-safe v5=30/40 vs base=25/40; on **matched batch**, v5=31/40 vs A_baseline=26/40 (7 wins/2 losses, p=.180; 5 capped each) — direction positive, not significant. Sheet: `msrf/reports/hard40-baseline-v5-matched.html`.
- GRPO #2 cap-safe, matched: hard40 31/40 vs stock-v5 31/40 (1/1 flips, p=1.0); diverse55 38/55 vs 40/55 (1 GRPO-only / 3 stock-only, p=.625) → **no RL gain at this scale**.
- v6.1 matched: hard40 28/40 vs v5 31/40 (p=.453); diverse55 38/55 vs v5 40/55 (p=.727), more tokens → no gain.
- val-diverse55 cap-safe: v5 40/55 vs 38/55, p=.791. Pooled hard40+diverse55 cap-safe n=95: 70 vs 63, 15 wins/8 losses, p=.210 — **not confirmed**.
- 16-step 13.3 % GRPO run invalid (chat template skipped).

## Open next decision (MSRF v5 — historical)
Matched hard40 matrix is done: v5 31/40 vs A 26/40 (p=.180), v6.1 28/40 (p=.453 vs v5), GRPO-v5d 31/40 (p=1.0 vs v5). v5/v6.1 screens remain development evidence. Original system-role and genuinely non-reasoning-model claims are untested. This section is scoped to the MSRF math task; see the latest state below for Review Bench/CRUXEval/fine-tuning.

## Latest state (24 Dec 2026) — Review Bench / CRUXEval / QLoRA

**North star (read first when drifting):** `msrf/NORTH-STAR.md` — target is real-repo executable code review, not synthetic micro-task variants. Branch status: `msrf/BRANCH-DECISIONS.md`.
- **Review Bench:** RB1/RB2 complete (`msrf/REVIEW-BENCH-RESEARCH.md`, `msrf/RB-LEDGER.md`); root-only guide failed sealed v1 (57/120 vs plain 112/120, p<.0001); prompt-rule v4 won external CRUXEval hard slice (+9.96 pp, p=.0117, sham passed) but no fresh sealed v2 yet; prompt stacking plateaued (`msrf/CONSTRAINT-PROMPT-PLAYBOOK.md`).
- **Fine-tuning proved on held-out CRUXEval:** Qwen3.5-4B-MLX-4bit QLoRA (+7.5 pp, 3 seeds 72–78/240 vs base 57/240, each p<.05; 200 iters, 147 s, 4 GB; sham wrong-target 1.25%). Report `msrf/reports/qwen35-4b-qlora-cruxeval.html`, docs `msrf/FINETUNE-4B-E2E.md`.
- **Read first (simple visual story):** `msrf/reports/research-story.html` (plain-language TL;DR, 5-step story, hypothesis evolution, proof bars, collapsed full timeline/benchmark details).
- **Branch status (see `msrf/BRANCH-DECISIONS.md`):** CRUXEval QLoRA = task-specific positive only; prompt-guide route CLOSED; SynExec synthetic CLOSED negative; authored PatchReview CLOSED as confirmatory route (testbed only; prompt/SFT screens negative).
- **Real-repo clean QLoRA — final fresh confirmation PASSED (claim-ready internal, 25 Dec 2026):** corrected clean 65-task suite (fresh 7 real functions, hidden probes; PASS-label audit passes on all clean suites) — base 4B 34/65 (52.3%, FA 31/41=75.6%) → clean QLoRA seeds 60/59/62 (92.3/90.8/95.4%), all p<.05 (6.2e-6/4.2e-7/7.5e-9), mean false approvals 7.3%; sham 34/65 (41.5%, FA 48/48); matches strong local ThinkingCap 61/65 (93.8%, FA 9.8%). Review sheet `msrf/reports/real-repo-final-confirmation.html`; plain wow sheet `msrf/reports/real-world-wow-cases-plain.html`; docs `msrf/REAL-REVIEW-PILOT.md`, `msrf/REAL-WORLD-USE-CASES.md`. **External/public claim is a human gate; 27B QLoRA screen running in background.** Review Bench RB4 stays blocked; use shared `experiment-review` skill.
