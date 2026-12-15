# Visual eval — screenshot-graded tasks (V1, V2)

The model writes a self-contained HTML page; we render it in a headless browser
(`agent-browser`), take a screenshot, and check pixels with PIL — **visually verifiable and
fully objective** (the screenshot is also the evidence you can look at).

| id | request | pass check (pixels) |
|---|---|---|
| **V1** | single HTML file: 200×200 px square, colour `#e02020`, centred on a plain white page (800×600) | screenshot centre ≈ (224,32,32); corner ≈ white |
| **V2** | single HTML with inline `<svg width=320 height=200>`: three vertical bars on baseline y=180 — bar1 x=40 w=40 h=40 `#1f77b4`; bar2 x=120 w=40 h=80 `#2ca02c`; bar3 x=200 w=40 h=120 `#d62728` | sample points inside each bar ≈ its colour; background ≈ white |

Files:
- `visual_tasks.json` — task prompts
- `eval_visual.py` — generate responses for a given model tag (`base` / `sft`) via mlx_lm
- `visual_grade.py` — render → screenshot → pixel check → `vis-grade-<tag>.json`; screenshots at
  `/tmp/pi/msrf-build/viz/<tag>/V1.png`, `V2.png` (run via the process tool: agent-browser needs
  a writable home and the Metal GPU isn't needed here)

Grading is a pixel-colour tolerance check (no LLM judge). Same visual harness will render the
before-vs-after evidence screenshots in the report.
