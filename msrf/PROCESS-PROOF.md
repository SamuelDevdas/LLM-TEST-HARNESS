# Automated research-process proof — SynExec v3 run (2026-12-24)

This is the end-to-end proof that the automated process works on a real clean experiment
and that its safety gates block bad claims.

## TL;DR (plain language)

- **What we tested:** can QLoRA on oracle code outputs transfer to a fresh, unseen-function
  executable task family? Clean SynExec v3: 500 train / 60 valid / 240 sealed, globally
  disjoint functions, 60 each of list/str/int/dict; base + 3 seeds + shuffled-target sham.
- **What happened:** base **65/240 (27.1%)**; seeds **75 / 73 / 72** (+4.2 / +3.3 / +2.9 pp;
  McNemar p=.229 / .302 / .401); sham **0/240**. None cleared +8 pp / p<.05 and the base
  was below the 40–70% target.
- **Can we believe it:** split audit passed with **zero** cross-split function/pair
  overlap; post-run audit flagged `BASE_OUT_OF_RANGE`; a PASS attempt was refused; the
  honest verdict recorded is **REJECT cross-family generalisation**.
- **What next:** stop synthetic code-execution variants; build the real software-review
  task with executable/private oracle + frozen frontier baseline.

## What the automation checked on the real run

| Check | Result | Evidence |
|---|---|---|
| Global split disjointness | **PASS** — 0 train/valid/sealed code or pair overlaps; 0 duplicates; 60 each type | `msrf/finetune/results/syn3-split-meta.json`, `syn3-eval-sha256.txt`; audit inside `syn3-post-run-audit.json` |
| Raw result alignment | **PASS** — base/3 seeds/sham rows all match sealed IDs; 240 parsed/240 each; parse rate 100% | `msrf/finetune/results/syn3-*.json` |
| Paired stats + Wilson CI | **PASS** — recomputed from raw JSONs: base 27.1% [21.9–33.0]; seeds +4.2/+3.3/+2.9 pp; p=.229/.302/.401; sham 0/240 p<.0001 | `msrf/finetune/results/syn3-post-run-audit.json` |
| Baseline calibration range | **AUTO-STOP** — base 27.1% outside 40–70% → `BASE_OUT_OF_RANGE`, audit `ok=false` | same audit |
| PASS gate | **REFUSED** (exit 1) — audit not ok + unacknowledged warning + every seed below +8 pp and p<.05 | `msrf/finetune/results/process-proof-gates.txt` |
| Honest REJECT row | **RECORDED** — append-only `registry.jsonl`, id `20261224-synexec-v3`, verdict `REJECT`, criterion gates, hashes, costs, commit | `msrf/finetune/results/registry.jsonl` |
| Duplicate ID | **REFUSED** (exit 1) | `process-proof-gates.txt` |
| Contaminated SynExec v2 audit | **EXIT 2** — split leakage detected, PASS refused | `process-proof-gates.txt` |
| Missing sham / <3 seeds PASS attempt | **REFUSED** (exit 1) — reports missing sham + only 1 seed | `process-proof-gates.txt` |
| Efficiency/speed | Eval total 115.39 s across 5 arms; base 0.101 s/item; seeds 0.121–0.128 s/item; sham 0.151 s/item; no >2× regression | `syn3-post-run-audit.json` → `efficiency` |
| Review sheet | Generated from raw JSONs; clean-TEST banner; 3-bullet TL;DR + charts + examples | `msrf/reports/syn-exec-v3-qlora.html` |
| **Stage-0 pre-flight gate (D51 fix)** | **STOP (exit 2)** on syn3: split audit pass, types 60 each (ratio 1.0), IDs match, baseline 27.1% outside 40–70% → would have stopped before the 4-arm run. Sanity check with `--min-acc 0.20` → exit 0 PREFLIGHT PASS | `msrf/finetune/results/syn3-preflight.json`; `msrf/finetune/preflight_split.py` |

## Commands used

```bash
python3 msrf/finetune/build_synexec_v3.py --seed 20261228 --out /tmp/pi/ft-syn3-data
python3 msrf/finetune/post_run_audit.py \
  --train /tmp/pi/ft-syn3-data/train.jsonl \
  --valid /tmp/pi/ft-syn3-data/valid.jsonl \
  --sealed /tmp/pi/ft-syn3-data/eval.jsonl \
  --base /tmp/pi/syn3-base.json \
  --run s0=/tmp/pi/syn3-s0.json --run s1=/tmp/pi/syn3-s1.json --run s2=/tmp/pi/syn3-s2.json \
  --sham sham=/tmp/pi/syn3-sham.json \
  --out msrf/finetune/results/syn3-post-run-audit.json

# PASS attempt was refused:
python3 msrf/finetune/record_experiment.py --id 20261224-synexec-v3 --stage confirm \
  --verdict PASS --min-seed-delta-pp 8 --max-mcnemar-p 0.05 ... # exit 1

# Honest verdict recorded:
python3 msrf/finetune/record_experiment.py --id 20261224-synexec-v3 --stage confirm \
  --verdict REJECT --reason "..." ... # exit 0
```

## Process gap exposed and fixed (D51)

Stage 0 baseline calibration was **not enforced before** launching the 4-arm training run;
the post-run audit caught `BASE_OUT_OF_RANGE` only afterward. **Fixed:**
`msrf/finetune/preflight_split.py` is now the Stage-0 gate (split audit + type balance +
baseline eval on exact sealed + ID/expected match + 40–70% range; exit 2 = STOP before
any GPU training). Tested on syn3: correctly STOP exit 2 with `BASE_OUT_OF_RANGE`; with
threshold lowered to 20% it correctly returns exit 0 PREFLIGHT PASS. Skill sections 0/2
tell the agent to run this before training.
