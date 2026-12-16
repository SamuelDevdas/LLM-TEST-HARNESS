# AGENTS.md — MSRF project rules (always loaded)

Scope: `msrf/` (Multi-Strategy Reasoning Framework). Read `msrf/LEARN.md` (plain-language state)
and `msrf/RCCA-GRPO.md` (latest root-cause analysis) before changing anything.

## Non-negotiables (these failure classes already happened)

1. **Regrade, never trust cached correctness.** Stored `rows[].correct` can be stale (a base
   answer `No` for expected `Yes` was once marked true). Compute every metric with
   `msrf/eval/stats.py --dataset <dataset.json> ...` (regrades raw `out` with current
   `msrf/rl/rewards.py`). Any new result row must keep raw `out`, `expected`, `expected_type`.
2. **Train/serve contract is identical text.** Eval and RL must render the same chat template
   with `enable_thinking=False`. Unsloth GRPO passes a plain-string prompt through *as-is*, so
   GRPO pre-renders `tokenizer.apply_chat_template(...)` (see `_chatfmt` in `msrf/rl/grpo_mlx.py`).
   Before any GPU run: `python3 msrf/eval/contract_check.py` must print `CONTRACT OK`.
3. **One variable at a time, named hypothesis.** A run that uses the baseline prompt on the base
   checkpoint tests baseline RL only — never call it a test of MSRF. Record prompt, checkpoint,
   dataset, grader, decoding and cap in `msrf/EXPERIMENTS.md`.
4. **Traces must show judgement, not ritual.** `python3 msrf/datagen/audit_traces.py
   msrf/datagen/data/train-v41.jsonl --min-switch 0.15` — the v4.1 set has 8 % `[Switching to`
   vs 92 % `[Route confirmed`. Traces with mandatory stages but no real route choices are not
   method training data.
5. **Calibration ignores capped samples.** `finish_reason=length` means "no answer in budget",
   not wrong; exclude it. K=2 is only a screen; use `msrf/rl/calib_pool.py`. Never report a
   pass-rate band computed with capped samples.
6. **Reward signals must be earnable and measured in the target unit.** Length penalty is per
   1k **tokens** (`MSRF_LEN_PEN`), not characters; log correctness, length, capped count,
   reward mean/std separately in `OUT.rewards.json`. Structure bonuses are off unless the policy
   can actually emit the markers.
7. **Screening vs claiming.** val-24 (≥ 20 items) is directional only; report Wilson CI and
   paired exact McNemar (`stats.py --compare`). Confirm claims on ≥ 120 fresh items with a
   sealed dataset. Do not stop a run early to cherry-pick; do stop when the remaining items
   cannot change the decision.
8. **Every experiment is recorded.** Update `msrf/LEARN.md` and `msrf/EXPERIMENTS.md` with the
   raw numbers (accuracy, flips, tokens, time, cap hits), then commit and tag
   (`msrf-gateN`/`msrf-gateN.M`). Never `git add` the pre-existing `promptfooconfig.yaml` edit.

## Gates before spending GPU

```bash
python3 msrf/eval/lint_eval.py
node msrf/eval/preflight.mjs
python3 msrf/eval/contract_check.py
/tmp/pi/msrf-train-venv/bin/python -m unittest discover -s msrf/tests -p 'test_*.py'
python3 msrf/datagen/audit_traces.py msrf/datagen/data/train-v41.jsonl --min-switch 0.15
```

## Environment (MacBook Pro M4 Max, 128 GB)

- Metal is blocked in the bash sandbox. Run any MLX training/eval via the **process tool** with
  `HF_HOME=/tmp/pi/hf-cache HF_HUB_CACHE=/tmp/pi/hf-cache/hub`.
- One GPU job at a time; poll logs and report step/loss/reward/ETA periodically.
- oMLX server: `http://127.0.0.1:8000`, Bearer key = `~/.omlx/settings.json` → `auth.api_key`;
  admin API is POST `/admin/api/models/<id>/unload|load`. Qwen3.5-4B has `enable_thinking:false`
  in `~/.omlx/model_settings.json`.
- Working data dir: `/tmp/pi/msrf-build/` (adapter `grpo-band-fixed`, eval files `evalr-*.json`,
  `grpo-band-fixed.rewards.json`). Repo data: `msrf/datagen/data/train-v41.jsonl`,
  `grader-v41.jsonl`, `msrf/rl/rl-pool-band.jsonl`.

## Known negative results (do not repeat)

- Teacher traces + SFT (v3 and v4.1) = parity with base (21/24); no token/time win.
- Corrected GRPO from base (32 steps) = 20/24 vs base 21/24 strict (1 loss, 0 gains), +20 % tokens.
- v4.1 method prompt at inference: interim 15 vs base 17 on shared val-24 items, ~2× tokens/time.
- The 16-step GRPO run's 13.3 % reward is invalid evidence (chat template was skipped).

## Open next decision

A **selective, short** method prompt (no mandatory stages; stop rule; expand only on ambiguity or
stuck route) tested val-24 temp 0 thinking off vs base — one variable, one comparison.
