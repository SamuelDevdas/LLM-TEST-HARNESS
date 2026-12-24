# MSRF deficiency register (do not lose track)

Every RCCA finding gets an ID, evidence, a status, and a systemic fix.
Status: **FIXED** (guard/test exists) · **PARTIAL** · **OPEN** (tracked for later).
Review this register at every gate.

## Measurement and pipeline

| ID | Deficiency | Evidence | Systemic fix | Status |
|---|---|---|---|---|
| D01 | GRPO plain-string prompts skipped the chat template | 13.3% feasibility run was not train/eval aligned | Pre-render via `_chatfmt`; `contract_check.py` | FIXED |
| D02 | Cached `correct` was stale | base answered `No` for expected `Yes`, saved as true | Regrade raw outputs with current `rewards.py`; stats unit test | FIXED |
| D03 | Calibration used K=2 and capped samples | K=2 is noisy; 43/102 capped in an earlier pool | Exclude capped; K=2 is only screen; repeat boundaries K=4–8 | PARTIAL |
| D04 | Length reward used characters, not target unit | old GRPO length reward was char-based | `completion_ids` token count; log tokens/caps/reward separately | FIXED |
| D05 | Structure bonus was not earnable | base never emitted required markers | Bonus off unless smoke proves it is earnable | FIXED |
| D06 | Reward rows parsed from truncated stdout | output width truncated completion/reward data | Per-step `OUT.rewards.json` | FIXED |
| D07 | Capped traces could get lucky fallback credit | unfinished trace ended in expected number/letter | Store cap status; a capped row without explicit `FINAL ANSWER:` or `\\boxed{...}` is scored no-answer; show cap rate | FIXED (new scorer; old reports need regeneration) |
| D08 | Eval was serial and slow | ~25s/item | `eval_batch.py` continuous batching (~4× on this workload) | FIXED |
| D09 | Review summary showed `?` for tokens/time | result summary omitted fields | Review generator computes means from rows | FIXED |
| D10 | 128 GB unified memory was under-used | GRPO peak once 19 GB | `mem_plan.py`; benchmark/scale batches, keep peak under ~70% | PARTIAL (helper is empirical estimate) |
| D11 | No low-cognitive-load eval review | humans read raw JSON/traces | `make_review.py`, charts, filters, trace diff | FIXED |
| D12 | Lint false-positive on `make_sampler(temp=)`; old adapter used `temp=` | lint failure | Lint ignores sampler construction; adapter uses `sampler=` | FIXED |
| D22 | Calibration template differed from GRPO v5 prompt | initial calibration used A_baseline | Use same full prompt text/role as training; template SHA in manifest | FIXED (procedure) |
| D23 | HTTP calibration was too slow | ~3s/request, 520 requests >25 min | Use in-process continuous batching `calib_batch.py` | FIXED (use fast path) |
| D24 | Calibration default cap (1024) was too small for v5 | 227/520 samples capped; 94 pass rates became None | Separate config profiles: full `max_tokens=16384`, screen `screen_max_tokens=3072`; batch calibration exits if cap rate >20% | FIXED |
| D25 | GRPO cap differed from calibration/eval cap | 2048 completion vs 3072 screen; 11/16 rollouts capped at step 2 | Assert completion cap matches screen cap and seq≥completion; persist manifest; cap guard first 6 steps | FIXED (guard; run v5d used corrected cap) |
| D26 | A/B tests mixed serial and batched inference | Same v5/model/hard40 produced only 4/40 identical outputs; 3 answer flips (cap-safe 30 serial vs 31 batch) | Run manifest records runner/model/prompt/role/template/sampler/cap/data/grader; stats/review refuse mismatched pairs; matched hard40 matrix completed | FIXED (gate + matched rerun) |
| D27 | Calibration-selected screens were called “fresh confirmation” | hard40/diverse55 were selected from base calibration responses and reused for prompt tuning | Label them development screens; reserve ≥120 items before calibration/tuning for confirmation | OPEN |
| D28 | Calibration sampler/engine differed from GRPO | old calibration mixed oMLX top_k=20 and local MLX retries; GRPO uses Unsloth local sampler | `calib_batch.py` now exposes temp/top-p/top-k and manifest; future calibration must match GRPO exactly; old 11-prompt band is approximate | PARTIAL |
| D32 | Partial eval resume keyed only on dataset | changed prompt/model/cap could reuse rows | Resume only when run-manifest hash matches; otherwise discard partial rows | FIXED (new runners) |
| D33 | Capped wrong answer could be accepted by `fallback_last_number`/letter | one capped v5-hard40 apparent success was a fallback parse | Cap-safe scoring only accepts explicit final/boxed answer on capped rows; cap count shown separately | FIXED (new stats/review) |

