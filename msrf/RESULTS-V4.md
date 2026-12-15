# MSRF v4 — trace generation (Gate 6-v4)

Prompt: `msrf/prompts/msrf-v4.md` (5 stages: FRAME+Type → ROUTE[Candidates,Route,Plan] → REASON
(adapt/switch) → REOPEN[Skeptic,Adversary,Cross-check] → ANSWER). Teacher: deepseek-v4.1-flash-1214,
272 train prompts, temp 0.3, max_tokens 6144 (v4 traces 1.5–4.5k chars).
Script: `gen_traces_v4.py` → `datagen_v4_raw.jsonl`; filter `filter_traces_v4.py`.

## Filter result

| category | n | correct | structured | kept |
|---|---:|---:|---:|---:|
| math_competition | 84 | 74 | 74 | 74 |
| logic_deduction | 40 | 40 | 40 | 40 |
| abductive_causal | 18 | 14 | 17 | 14 |
| counting | 20 | 20 | 20 | 20 |
| bbh_misc | 78 | 67 | 76 | 67 |
| knowledge_mmlu_pro | 60 | 55 | 58 | 55 |
| **total** | **300** | 270 | 285 | **270 (90 %)** |

Structure required: `[FRAME] [ROUTE] [REASON] [REOPEN] [ANSWER] [Candidates] [Route] FINAL ANSWER:`.

**Gap found: 0 / 300 traces contain `[Switching to …]`** — the teacher picks a working route and
never shows a failed route / dynamic switch. To inject the adaptation dimension, the next prompt
revision should force an exploration step (e.g. "try the first candidate route; if it fails, say
[Route failed] and switch"), or the dataset needs problems where naive routes fail.

Output: `train-v4.jsonl` (270 rows), `grader-v4.jsonl`, `rejects-v4.jsonl`.
