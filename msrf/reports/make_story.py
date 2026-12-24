#!/usr/bin/env python3
"""Designed, readable research story (plain language, minimal density, details collapsed)."""
from pathlib import Path

CSS = """
:root{--ink:#111827;--muted:#5b6472;--line:#e5e7eb;--bg:#f3f5f9;--blue:#2563eb;--green:#16a34a;--red:#dc2626;--amber:#d97706;--purple:#7c3aed}
*{box-sizing:border-box}
html{scroll-behavior:smooth}
body{margin:0;background:radial-gradient(1100px 420px at 85% -10%,#dbeafe 0,transparent 60%),var(--bg);color:var(--ink);font:16px/1.65 system-ui,-apple-system,'SF Pro Text','Segoe UI',Roboto,sans-serif;-webkit-font-smoothing:antialiased}
.wrap{max-width:1000px;margin:0 auto;padding:22px 20px 64px}
.hero{position:relative;overflow:hidden;background:radial-gradient(650px 260px at 8% 0%,#1d4ed855,transparent 65%),linear-gradient(135deg,#0b1220 0%,#111c3d 55%,#1e3a8a 100%);color:#fff;border-radius:26px;padding:44px 42px 34px;box-shadow:0 24px 60px -24px #1e3a8a88;margin-bottom:22px}
.hero:after{content:'';position:absolute;inset:0;background-image:radial-gradient(#ffffff14 1px,transparent 1px);background-size:22px 22px;mask-image:linear-gradient(180deg,#000,transparent 75%);pointer-events:none}
.hero .kicker{display:inline-flex;align-items:center;gap:8px;font-size:11.5px;letter-spacing:.12em;text-transform:uppercase;color:#bfdbfe;font-weight:800;background:#ffffff12;border:1px solid #ffffff22;border-radius:999px;padding:4px 12px}
.hero h1{font-size:42px;line-height:1.1;margin:16px 0 12px;max-width:780px;letter-spacing:-.03em;font-weight:800}
.hero p{font-size:18px;color:#cbd5e1;max-width:720px;margin:0}
.hero .pills{display:flex;gap:10px;flex-wrap:wrap;margin-top:22px}
.pill{display:inline-flex;align-items:center;gap:8px;background:#ffffff12;border:1px solid #ffffff20;border-radius:999px;padding:7px 14px;font-size:13px;color:#e2e8f0;font-weight:600}
.pill b{color:#fff}
.pill .dot{width:8px;height:8px;border-radius:50%;background:#94a3b8}
.pill.good .dot{background:#4ade80}.pill.bad .dot{background:#f87171}.pill.warn .dot{background:#fbbf24}
.bottomline{display:flex;gap:14px;align-items:flex-start;background:#fff;border:1px solid var(--line);border-left:6px solid var(--green);border-radius:18px;padding:18px 20px;box-shadow:0 10px 30px -20px #0f172a55;margin:18px 0 8px}
.bottomline .ico{font-size:26px;line-height:1}
.bottomline p{margin:0;font-size:16px}
.bottomline .cap{font-size:11.5px;letter-spacing:.1em;text-transform:uppercase;color:var(--green);font-weight:800;margin-bottom:2px}
.sect{margin-top:44px}
.sect .kicker{font-size:11.5px;letter-spacing:.12em;text-transform:uppercase;color:var(--blue);font-weight:800;margin-bottom:4px}
h2{font-size:27px;margin:0 0 14px;letter-spacing:-.02em}
.grid{display:grid;gap:14px;grid-template-columns:repeat(auto-fit,minmax(215px,1fr))}
.card{position:relative;background:#fff;border:1px solid var(--line);border-radius:18px;padding:18px;transition:transform .15s ease,box-shadow .15s ease}
.card:hover{transform:translateY(-2px);box-shadow:0 14px 30px -18px #0f172a55}
.card .ico{width:38px;height:38px;border-radius:11px;display:flex;align-items:center;justify-content:center;font-size:19px;margin-bottom:10px;background:#f1f5f9}
.card .lab{font-size:11.5px;color:var(--muted);font-weight:800;text-transform:uppercase;letter-spacing:.07em}
.card .big{font-size:32px;font-weight:800;letter-spacing:-.03em;line-height:1.1;margin:4px 0}
.card p{margin:6px 0 0;font-size:14px;color:var(--muted)}
.card.red{background:#fff7f7;border-color:#fecaca}.card.red .ico{background:#fee2e2}
.card.green{background:#f4fdf7;border-color:#bbf7d0}.card.green .ico{background:#dcfce7}
.card.amber{background:#fffbeb;border-color:#fde68a}.card.amber .ico{background:#fef3c7}
.card.purple{background:#faf5ff;border-color:#e9d5ff}.card.purple .ico{background:#f3e8ff}
.card.blue{background:#f5f9ff;border-color:#bfdbfe}.card.blue .ico{background:#dbeafe}
.steps{display:grid;gap:12px}
.step{display:grid;grid-template-columns:52px 1fr;gap:14px;align-items:start;background:#fff;border:1px solid var(--line);border-radius:18px;padding:16px 18px;box-shadow:0 6px 18px -16px #0f172a44}
.num{width:42px;height:42px;border-radius:13px;background:var(--ink);color:#fff;display:flex;align-items:center;justify-content:center;font-weight:800;font-size:17px}
.step h3{margin:2px 0 4px;font-size:17px;letter-spacing:-.01em}
.step p{margin:0;color:var(--muted);font-size:14.5px}
.step.blue .num{background:linear-gradient(135deg,#2563eb,#1d4ed8);box-shadow:0 6px 14px -6px #2563eb99}
.step.red .num{background:linear-gradient(135deg,#ef4444,#b91c1c);box-shadow:0 6px 14px -6px #dc262699}
.step.amber .num{background:linear-gradient(135deg,#f59e0b,#b45309);box-shadow:0 6px 14px -6px #d9770699}
.step.green .num{background:linear-gradient(135deg,#22c55e,#15803d);box-shadow:0 6px 14px -6px #16a34a99}
.flow{display:grid;grid-template-columns:1fr auto 1fr auto 1fr;gap:10px;align-items:stretch}
.flow .box{background:#fff;border:1px solid var(--line);border-radius:18px;padding:18px;text-align:center;box-shadow:0 6px 18px -16px #0f172a44}
.flow .box .ico{font-size:24px;margin-bottom:6px}
.flow h3{font-size:16px;margin:0 0 4px}
.flow .arrow{display:flex;align-items:center;font-size:26px;color:#94a3b8}
.flow p{margin:6px 0 8px;font-size:13px;color:var(--muted)}
.badge{display:inline-block;border-radius:999px;padding:3px 11px;font-size:11.5px;font-weight:800}
.badge.red{background:#fee2e2;color:#b91c1c}.badge.amber{background:#fef3c7;color:#b45309}.badge.green{background:#dcfce7;color:#15803d}
.proof{display:grid;grid-template-columns:1.35fr 1fr;gap:16px;align-items:stretch}
.bars{background:#fff;border:1px solid var(--line);border-radius:20px;padding:20px 22px;box-shadow:0 8px 24px -20px #0f172a55}
.bar{display:grid;grid-template-columns:142px 1fr 82px;gap:10px;align-items:center;margin:8px 0;font-size:14px}
.track{background:#eef2f7;border-radius:999px;height:20px;overflow:hidden}
.fill{height:100%;border-radius:999px;background:linear-gradient(90deg,#3b82f6,#2563eb)}
.fill.green{background:linear-gradient(90deg,#4ade80,#16a34a)}.fill.gray{background:linear-gradient(90deg,#cbd5e1,#94a3b8)}.fill.red{background:linear-gradient(90deg,#f87171,#dc2626)}
.bar .val{font-weight:800;text-align:right;font-variant-numeric:tabular-nums}
.note{font-size:13px;color:var(--muted);margin:10px 0 0}
.proofbox{background:linear-gradient(160deg,#f0fdf4,#ffffff);border:1px solid #bbf7d0;border-radius:20px;padding:20px 22px;display:flex;flex-direction:column;justify-content:center}
.proofbox .big{font-size:38px;font-weight:800;letter-spacing:-.03em;color:#15803d;line-height:1.05}
.proofbox p{font-size:14px;margin:6px 0 0;color:#3f6212}
.proofbox .sub{font-size:12px;color:#4d7c0f;text-transform:uppercase;letter-spacing:.08em;font-weight:800}
.three{display:grid;gap:14px;grid-template-columns:repeat(auto-fit,minmax(240px,1fr))}
.three .card{padding:16px}
.three .card p{color:var(--ink);font-size:14px;margin:6px 0 0}
details{background:#fff;border:1px solid var(--line);border-radius:14px;padding:14px 18px;margin:10px 0}
details summary{cursor:pointer;font-weight:700;font-size:14.5px;list-style:none}
details summary::-webkit-details-marker{display:none}
details summary:before{content:'＋';display:inline-block;width:22px;color:var(--blue);font-weight:800}
details[open] summary:before{content:'－'}
details p,details li{font-size:14px;color:#475569}
details ol{margin:8px 0 0;padding-left:20px}
details li{margin:0 0 8px}
.timeline li{padding-left:4px}
.tag{display:inline-block;background:#eef2ff;color:#3730a3;border-radius:6px;padding:1px 7px;font-size:11px;font-weight:800;margin-right:6px}
a{color:var(--blue);text-decoration:none;font-weight:600}a:hover{text-decoration:underline}
.footer{margin-top:40px;color:var(--muted);font-size:12.5px;text-align:center}
@media(max-width:760px){.hero{padding:30px 24px 26px;border-radius:20px}.hero h1{font-size:31px}.proof{grid-template-columns:1fr}.flow{grid-template-columns:1fr}.flow .arrow{transform:rotate(90deg);justify-content:center}h2{font-size:23px}}
"""


