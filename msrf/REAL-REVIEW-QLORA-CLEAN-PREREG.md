# Pre-registration — corrected real-repo QLoRA screen (after PASS-label retraction)

**Retraction context:** prior real-repo labels were invalid (mutations escaping finite
probes were called PASS; see `REAL-REVIEW-PILOT.md`). Builder fixed: PASS only from safe
behavior-preserving transforms; mutation-matching probes dropped; all prior real-repo
prompt/QLoRA results retracted. Corrected sealed next suite: 82 tasks (48 FAIL / 34 PASS;
8 fresh real functions; hidden probes).

**Baseline (clean):** Qwen3.5-4B base = 49/82 (59.8%); FAIL 15/48, PASS 34/34 (100%),
false approvals 33/48 = 68.8%. Majority always-FAIL = 48/82 (58.5%). ThinkingCap baselines
must be recomputed on corrected labels (prior numbers retracted).

**Data:** clean real-repo SFT data rebuilt with the same fix:
`/tmp/pi/ft-real-clean-data` — 508 train (444 FAIL / 64 PASS), 62 valid (50/12); functions
disjoint from sealed; prior eval patches excluded. First clean screen will use a
**class-balanced** subset (64 PASS + 64 sampled FAIL = 128 train; 12+12 valid) to avoid the
known default-FAIL collapse, 200 iters, rank 8, 16 layers, lr 2e-5, batch 1, seq 1024,
mask-prompt, seed 0.

**Pre-registered screen criterion:** exact ≥ +8 pp over base (≥ 57/82 = 69.5%) AND exact
two-sided McNemar p < .05; strict format 100%; false approvals not higher than base
(≤ 68.8%; target lower). If fails: close this QLoRA data setup and backtrack; no seeds/sham.
If passes: fresh untouched function-disjoint confirmation + seeds/sham before any claim.
