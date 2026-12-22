# Can a short review guide help a local model catch bugs?

**22 December 2026 · Review Bench v1 · Exploratory evidence for Gate 9**

On the one guided packet all three reviewers saw, ThinkingCap matched Neon and made one more correct decision than DeepSeek. All three predicted the same 90 outcomes correctly. The difference came from applying the policy to those predictions.

| Round 0 | Correct verdicts | Exact reviews | Correct predictions | Defects caught with evidence | Seconds per packet |
|---|---:|---:|---:|---:|---:|
| ThinkingCap Qwen4 35B, plain | 14/15 | 11/15 | 86/90 | 9/10 | 80.68 |
| ThinkingCap Qwen4 35B, guided | 15/15 | 15/15 | 90/90 | 10/10 | 111.88 |
| Neon High, guided | 15/15 | 15/15 | 90/90 | 10/10 | 103.06 |
| DeepSeek Flash, guided | 14/15 | 14/15 | 90/90 | 9/10 | 95.55 |

An exact review requires the right verdict and six correct predictions. Each packet contains five historical bug mechanisms, five incomplete fixes and five healthy controls. Reviewers saw anonymized descriptions and synthetic inputs. All four replies cleared every healthy control. The guided prompts share SHA-256 prefix `20b2ee2a24ab581f`. The intervention was an embedded summary of dev, root-cause and pipeline-blindspot-audit. Pi's automatic skill discovery was disabled.

## What changed

- **One verdict changed.** In C569 the plain local reply and the guided DeepSeek reply both predicted that the parser would accept forbidden values, then passed it. Guided ThinkingCap and Neon correctly rejected it.
- **Three other reviews gained exact credit.** ThinkingCap corrected predictions on an allowed integer (C290) and queue ordering (C377, C848). All four improvements were confined to two of five families. The guided call took 31.20 seconds longer.
- **A correct score can hide a bad explanation.** Plain ThinkingCap got C835's verdict and predictions right but wrote “bool wrongly blocked”. Rejecting the Boolean was correct. The remaining bug was conversion of strings and whole floats. Check this separately before using scores as training rewards.

Only one local pair exists, plain first. Four guided rounds on the same families yielded 60/60 exact reviews for Neon and 57/60 for DeepSeek. Reordering probes tests consistency. It adds no independent bugs. Client settings differ, and these receipts lack full MSRF decoding manifests and token counts. This is a hypothesis about a review guide on Qwen4, separate from the [Qwen3.5-4B v5 experiment](RESULTS-HOLDOUT-v1.md). No weights changed.

## Reproduce the comparison

From SD-PersonalToolbox commit `0ae34ea`, run `make review-replay` to rescore all saved replies offline. For the identical guided round only, run the following from that checkout.

```sh
uv run --offline --no-project --python .venv/bin/python python -B \
  utils/review-bench/bench.py score \
  utils/review-bench/evidence/cloud/*-0-guided.json \
  utils/review-bench/evidence/pi/pi-0-guided.json
```

The executable answer key comes from `pinescript_algos` commit `df40e6b8`, target `make -C tools/decision_lab reviewer-proof`. Keep the key, replies and v1 cases out of training and unseen evaluation. See the [research tasks](EXPERIMENTS.md#review-bench-follow-up).
