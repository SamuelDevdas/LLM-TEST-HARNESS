# Pre-registration — balanced QLoRA dev screen (QLoRA iteration 2)

**Diagnosis from seed 0:** training data was 444 FAIL / 113 PASS (80% FAIL); seed-0 model
collapsed to a conservative FAIL default: sealed 90 exact 64/90 (71.1%, +15.6 pp over base
50/90) but exact McNemar p=.0759 (missed pre-reg p<.05), false approvals fell 70.8%→0%,
PASS recall fell 85.7%→38.1%. One pre-registered follow-up (not a claim): rebalance the
training labels to remove the prior while keeping all other recipe settings fixed.

**Single variable:** class-balanced SFT data — all 113 PASS + 113 randomly sampled FAIL
(seed 20270109) = 226 train; valid 14 PASS + 14 FAIL = 28; same prompt template/format,
same base model, same QLoRA rank/16 layers/lr 2e-5/200 iters/seq 1024/mask-prompt, seed 0.

**Evaluation (development only, exposed next90):** same 90 real-repo sealed items
(48 FAIL / 42 PASS) — exposed by baseline + QLoRA seed0, so this screen cannot confirm a
claim. Success would justify a **fresh untouched function-disjoint confirmation**.

**Screen criterion:** exact ≥ +8 pp over base (≥ 64/90) AND exact two-sided McNemar p<.05;
strict format 100%; false approvals not higher than base (70.8%); report PASS recall.
If this fails, close real-repo QLoRA route and backtracks to benchmark/interface redesign;
no seeds/sham.
