# Pre-registration — 27B QLoRA real-repo development screen

**Context:** clean 4B QLoRA (mean 92.8%) matches strong local 35B ThinkingCap (93.8%) on
fresh 65-task real-repo suite; 27B QLoRA next per north-star/AGENTS (only after 4B works).

**Single variable:** QLoRA base model 4B → Qwen3.8-27B-4bit, same clean balanced real-repo
SFT data (128 train / 24 valid), same recipe (rank 16 layers, lr 2e-5, 200 iters, seq 1024,
mask-prompt, seed 0), same fresh 65 sealed suite (already exposed; development screen only,
not a claim).

**Screen criterion:** exact > clean 4B QLoRA mean 92.8% AND false-approval rate ≤ 9.8%
(strong local baseline); strict format 100%. If it passes, need fresh untouched 27B
confirmation before claim; if it fails, close 27B route and record negative.
