# Gate 6 — teacher data generation

**Pool:** `train_prompts.yaml` — 300 prompts, **disjoint from the sealed eval v2 set** (preflight
decontamination ✓: 0 overlap by id and by normalised query).
Categories: math_competition 84 · bbh_misc 78 · knowledge_mmlu_pro 60 · logic_deduction 40 ·
counting 20 · abductive_causal 18. Built by `build_train_pool.py` from MATH (L4-5 numeric),
BIG-Bench Hard (all configs) and MMLU-Pro, excluding eval queries.

**Teacher:** `deepseek/deepseek-v4.1-flash-1214` (OpenRouter) + frozen **MSRF v3.0 system prompt**
(`eval/prompts/C_msrf_chat.json`), temperature 0.3, max_tokens 3072, 12 concurrent.
`gen_traces.py` → `data/raw.jsonl` (300 records: query, expected, trace, reasoning, usage, finish_reason).

**Filter:** `filter_traces.py` — keeps a trace only if (a) the shared verifier `rl/rewards.py`
marks it correct against `expected`, and (b) it is structure-compliant (all 5 tags + `FINAL ANSWER:`).

| category | n | pass | compliant | kept |
|---|---:|---:|---:|---:|
| math_competition | 84 | 77 | 76 | 76 |
| logic_deduction | 40 | 40 | 40 | 40 |
| abductive_causal | 18 | 15 | 15 | 15 |
| counting | 20 | 20 | 20 | 20 |
| bbh_misc | 78 | 67 | 78 | 67 |
| knowledge_mmlu_pro | 60 | 51 | 53 | 51 |
| **total** | **300** | **270** | **282** | **269 (89.7 %)** |

Rejects (31): empty/token-cap 14 · wrong answer 16 · non-compliant 1 → `data/rejects.jsonl`.

**Outputs (data/):**
- `train.jsonl` — 269 rows: `{id, prompt: [{role:user, content: query}], completion: [{role:assistant, content: trace}]}`
  (no system prompt in the training row → the model must learn to reason from the query itself)
- `grader.jsonl` — 269 rows: `{id, category, query, expected, expected_type}` (answers kept apart)
- `rejects.jsonl`, `raw.jsonl`
