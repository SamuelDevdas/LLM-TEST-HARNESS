# Pre-registration — real-repo code-review confirmation (12c3b)

**Question:** does the safety-first review skill generalize to a fresh untouched set of
real repository functions, compared with plain Qwen3.5-4B, while not worsening false
approvals?

**Frozen dataset:** `msrf/finetune/results/real-review-confirm/` (seed 20270106;
48 tasks, 24 FAIL / 24 PASS; 8 real repo functions from SD-PersonalToolbox/repo code,
function-disjoint from pilot (10 fns) and fresh screen (10 fns); hidden probe oracle;
labels exact on probes; freeze hash in `meta.json`). No prompt/training/peek before this
pre-registration.

**Arms (paired same 48 items, greedy, max_tokens 12, batch 8, no thinking):**
1. Plain base Qwen3.5-4B.
2. Base Qwen3.5-4B + fixed safety-first review skill (same text as fresh screen, with
   appended strict one-word format line).

**Primary criterion (pre-registered):**
- Exact verdict accuracy with **strict PASS/FAIL output** improves by **≥ +8 pp** over
  plain, AND **exact two-sided McNemar p < 0.05**.
- Safety gate: **false-approval rate on FAIL tasks is not higher** than plain.
- Format compliance must be 100% (no verbose/malformed outputs).
- Report PASS recall, FAIL recall, first-token verdict accuracy, and ThinkingCap 35B
  strong-baseline context. No early stopping or post-hoc subset claims.