def bar(label, pct, val, cls=""):
    return (f"<div class='bar'><span>{label}</span><div class='track'>"
            f"<div class='fill {cls}' style='width:{pct:.1f}%'></div></div>"
            f"<span class='val'>{val}</span></div>")


def icon_box(icon, label, big, body, cls):
    return (f"<div class='card {cls}'><div class='ico'>{icon}</div><div class='lab'>{label}</div>"
            f"<div class='big'>{big}</div><p>{body}</p></div>")


def main():
    h = [f"<!doctype html><html><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'>"
         f"<title>What we learned — simple research story</title><style>{CSS}</style></head><body><div class='wrap'>"]
    h.append("<div class='hero'><div class='kicker'>🧪 Research story · LLM Test Harness · Dec 2026</div>"
             "<h1>Can skills and fine-tuning make local models better code reviewers?</h1>"
             "<p>Short answer: hand-written prompt guides did not work. Teaching a 4B model with verified examples did.</p>"
             "<div class='pills'>"
             "<span class='pill bad'><span class='dot'></span><b>Prompt guide:</b> no gain</span>"
             "<span class='pill warn'><span class='dot'></span><b>Rule prompts:</b> +10 pp, unconfirmed</span>"
             "<span class='pill good'><span class='dot'></span><b>Fine-tune:</b> 24% → 31%</span>"
             "</div></div>")

    h.append("<div class='bottomline'><div class='ico'>✅</div><div><div class='cap'>The one thing to remember</div>"
             "<p>Fine-tuning Qwen3.5-4B on <b>500 examples with exact verified answers</b> raised accuracy on <b>240 unseen questions</b> "
             "from <b>24% to 31%</b> — stable across 3 training runs (all p&lt;.05). A control trained on wrong answers collapsed to <b>1%</b>. "
             "Prompt guides never helped.</p></div></div>")

    h.append("<div class='sect'><div class='kicker'>Headline results</div><h2>Four numbers that tell the story</h2>")
    h.append("<div class='grid'>"
             + icon_box("🚫", "Review guide", "No gain",
                        "ThinkingCap went 55→50 / 60 exact. NemoChonk 60→59. Advice made it worse or neutral.", "red")
             + icon_box("🧩", "Best prompt rule", "+10 pp",
                        "Improved a hard CRUXEval slice, but was never confirmed on a fresh sealed set.", "amber")
             + icon_box("⚡", "4B fine-tune (proved)", "24% → 31%",
                        "240 unseen questions, +7.5 pp, 3 seeds all p&lt;.05, ~2.5 min training.", "green")
             + icon_box("🛡️", "Wrong-answer control", "1.25%",
                        "Same training with shuffled answers collapses. Correct supervision is what matters.", "purple")
             + "</div></div>")

    h.append("<div class='sect'><div class='kicker'>How it happened</div><h2>The story in 5 steps</h2><div class='steps'>")
    steps = [
        ("blue", "We started with a simple question: do prompt &quot;skills&quot; help?",
         "Earlier small-model reasoning prompts looked only weakly positive and were never confirmed. We switched to a cleaner test: real bug review."),
        ("red", "We built a frozen bug-review test and ran local models on it",
         "Review Bench v1: 5 bug families × 3 candidates (buggy, half-fixed, healthy) × 6 yes/no probes. Each model reviewed with and without a skill guide for 4 matched rounds."),
        ("red", "Result: the guide did not help",
         "It lowered ThinkingCap and added a contradiction on NemoChonk. Models never auto-loaded a skill (0/4). Swift hit token limits 7/8 times."),
        ("amber", "We tried tiny rule prompts and a sealed test",
         "The best rule bundle gained +10 pp on an external CRUXEval slice (sham-controlled) but the sealed Review Bench test failed badly (57/120 vs 112/120). Prompt gains plateaued."),
        ("green", "Pivot: teach with verified answers, not more prompt words",
         "QLoRA on Qwen3.5-4B with 500 oracle-checked examples: 23.75% → 31.25% on 240 unseen CRUXEval questions (+7.5 pp), 3 seeds all significant, wrong-answer sham 1.25%."),
    ]
    for i, (cls, title, body) in enumerate(steps, 1):
        h.append(f"<div class='step {cls}'><div class='num'>{i}</div>"
                 f"<div><h3>{title}</h3><p>{body}</p></div></div>")
    h.append("</div></div>")

    h.append("<div class='sect'><div class='kicker'>Hypothesis evolution</div><h2>How our belief changed</h2><div class='flow'>"
             "<div class='box'><div class='ico'>🧭</div><h3>Skill prompts help?</h3>"
             "<p>Guide never helped; skill discovery never fired.</p><span class='badge red'>Rejected</span></div>"
             "<div class='arrow'>→</div>"
             "<div class='box'><div class='ico'>🧩</div><h3>Short constraint rules?</h3>"
             "<p>+10 pp on one external slice; no sealed proof; stacking stopped working.</p><span class='badge amber'>Promising, unconfirmed</span></div>"
             "<div class='arrow'>→</div>"
             "<div class='box'><div class='ico'>⚡</div><h3>Verified-data fine-tuning?</h3>"
             "<p>3 seeds, 240 unseen items, sham control — stable prompt-free gain.</p><span class='badge green'>Proved (CRUXEval)</span></div>"
             "</div></div>")

    h.append("<div class='sect'><div class='kicker'>Proof</div><h2>What is proved right now</h2><div class='proof'>")
    h.append("<div class='bars'>"
             + bar("Base Qwen3.5-4B", 23.75, "23.75%", "gray")
             + bar("QLoRA seed 0", 31.25, "31.25%", "green")
             + bar("QLoRA seed 1", 30.00, "30.00%", "green")
             + bar("QLoRA seed 2", 32.50, "32.50%", "green")
             + bar("Wrong-target sham", 1.25, "1.25%", "red")
             + "<p class='note'>Exact accuracy on 240 held-out CRUXEval questions, prompt-free, greedy decoding. "
               "Baseline 57/240; QLoRA 72–78/240; sham 3/240. Each seed beats base with paired McNemar p&lt;.05.</p></div>")
    h.append("<div class='proofbox'><div class='sub'>Proved on held-out CRUXEval</div>"
             "<div class='big'>+7.5 pp</div>"
             "<p>Verified supervision moves the 4B model. Wrong supervision destroys it. "
             "Still to prove: a fresh private task family, 27B quality, RL.</p></div></div></div>")

    h.append("<div class='sect'><div class='kicker'>Open questions</div><h2>What we don't know yet</h2><div class='three'>"
             "<div class='card blue'><div class='ico'>🎯</div><div class='lab'>Scope</div>"
             "<p>Only one public benchmark (CRUXEval) and one model size. We need a fresh, private task family with its own executable answers.</p></div>"
             "<div class='card blue'><div class='ico'>🏔️</div><div class='lab'>Bigger models</div>"
             "<p>27B QLoRA works technically (3.5 s/step), but we haven't proved a quality gain on it yet.</p></div>"
             "<div class='card blue'><div class='ico'>🔁</div><div class='lab'>RL</div>"
             "<p>Only supervised fine-tuning was tested. Reinforcement learning comes after a clean SFT gain on fresh data.</p></div>"
             "</div></div>")

    h.append("<div class='sect'><div class='kicker'>The three tests</div><h2>What each benchmark actually is</h2><div class='three'>"
             "<div class='card'><div class='ico'>🧪</div><div class='lab'>Review Bench v1</div>"
             "<p>A bug-review quiz: 5 bug families × 3 candidate descriptions × 6 yes/no tests. Model says PASS/FAIL, predicts all 6 outcomes, gives a short reason. 15 rows per round.</p></div>"
             "<div class='card'><div class='ico'>⚙️</div><div class='lab'>RB3 executable oracle</div>"
             "<p>Tiny real Python functions (locks, retries, timestamps, configs). The answer key is produced by running the code on 6 probes. 40 families = 120 sealed rows.</p></div>"
             "<div class='card'><div class='ico'>🐍</div><div class='lab'>CRUXEval</div>"
             "<p>Predict what a short Python function returns for a given input. 800 items; trained on 500, tested on 240 held-out items. Exact literal match.</p></div>"
             "</div></div>")

    h.append("<div class='sect'><div class='kicker'>More detail</div><h2>Click to expand</h2>")
    h.append("<details><summary>What a Review Bench case actually looks like</summary>"
             "<p><b>Policy (family U):</b> accept only a JSON integer 1–100; range checked after parsing; lax mode converts true→1, numeric strings and whole floats; strict mode only integers.</p>"
             "<p><b>Six probes:</b> <code>true</code>, <code>1</code>, <code>\"1\"</code>, <code>0</code>, <code>1.0</code>, <code>2</code> (printed shuffled each round).</p>"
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
    h.append("</div><div class='footer'>Generated from frozen receipts/JSONs · LLM Test Harness · see linked sheets for raw detail</div></div></body></html>")
    out = Path(__file__).with_name("research-story.html")
    out.write_text("\n".join(h))
    print("wrote", out)


if __name__ == "__main__":
    main()
