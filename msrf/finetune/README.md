# Fine-tuning tools & records (M4 Max, MLX)

Current fast path (proved end-to-end): **Qwen3.5-4B-MLX-4bit + `mlx_lm.lora` QLoRA**
(rank 8, 16 layers, batch 1, seq 512, mask-prompt, lr 2e-5, 200 iters; 147 s, ~4 GB RSS,
31 MB adapter). See `../FINETUNE-4B-E2E.md` for recipe, disjoint split, 3 seeds + sham
proof, and `../reports/qwen35-4b-qlora-cruxeval.html` for the one-screen review sheet.

Environment: `/tmp/pi/qwen-ft-venv` (Python 3.13, `mlx-lm 0.32.2`); base model at
`/tmp/pi/qwen35-4b`; adapters at `/tmp/pi/ft-qwen35-crux*` and
`../checkpoints/qwen35-4b-crux/`.

Scripts here:
- `build_crux_split.py` — builds disjoint CRUXEval train/valid/eval splits (seed 123).
- `eval_qwen35.py` — prompt-free batched greedy eval (base or adapter), literal-equality
  scorer, writes JSON metrics/rows.
- `make_ft_review.py` — low-cognitive-load HTML review sheet from eval JSONs.
- Legacy Gate 7 MSRF Unsloth `sft_mlx.py` + `make_split.py`/`plot_loss.py`/
  `preflight_finetune.py` are historical (`../RESULTS-SFT.md`); the fast current path is
  mlx_lm QLoRA above.