## Thesis, prompt and training

| ID | Deficiency | Evidence | Systemic fix / next test | Status |
|---|---|---|---|---|
| D13 | v5 had no explicit answer budget | long math traces hit 3072 cap without final | v5.1 budget line is written; screen as a single variable (soft instruction is not hard decoding limit) | OPEN |
| D14 | “Check once” was too vague | tautological checks / no correction | v5.1 says reread literally, check units/constraints | OPEN (screen) |
| D15 | List/count omissions | BBH sorted-list output omitted “glance” | v5.1 explicitly recounts produced lists | OPEN (screen) |
| D16 | v4.1 traces encoded ritual, not adaptation | 21/263 switched; 242/263 confirmed route | Trace audit gate; generate selective traces only after v5 prompt is confirmed | OPEN |
| D17 | SFT transfer was not isolated (MSRF v5) | SFT-v4.1 = parity on ceiling val-24; no v5 traces or hard eval | Treat MSRF v5 SFT as untested. Separate task: 4B QLoRA prompt-free transfer is proved on held-out CRUXEval (`msrf/FINETUNE-4B-E2E.md`) — does not test v5 | OPEN (MSRF v5 only) |
| D18 | Mandatory v4.1 prompt hurt | 19/24 vs strict base 21/24; ~2.2× tokens | Retire ritual format; v5 is shorter and selective | FIXED (replaced, negative recorded) |
| D19 | v5 effect is weak and selected | cap-safe hard40 30/40 vs 25/40 (7/2, p=.180); diverse55 40/55 vs 38/55 (8/6, p=.791); pooled 70/95 vs 63/95 (15/8, p=.210) | Need untouched ≥120-item confirmation; do not claim v5 works yet | OPEN |
| D20 | Subjective BBH labels can be ambiguous | puns/plausibility/pronoun items have defensible alternate reasoning | Human-adjudicate / quarantine ambiguous labels before claims | OPEN |
| D21 | val-24 ceiling hid prompt differences | base 21/24 = 87.5% | Report headroom; use hard screens for development, untouched hard set for confirmation | PARTIAL (hard screens still calibration-exposed) |
| D29 | “Non-reasoning 4B” target is not established | Qwen3.5-4B is hybrid; `enable_thinking=False` only disables explicit think channel | Narrow claim to Qwen hybrid, or separately test a documented non-reasoning model | OPEN |
| D30 | Original claim says *system prompt*; v5/v6.1 evaluated as user-message wrappers | role not held constant across prompt lineage; v3 system role was negative | Matched v5 system-vs-user ablation, recorded in manifest | OPEN |
| D31 | “Human / lateral / higher-dimensional reasoning” is not measured | verifier grades final answer only; stage markers are not process quality | Define tasks requiring re-representation/analogy/counterexample + blind rubric; separate process and answer outcomes | OPEN |
| D34 | SFT-v4.1 parity was overgeneralised to the method | wrong trace style + ceiling set; v5 traces never distilled | Do not infer v5-SFT result from v4.1; test only after prompt confirmation. CRUXEval QLoRA proof is a different task/report | OPEN |
| D35 | GRPO-v5d is too small to establish RL efficacy | 11 unique prompts, 16 steps × 8; 84/128 rollout correctness, 14 capped, no reward trend | Call it feasibility; scale only after clean prompt/holdout result and with >100 trainer-calibrated prompts | OPEN |
| D36 | Research citations were treated as evidence of prompt efficacy | Pólya/CoT/metacognition motivate components but do not guarantee prompting works | Literature is rationale, not proof; empirical tests decide | FIXED (interpretation corrected) |
| D37 | Review accuracy can reward the wrong explanation | [C835](REVIEW-BENCH.md#what-changed) scored exactly despite reversing the Boolean rule; RB2 fresh runs reproduce C835/U1 wrong rationale in ThinkingCap guided and NemoChonk guided, plus C569/U0 false clearances in ThinkingCap guided (2), NemoChonk guided (1), DeepSeek guided (1) | RB2 rubric + mechanical `rb2_grade.py` + blinded workbook; explanation checks must gate SFT/RL corpus and reward terms | PARTIAL (prescreen + sample; full blind adjudication pending) |
| D38 | Pi CLI hangs at startup in the sandbox | RB1 attempts: pi process slept at 0% CPU with no request; causes were `pi.dev` startup network calls (blocked by sandbox) and Pi waiting on non-TTY inherited stdin. `PI_OFFLINE=1` + stdin `/dev/null` restored 0.6 s startup | Instrumented RB1 runner sets `PI_OFFLINE=1`, detaches fd 0 to `/dev/null`, records both in `run-config.json`; never change model/inference settings to work around it | FIXED (runner env) |
| D39 | Review Bench receipts carry no token/cost/memory metrics | RB1 needs token usage, throughput, peak memory | `msrf/review-bench/run_with_metrics.py` sidecars: oMLX `/admin/api/stats` + `/health` deltas, run config captured | FIXED (instrumentation, receipts unchanged) |
| D41 | context-mode extension blocks the bash tool under Node 22.16.0 (`NODE_TOO_OLD`) | every bash call returned the NODE_TOO_OLD hook error; Node v24.15.0 was already installed; nvm default alias was `22` | nvm default set to `v24.15.0` (backup `default.bak-20261222`); runners prepend Node 24 bin. Requires restarting the agent for the in-process extension to pick it up; `process` tool unaffected | FIXED for new sessions; restart needed |
| D42 | Frozen Review Bench local runs can produce incomplete replies (cap/timeout/format) | ThinkingCap attempt 1 guided dropped pipes; Swift 7/8 capped at 32,768 tokens + 1 refusal; NemoChonk plain r3 timed out at 300 s (repeat complete) | Keep incomplete receipts; allow max one documented repeat per incomplete cell in fresh dirs; report complete-cell accuracy and cap/timeout rates separately; never silently retry | FIXED (procedure) |
| D44 | First auto-discovery arm silently invalid | Pi hides skills when `--no-tools`; global `~/.agents/skills` leaked into the skills section; unquoted YAML colon dropped root-cause | Use `--no-skills` + explicit `--skill` paths ×3; quote descriptions; verify advertised names exactly; keep invalid attempts separate | FIXED (validated) |
| D43 | Guide raised explanation-citation scores but lowered exact reviews (ThinkingCap) and added a false clearance (NemoChonk) | RB2: ThinkingCap guided exact 50 vs plain 55 with higher E1/E2/E4; Nemo guided 59 vs plain 60 with 1 contradiction | Never treat style/explanation fill as skill efficacy; evaluate exact + explanation separately; ablations next | OPEN |
| D40 | Guided arm can drop the required pipe-delimited explanation fields | ThinkingCap RB1 attempt 1 guided round 0: 15 rows with IDs/verdict/bits but `#1 ...` instead of `control | test | risk` → evaluator marks incomplete; plain arm formatted correctly | Keep receipt; rerun in new output dir (max one documented repeat per cell); record format-compliance rate separately from accuracy; RB2 explanation rubric must not silently parse the relaxed format | OPEN |

| D45 | SynExec v2 split leakage: generator deduped function code only within each split, not across splits | Audit: balanced sealed eval had **167/240** function codes present in train/valid (161 train + 6 valid) and 6 exact (code,input) pairs in train; primary skewed eval had 10/240 train overlap | Enforce one global `seen` set across train/valid/sealed (v3 builder asserts zero overlap); add `msrf/finetune/audit_split.py` exit-nonzero gate run before every training/eval; save audit JSON + SHA-256 manifest | FIXED (v3 builder + audit script; v2 balanced result retracted) |
| D46 | Calibration/sealed distribution drift from rejection sampling | SynExec v2 calibration seed 42.1% (90 int/240) vs sealed 26.7% (143 int/240) with same generator; skewed type mix changed difficulty | Generate fixed per-type counts deterministically per split (v3: 125/15/60 each); audit type balance and baseline accuracy on sealed before any training; reject skewed draws and regenerate rather than posting post-hoc rushes | FIXED (v3 procedure; audit checks types) |
| D47 | Post-hoc balanced extension was treated as a PASS | After primary v2 sealed failed pre-registered +8pp/p<.05, balanced extension was promoted as pass; it was also contaminated (D45) | Pre-register primary sealed before eval; extensions are exploratory only; only a fresh untouched pre-registered split can confirm; retract and relabel all post-hoc results in docs/ledger/review sheet | FIXED (retraction applied; v3 clean split pre-registered by seed/hash) |

| D48 | Post-run process review was manual/ad hoc | SynExec v2 leakage and post-hoc pass survived until a later audit; no mandatory end-of-run checklist | Added mandatory skill stage 7 + `msrf/finetune/post_run_audit.py` (re-runs split audit, checks raw result alignment, stats, seeds/sham, baseline 40–70%, outputs JSON warnings); classify any new failure class in DEFICIENCIES and update skill/project ledger same turn | FIXED (automated script + skill gate; run each experiment) |

| D49 | Efficiency/speed not included in post-run review | Early runs had no automatic wall-time/memory/parse-rate gate; slow or repeated evals could waste GPU time unnoticed | `post_run_audit.py` now records eval seconds, s/item, parse rate, >2× wall-time regression warnings, optional train seconds/peak GB; skill stage 7 adds efficiency + stop-rule questions (one eval per adapter, no repeated frozen evals, batch inference, benchmark before scale) | FIXED (automated metrics; continue recording train time/peak in audit) |

| D50 | Automation/explainability contract was implicit; no validated experiment registry | Process knowledge lived in agent memory/docs; no single append-only record tying hypothesis, pre-registered criterion, audit, raw results, verdict, cost and commit together | Skill section 0 defines safe automation boundary, stage gates, explainability packet, trackability and human-readable TL;DR; `record_experiment.py` validates and appends to `msrf/finetune/results/registry.jsonl` (refuses PASS without audit ok/split ok/sham/3 seeds; refuses duplicate IDs) | FIXED (skill + registry script; use for every run) |

| D51 | SynExec v3 clean test ran full 4-arm proof with base 27.1% below 40–70% target | Clean split/audit passed, but expanded ops made task harder than v2 calibration (42.1%); post-run audit flagged `BASE_OUT_OF_RANGE` and PASS refused; result +3.5 pp mean, p>.22 | Added `msrf/finetune/preflight_split.py`: Stage-0 gate runs audit + type-balance check + baseline eval/reuse on exact sealed + ID/expected match + 40–70% range; exits 2/STOP before training; skill section 0/2 updated; `BASE_OUT_OF_RANGE` non-ok in post-run audit and PASS block already live | FIXED (pre-flight gate + skill; tested: syn3 returns STOP exit 2) |

## Standing systemic controls

- Read `RCCA-THESIS.md`, `HYPOTHESIS-STATUS.md`, `RCCA-FAILURES.md`, and this register before a new gate.
- Run the default `msrf/pipeline.py`; do not hand-compose runs unless debugging the pipeline.
- Every comparison requires matching manifests and a review sheet; no `--allow-legacy` for claims.
- Calibration lives on train candidates; confirmation data is reserved and never calibration-probed.
- After an RCCA and its fixes, proceed to the next empirical step; open issues stay here with IDs/status.
