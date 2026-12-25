# Real-world use cases — what the QLoRA actually catches

The fresh untouched 65-task real-repo suite is made of **actual repository utility
functions**, not toy `def f(x)` snippets. The wow factor is not an extra benchmark: the
base 4B model **approves 31/41 broken patches (75.6% false approvals)** on code that would
silently corrupt real evaluation, parsing, or reporting utilities. Clean QLoRA turns the
same suite into **7.3% mean false approvals (seeds 1–5/41)** and catches **29/31** of the
base's false approvals by at least 2/3 seeds (25/31 by all 3 seeds; seed0 30/31).

| Seed | Broken patches approved | Caught vs base false approvals |
|---|---:|---:|
| Base Qwen3.5-4B | 31/41 (75.6%) | — |
| QLoRA seed 0 | 1/41 (2.4%) | 30/31 |
| QLoRA seed 1 | 5/41 (12.2%) | 26/31 |
| QLoRA seed 2 | 3/41 (7.3%) | 28/31 |
| **≥2/3 seeds catch** | **mean 7.3% false approvals** | **29/31** |

## Concrete "no-brainer" catches (base PASS → QLoRA FAIL)

1. **Min-cost flow solver `_mcmf_ref`** — patch changed `e[1] -= push` to `e[0] -= push`
   (capacity field → destination field). Base approved; patched code hangs on a valid
   3-node graph; QLoRA flags it. All 3 seeds catch.
2. **Reply parser `parse_response`** — patch reads `text.splitlines()[-1]` (last line)
   instead of first line. Base approved; a valid `FAIL [3]` reply becomes `INVALID`;
   QLoRA catches the malformed parser. All 3 seeds catch.
3. **Trace auditor `text_of`** — patch changes dict key `'content'` to `'tnetnoc'`;
   trace extraction returns blank text, silently corrupting forensic audit stats.
   Base approved; QLoRA catches it. All 3 seeds catch.
4. **Tool registry `tool_registry`** — patch changes `'namespace'` check to `'ecapseman'`,
   dropping namespace aliases (`ns__a` → `a`, `namespace=None`). Base approved;
   QLoRA catches it.
5. **Experiment record compaction `compact_runs`** — patch renames the metric key
   `'s_per_item'` to `'meti_rep_s'`, silently dropping latency from registry summaries.
   Base approved; QLoRA catches it.
6. **Report bar generator `bar`** — patch changes default CSS class `cls=""` to
   `cls='x'`, injecting a wrong class into visual report HTML. Base approved;
   QLoRA catches it.

These are real failure modes in the project's own code-review/evaluation stack:
statistics, parsing, trace auditing, tool registration, experiment tracking, and report
generation. A reviewer that silently approves them is unsafe; the clean QLoRA closes
most of that gap while matching the 35B strong local baseline (92.8% vs 93.8% exact,
7.3% vs 9.8% false approvals).

**Caveat:** final fresh 65 is internally claim-ready and exposed; external/public claim
remains a human gate. 27B QLoRA screen is running separately.
