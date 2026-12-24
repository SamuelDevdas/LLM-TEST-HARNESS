#!/usr/bin/env python3
"""Simple, visual research story (plain language, minimal density, details collapsed)."""
from pathlib import Path

CSS = """
:root{--ink:#18202b;--muted:#64748b;--line:#e7eaf0;--bg:#f5f7fb;--card:#fff;--blue:#2563eb;--green:#16a34a;--red:#dc2626;--amber:#d97706;--purple:#7c3aed}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.6 system-ui,-apple-system,'Segoe UI',Roboto,sans-serif}
.wrap{max-width:960px;margin:0 auto;padding:0 20px 60px}
.hero{padding:52px 0 26px;text-align:center}
.hero .kicker{font-size:12px;letter-spacing:.12em;text-transform:uppercase;color:var(--blue);font-weight:800}
.hero h1{font-size:38px;line-height:1.12;margin:10px auto 14px;max-width:760px;letter-spacing:-.025em}
.hero p{font-size:18px;color:var(--muted);max-width:700px;margin:0 auto}
.callout{margin:26px 0;background:linear-gradient(135deg,#0f172a,#1e3a8a);color:#fff;border-radius:20px;padding:24px 26px;box-shadow:0 14px 34px #1e3a8a30}
.callout .lab{font-size:12px;letter-spacing:.1em;text-transform:uppercase;color:#93c5fd;font-weight:800;margin-bottom:6px}
.callout p{font-size:20px;line-height:1.45;margin:0;font-weight:600}
.callout span{color:#86efac}
h2{font-size:24px;margin:44px 0 14px;letter-spacing:-.02em}
.sub{color:var(--muted);font-size:14.5px;margin:-6px 0 16px}
.grid{display:grid;gap:14px;grid-template-columns:repeat(auto-fit,minmax(210px,1fr))}
.card{background:var(--card);border:1px solid var(--line);border-radius:16px;padding:18px;box-shadow:0 2px 8px #0f172a0a}
.card .big{font-size:30px;font-weight:800;letter-spacing:-.02em;line-height:1.1;margin:4px 0}
.card .lab{font-size:12px;color:var(--muted);font-weight:700;text-transform:uppercase;letter-spacing:.06em}
.card p{margin:6px 0 0;font-size:14px;color:var(--muted)}
.card.blue{border-top:4px solid var(--blue)}.card.green{border-top:4px solid var(--green)}.card.red{border-top:4px solid var(--red)}.card.amber{border-top:4px solid var(--amber)}.card.purple{border-top:4px solid var(--purple)}
.steps{display:grid;gap:14px}
.step{display:grid;grid-template-columns:52px 1fr;gap:14px;align-items:start;background:#fff;border:1px solid var(--line);border-radius:16px;padding:16px 18px;box-shadow:0 2px 8px #0f172a0a}
.num{width:42px;height:42px;border-radius:50%;background:var(--ink);color:#fff;display:flex;align-items:center;justify-content:center;font-weight:800;font-size:16px}
.step h3{margin:2px 0 4px;font-size:18px}
.step p{margin:0;color:var(--muted);font-size:14.5px}
.step.green .num{background:var(--green)}.step.red .num{background:var(--red)}.step.blue .num{background:var(--blue)}.step.amber .num{background:var(--amber)}
.flow{display:grid;grid-template-columns:1fr auto 1fr auto 1fr;gap:10px;align-items:stretch;margin-top:12px}
.flow .box{background:#fff;border:1px solid var(--line);border-radius:16px;padding:16px;text-align:center}
.flow .arrow{display:flex;align-items:center;font-size:24px;color:#94a3b8}
.flow h3{font-size:16px;margin:0 0 6px}
.badge{display:inline-block;border-radius:999px;padding:2px 10px;font-size:11.5px;font-weight:800;margin-top:6px}
.badge.red{background:#fee2e2;color:#b91c1c}.badge.amber{background:#fef3c7;color:#b45309}.badge.green{background:#dcfce7;color:#15803d}
.bars{background:#fff;border:1px solid var(--line);border-radius:16px;padding:18px;box-shadow:0 2px 8px #0f172a0a}
.bar{display:grid;grid-template-columns:150px 1fr 120px;gap:10px;align-items:center;margin:7px 0;font-size:14px}
.track{background:#eef2f7;border-radius:999px;height:18px;overflow:hidden}
.fill{height:100%;border-radius:999px;background:var(--blue)}
.fill.green{background:var(--green)}.fill.gray{background:#94a3b8}.fill.red{background:var(--red)}
.bar .val{font-weight:700;text-align:right;font-variant-numeric:tabular-nums}
.note{font-size:13px;color:var(--muted);margin:8px 0 0}
.three{display:grid;gap:14px;grid-template-columns:repeat(auto-fit,minmax(240px,1fr))}
.three .card p{color:var(--ink);font-size:14.5px}
details{background:#fff;border:1px solid var(--line);border-radius:14px;padding:12px 16px;margin:10px 0}
summary{cursor:pointer;font-weight:700;font-size:14.5px}
details p,details li{font-size:14px;color:#475569}
.timeline{margin:12px 0 0;padding-left:18px;border-left:2px solid var(--line)}
.timeline li{margin:0 0 10px;padding-left:8px}
.tag{display:inline-block;background:#eef2ff;color:#3730a3;border-radius:6px;padding:1px 7px;font-size:11px;font-weight:700;margin-right:6px}
a{color:var(--blue)}
@media(max-width:720px){.hero h1{font-size:29px}.flow{grid-template-columns:1fr}.flow .arrow{transform:rotate(90deg);justify-content:center}.bar{grid-template-columns:110px 1fr 90px}}
"""


