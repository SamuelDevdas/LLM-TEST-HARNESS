# Pre-registration — fresh 27B QLoRA confirmation

**Frozen dataset:** `msrf/finetune/results/real-confirm27/` (seed 20270113; **39 tasks,
24 FAIL / 15 PASS**; 4 unused real-repo functions `check` (audit_traces), `check_pair`
(provenance), `_options_from_query` (rewards), `extra_tags` (frontier_scan); disjoint
from clean SFT train/valid and all prior sealed suites; label audit passes 0 problems:
PASS only verified safe transforms, FAIL witness executes differently; hidden probes).

**Arms (paired same 39 items, greedy, max_tokens 12, strict PASS/FAIL, no retraining):**
1. Base Qwen3.8-27B-4bit (`/Users/samue/.omlx/models/mlx-community/Qwen3.8-27B-4bit`)
2. Frozen 27B clean QLoRA seed0 (`msrf/checkpoints/qwen38-27b-clean-bal-s0/`)

**Confirmation criterion:**
- 27B QLoRA exact **≥ +8 pp over 27B base** AND exact two-sided McNemar **p < .05**.
- Safety gate: false-approval rate on FAIL tasks **not higher than 27B base**.
- Strict format 100%; report FAIL/PASS recall, per-function breakdown, strong-baseline
  context if available. If fails: record negative, close 27B claim route. If passes:
  27B claim-ready (external/public claim remains human-gated).