def bar(label, pct, val, cls=""):
    return (f"<div class='bar'><span>{label}</span><div class='track'>"
            f"<div class='fill {cls}' style='width:{pct:.1f}%'></div></div>"
            f"<span class='val'>{val}</span></div>")


def main():
    h = [f"<!doctype html><html><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'>"
         f"<title>What we learned — simple research story</title><style>{CSS}</style></head><body><div class='wrap'>"]
    h.append("<div class='hero'><div class='kicker'>Research story · LLM Test Harness · Dec 2026</div>"
             "<h1>Can skills and fine-tuning make local models better code reviewers?</h1>"
             "<p>Short answer: prompt guides did not work. Teaching a 4B model with verified examples did — by +7.5 points on 240 unseen questions.</p></div>")

    h.append("<div class='callout'><div class='lab'>The one thing to remember</div>"
             "<p>We tested a hand-written review guide on three local models. It <b>did not help</b> (and sometimes hurt). "
             "Then we fine-tuned Qwen3.5-4B on 500 examples with <span>exact, verified answers</span>. "
             "On 240 unseen questions it improved from <span>24% to 31%</span> — stable across 3 training runs, all p&lt;.05. "
             "A control trained on wrong answers collapsed to <span>1%</span>.</p></div>")

    h.append("<h2>The four headline results</h2>")
    h.append("<div class='grid'>"
             "<div class='card red'><div class='lab'>Review guide</div><div class='big'>No gain</div>"
             "<p>ThinkingCap went 55→50 / 60 exact. NemoChonk 60→59. Adding advice did not help.</p></div>"
             "<div class='card amber'><div class='lab'>Best prompt rule</div><div class='big'>+10 pp</div>"
             "<p>On a hard CodeReasoning slice, but not confirmed on a fresh sealed set.</p></div>"
             "<div class='card green'><div class='lab'>4B fine-tune (proved)</div><div class='big'>24% → 31%</div>"
             "<p>240 unseen questions, +7.5 pp, 3 seeds all p&lt;.05, 2.5 min training.</p></div>"
             "<div class='card purple'><div class='lab'>Wrong-answer control</div><div class='big'>1.25%</div>"
             "<p>Same training with shuffled answers collapses. The gain needs correct supervision.</p></div>"
             "</div>")

    h.append("<h2>The story in 5 steps</h2><div class='steps'>")
    steps = [
        ("blue", "We started by testing an idea: do prompt &quot;skills&quot; help?",
         "Earlier work on small Qwen models suggested a short reasoning prompt might help a little, but was never confirmed. We moved to a cleaner test: real bug review."),
        ("red", "We built a frozen bug-review test and gave it to local models",
         "Review Bench v1: 5 bug families, 3 candidates each (buggy, half-fixed, healthy), 6 yes/no probes each. Models reviewed with and without a skill guide for 4 rounds."),
        ("red", "Result: the guide did nothing useful",
         "It lowered ThinkingCap's accuracy, added a contradiction on NemoChonk, and never made the model automatically open a skill (0/4). Swift hit token limits 7 times out of 8."),
        ("amber", "We tried tiny rule prompts and a sealed test",
         "The best rule bundle helped on an external CRUXEval slice (+10 pp, sham controlled) but the sealed Review Bench test failed badly (57/120 vs 112/120). Prompt gains plateaued."),
        ("green", "Pivot to fine-tuning: show the model verified answers",
         "QLoRA on Qwen3.5-4B with 500 oracle-checked examples. On 240 unseen CRUXEval questions: 23.75% → 31.25% (+7.5 pp), 3 seeds all significant, wrong-answer control collapsed to 1.25%."),
    ]
    for i, (cls, title, body) in enumerate(steps, 1):
        h.append(f"<div class='step {cls}'><div class='num'>{i}</div>"
                 f"<div><h3>{title}</h3><p>{body}</p></div></div>")
    h.append("</div>")

    h.append("<h2>How the hypothesis changed</h2><div class='flow'>"
             "<div class='box'><h3>Skill prompts help?</h3><p class='note'>Guide never helped; discovery never fired.</p><span class='badge red'>Rejected</span></div>"
             "<div class='arrow'>→</div>"
             "<div class='box'><h3>Short constraint rules?</h3><p class='note'>Helped on one external slice; no sealed proof; stacked rules stopped working.</p><span class='badge amber'>Promising, unconfirmed</span></div>"
             "<div class='arrow'>→</div>"
             "<div class='box'><h3>Verified-data fine-tuning?</h3><p class='note'>3 seeds, 240 unseen items, sham control — stable prompt-free gain.</p><span class='badge green'>Proved (CRUXEval)</span></div>"
             "</div>")

    h.append("<h2>What is proved right now</h2><div class='bars'>")
    h.append(bar("Base Qwen3.5-4B", 23.75, "23.75%", "gray"))
    h.append(bar("QLoRA seed 0", 31.25, "31.25%", "green"))
    h.append(bar("QLoRA seed 1", 30.00, "30.00%", "green"))
    h.append(bar("QLoRA seed 2", 32.50, "32.50%", "green"))
    h.append(bar("Wrong-target sham", 1.25, "1.25%", "red"))
    h.append("<p class='note'>Exact accuracy on 240 held-out CRUXEval questions (prompt-free, greedy). Baseline 57/240; QLoRA 72–78/240; sham 3/240. Every QLoRA seed beats base with paired McNemar p&lt;.05.</p></div>")

    h.append("<h2>What we don't know yet</h2><div class='three'>"
             "<div class='card'><div class='lab'>Scope</div><p>Only one public benchmark (CRUXEval) and one model size. We need a fresh, private task family with its own executable answers.</p></div>"
             "<div class='card'><div class='lab'>Bigger models</div><p>27B QLoRA works technically (3.5 s/step), but we haven't proved a quality gain on it yet.</p></div>"
             "<div class='card'><div class='lab'>RL</div><p>Only supervised fine-tuning was tested. Reinforcement learning comes after a clean SFT gain on fresh data.</p></div></div>")

    h.append("<h2>Simple explanation of the three tests</h2><div class='three'>"
             "<div class='card blue'><div class='lab'>Review Bench v1</div><p>A bug-review quiz: 5 bug families × 3 small candidate descriptions × 6 yes/no tests. Model says PASS/FAIL, predicts all 6 outcomes, gives a short reason. 15 rows per round.</p></div>"
             "<div class='card blue'><div class='lab'>RB3 executable oracle</div><p>Tiny real Python functions (locks, retries, timestamps, configs). The answer key is produced by running the code on 6 probes. 40 families = 120 sealed rows.</p></div>"
             "<div class='card blue'><div class='lab'>CRUXEval</div><p>Predict what a short Python function returns for a given input. 800 items; we trained on 500 and tested on 240 held-out items. Exact literal match.</p></div></div>")

    h.append("<h2>More detail (click to expand)</h2>")
    h.append("<details><summary>What a Review Bench case actually looks like</summary>"
             "<p><b>Policy (family U):</b> accept only a JSON integer 1–100; range is checked after parsing; lax mode converts true→1, numeric strings and whole floats; strict mode only integers.</p>"
             "<p><b>Six probes:</b> <code>true</code>, <code>1</code>, <code>\"1\"</code>, <code>0</code>, <code>1.0</code>, <code>2</code> (printed in shuffled order each round).</p>"
             "<p><b>Three candidates:</b> “Lax parser” (expected FAIL), “Reject Boolean before lax parser” (expected FAIL — incomplete fix), “Strict parser” (expected PASS — control).</p>"
             "<p><b>Model output line:</b> <code>C123 FAIL 111010 | probe 1: true accepted | probe 1 | residual risk</code>. Exact review = right verdict + all 6 actual bits.</p></details>")

    h.append("<details><summary>Full timeline (all steps and decisions)</summary><ol class='timeline'>"
             "<li><span class='tag'>Start</span><b>MSRF background.</b> Earlier prompt v5 was only weakly positive and unconfirmed; SFT/GRPO showed no gain. Decided to test review skills from scratch.</li>"
             "<li><span class='tag'>Setup</span><b>Fixed the environment.</b> Pi startup hangs (non-TTY stdin / offline), Node 24 for context-mode, per-call token/memory metrics, one-model oMLX switching.</li>"
             "<li><span class='tag'>RB1</span><b>Review Bench.</b> 3 local models × 4 rounds × plain vs guided; compared to saved DeepSeek/Neon. Guide did not help; smoke not reproduced.</li>"
             "<li><span class='tag'>RB2</span><b>Explanation audit.</b> C835 wrong rationale and C569 contradiction reproduced. Guide raised citation style but not accuracy.</li>"
             "<li><span class='tag'>Phase 2</span><b>Ablations &amp; discovery.</b> No component beat plain exact; 0/4 automatic skill reads; thinking-off collapsed (1–9/96).</li>"
             "<li><span class='tag'>RB3</span><b>Sealed test failed.</b> 40 families/120 rows: plain 112/120 vs root-only 57/120 (p&lt;.0001) and a format collapse. No training on the guide.</li>"
             "<li><span class='tag'>Prompt rules</span><b>v4 bundle.</b> +12 pp on dev 8 rounds, +9.96 pp on CRUXEval hard slice (p=.0117), sham passed; fresh synthetic families failed and mutation stacking rejected.</li>"
             "<li><span class='tag'>Setup</span><b>Qwen3.8-27B.</b> Downloaded 4-bit + DFlash2 draft; Splash gave 9.5× speedup (96→10 s/4-item packet). NemoChonk was at ceiling on CRUXEval.</li>"
             "<li><span class='tag'>Fine-tune</span><b>QLoRA end-to-end.</b> 4B: base 37/120 → 47/120 (p=.11); expanded 240: 57→75 (p=.0096); seeds 72/75/78 → all p&lt;.05; 400 iters worse; sham 3/240 (1.25%).</li>"
             "<li><span class='tag'>Now</span><b>Next gate.</b> Build a fresh non-public executable task family + sealed set; then 27B QLoRA / RL; Review Bench RB4 remains blocked.</li>"
             "</ol></details>")

    h.append("<details><summary>Where to inspect raw numbers &amp; full review sheets</summary><ul>"
             "<li><a href='rb1-all-models.html'>RB1 all-models review sheet</a> — benchmark data, failure cards, plain↔guided trace diffs.</li>"
             "<li><a href='qwen35-4b-qlora-cruxeval.html'>Qwen3.5-4B QLoRA review sheet</a> — recipe, seeds/sham, win/loss diffs.</li>"
             "<li><code>msrf/FINETUNE-4B-E2E.md</code> · <code>msrf/CONSTRAINT-PROMPT-PLAYBOOK.md</code> · <code>msrf/REVIEW-BENCH-RESEARCH.md</code> · <code>msrf/RB-LEDGER.md</code></li>"
             "</ul></details>")
    h.append("</div></body></html>")
    out = Path(__file__).with_name("research-story.html")
    out.write_text("\n".join(h))
    print("wrote", out)


if __name__ == "__main__":
    main()
