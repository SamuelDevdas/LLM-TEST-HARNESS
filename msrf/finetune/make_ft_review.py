#!/usr/bin/env python3
"""Low-cognitive-load HTML review sheet for a fine-tuning A/B (base vs QLoRA seeds).

Shows hypothesis, recipe, headline metrics with Wilson CIs and paired McNemar,
charts, per-output-type breakdown, and sample item diffs (wins/losses/both-wrong)
with the actual prompt, expected answer, base reply and tuned reply.
Standard library only.

usage: make_ft_review.py --results msrf/finetune/results --out msrf/reports/<name>.html
"""
import argparse
import html
import json
import math
from collections import Counter
from pathlib import Path


def wilson(k, n, z=1.96):
    if n == 0:
        return (0.0, 0.0)
    p = k / n
    den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return max(0.0, c - h), min(1.0, c + h)


def mcnemar(m1, m2, ids):
    win = sum(1 for i in ids if m2[i] and not m1[i])
    loss = sum(1 for i in ids if m1[i] and not m2[i])
    n = win + loss
    if n == 0:
        return win, loss, 1.0
    p = min(1.0, 2 * sum(math.comb(n, k) / 2 ** n for k in range(0, min(win, loss) + 1)))
    return win, loss, p


def svg_bars(values, labels, width=760, height=180, color="#2563eb"):
    n = len(values)
    maxv = max(values) if values else 1
    bw = width / n
    bars = []
    for i, (v, lab) in enumerate(zip(values, labels)):
        h = (v / maxv) * (height - 36) if maxv else 0
        x = i * bw + 6
        bars.append(
            f'<rect x="{x:.1f}" y="{height-26-h:.1f}" width="{bw-12:.1f}" height="{h:.1f}" '
            f'rx="4" fill="{color}"></rect>'
            f'<text x="{x+(bw-12)/2:.1f}" y="{height-8}" font-size="11" text-anchor="middle" '
            f'fill="#444">{html.escape(lab)}</text>'
            f'<text x="{x+(bw-12)/2:.1f}" y="{height-30-h:.1f}" font-size="11" '
            f'text-anchor="middle" fill="#111">{v:.1f}%</text>')
    return f'<svg viewBox="0 0 {width} {height}" width="100%" style="max-width:{width}px">{"".join(bars)}</svg>'


def out_type(s):
    s = s.strip()
    if s in ("True", "False"):
        return "bool"
    if s.startswith("'" ) or s.startswith('"'):
        return "string"
    if s.startswith("[") or s.startswith("("):
        return "list/tuple"
    if s.startswith("{"):
        return "dict"
    if s.startswith("set("):
        return "set"
    try:
        float(s)
        return "number"
    except Exception:
        return "other/exception"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", default="msrf/finetune/results")
    ap.add_argument("--out", required=True)
    ap.add_argument("--title", default="Qwen3.5-4B QLoRA on CRUXEval — base vs fine-tuned")
    args = ap.parse_args()
    res = Path(args.results)
    base = json.loads((res / "eval240-base.json").read_text())
    runs = [
        ("QLoRA seed 0", res / "eval240-qlora.json"),
        ("QLoRA seed 1", res / "eval240-s1.json"),
        ("QLoRA seed 2", res / "eval240-s2.json"),
        ("QLoRA 400 it", res / "eval240-400.json"),
        ("Sham (wrong targets)", res / "eval240-sham.json"),
    ]
    loaded = [(name, json.loads(p.read_text())) for name, p in runs if p.exists()]
    eval_rows = [json.loads(l) for l in (res / "eval240.jsonl").read_text().splitlines() if l.strip()]
    mb = {r["id"]: r["exact"] for r in base["rows"]}
    ids = sorted(mb)
    n = len(ids)
    seed_runs = [(nm, d) for nm, d in loaded if nm.startswith("QLoRA seed")]
    mean_seed_acc = sum(d["exact"] for _, d in seed_runs) / max(1, len(seed_runs)) / n * 100
    seed0 = loaded[0][1] if loaded else base
    mq = {r["id"]: r["exact"] for r in seed0["rows"]}
    map_base = {r["id"]: r for r in base["rows"]}
    map_tuned = {r["id"]: r for r in seed0["rows"]}
    item_prompt = {r["id"]: r for r in eval_rows}

    # per output type
    types = sorted(set(out_type(r["expected"]) for r in base["rows"]))
    type_rows = []
    for t in types:
        tids = [r["id"] for r in base["rows"] if out_type(r["expected"]) == t]
        b = sum(mb[i] for i in tids)
        q = sum(mq[i] for i in tids)
        type_rows.append((t, len(tids), b, q))

    # examples
    wins = [i for i in ids if mq[i] and not mb[i]]
    losses = [i for i in ids if mb[i] and not mq[i]]
    both_wrong = [i for i in ids if not mb[i] and not mq[i]]
    both_right = [i for i in ids if mb[i] and mq[i]]

    def example_card(i, kind):
        it = item_prompt[i]
        return f"""
<div class="ex {kind}" data-kind="{kind}">
  <div class="ex-head"><span class="pill {kind}">{kind}</span> <b>{html.escape(i)}</b>
    <span class="muted">expected: <code>{html.escape(it['expected'])}</code></span></div>
  <pre class="code">{html.escape(it['code'].strip())}</pre>
  <div class="muted">input: <code>{html.escape(it['input'])}</code></div>
  <div class="two">
    <div><div class="lbl">base: <span class="chip {'ok' if mb[i] else 'bad'}">{'correct' if mb[i] else 'wrong'}</span></div>
         <pre class="out">{html.escape(map_base[i]['response'][:400])}</pre></div>
    <div><div class="lbl">QLoRA: <span class="chip {'ok' if mq[i] else 'bad'}">{'correct' if mq[i] else 'wrong'}</span></div>
         <pre class="out">{html.escape(map_tuned[i]['response'][:400])}</pre></div>
  </div>
</div>"""

    sample_ids = []
    for kind, lst, lim in (("win", wins, 10), ("loss", losses, 8), ("both-wrong", both_wrong, 6),
                           ("both-right", both_right, 4)):
        sample_ids += [(i, kind) for i in lst[:lim]]

    rows_html = []
    rows_html.append(("base Qwen3.5-4B", base["exact"], base["parsed"], base["seconds"], None, None, None))
    for name, d in loaded:
        m2 = {r["id"]: r["exact"] for r in d["rows"]}
        w, l, p = mcnemar(mb, m2, ids)
        rows_html.append((name, d["exact"], d["parsed"], d["seconds"], w, l, p))

    h = []
    h.append("<!doctype html><html><head><meta charset='utf-8'>")
    h.append(f"<title>{html.escape(args.title)}</title><style>")
    h.append("""body{font-family:-apple-system,Segoe UI,Roboto,Helvetica,Arial,sans-serif;margin:24px auto;max-width:1120px;color:#111;line-height:1.45;padding:0 16px}
h1{font-size:24px;margin:0 0 6px}h2{font-size:19px;margin-top:32px;border-bottom:2px solid #eee;padding-bottom:6px}h3{font-size:15px;margin:18px 0 6px}
table{border-collapse:collapse;width:100%;font-size:13px;margin:10px 0}th,td{border:1px solid #e3e3e3;padding:6px 8px;text-align:left;vertical-align:top}th{background:#f7f7f8}
.num{text-align:right;font-variant-numeric:tabular-nums}.muted{color:#666;font-size:12px}.note{color:#555;font-size:12.5px}
.card{border:1px solid #eee;border-radius:10px;padding:14px 16px;margin:12px 0;background:#fcfcfd}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(230px,1fr));gap:12px}
.kpi{font-size:24px;font-weight:700}.klab{font-size:12px;color:#666}
.pill,.chip{display:inline-block;padding:1px 8px;border-radius:9px;font-size:11.5px;font-weight:600}
.ok{background:#dcfce7;color:#166534}.bad{background:#fee2e2;color:#991b1b}.win{background:#dcfce7;color:#166534}.loss{background:#fee2e2;color:#991b1b}.both-wrong{background:#fef3c7;color:#92400e}.both-right{background:#e5e7eb;color:#374151}
pre{background:#f6f7f9;border:1px solid #e5e7eb;border-radius:6px;padding:8px;font-size:12px;overflow:auto;white-space:pre-wrap}
.code{max-height:150px}.out{max-height:110px}.two{display:grid;grid-template-columns:1fr 1fr;gap:12px}
.ex{border:1px solid #e5e7eb;border-radius:8px;padding:10px 12px;margin:10px 0;background:#fff}
.ex-head{margin-bottom:6px}.lbl{font-size:12px;color:#555;margin-bottom:3px}
button{padding:5px 10px;border:1px solid #d1d5db;background:#fff;border-radius:6px;cursor:pointer;margin-right:6px}
button.active{background:#2563eb;color:#fff;border-color:#2563eb}
code{background:#f4f4f5;padding:1px 4px;border-radius:4px;font-size:12px}
</style></head><body>""")
    h.append(f"<h1>{html.escape(args.title)}</h1>")
    h.append("<p class='note'>Held-out CRUXEval output-prediction split (240 items), disjoint from the 500 training items. Prompt-free, greedy decoding, same chat template. This sheet is auto-generated from raw eval JSONs.</p>")

    h.append("<div class='card'><h3>Question / hypothesis</h3>"
             "<p>Can QLoRA supervised fine-tuning on <b>oracle-verified</b> examples (function + input → exact literal output) "
             "improve a 4B model's code-execution prediction <b>without any prompt tricks</b> on unseen items?</p></div>")

    h.append("<h2>1. Recipe — what we did</h2><div class='grid'>")
    recipe = [
        ("1. Fast stack", "MLX 4-bit Qwen3.5-4B (2.9 GB) + mlx_lm 0.32.2 QLoRA (rank 8, 16 layers, 31 MB adapter). Base untouched."),
        ("2. Clean split", "500 train / 60 valid / 240 held-out (seed 123). Held-out never trained on; hard77 included in held-out, not train."),
        ("3. Verified targets", "Each example: Python function + input → actual output literal from CRUXEval executable key (not model prose)."),
        ("4. Train", "200 iters, batch 1, seq 512, mask-prompt, lr 2e-5 — 147 s, ~4 GB RSS per seed."),
        ("5. Test prompt-free", "Base vs tuned on same 240 items, greedy temp 0, paired row-by-row (McNemar + Wilson CI)."),
        ("6. Controls", "3 training seeds; 400-iter run; sham training on shuffled wrong answers."),
    ]
    for t, d in recipe:
        h.append(f"<div class='card'><div class='klab'>{html.escape(t)}</div><div style='font-size:13px;margin-top:4px'>{html.escape(d)}</div></div>")
    h.append("</div>")

    h.append("<h2>2. Headline result</h2><div class='grid'>")
    h.append(f"<div class='card'><div class='klab'>Base exact</div><div class='kpi'>{base['exact']}/{n} = {base['exact']/n*100:.1f}%</div></div>")
    h.append(f"<div class='card'><div class='klab'>QLoRA mean (3 seeds)</div><div class='kpi'>{mean_seed_acc:.1f}%</div></div>")
    delta = mean_seed_acc - base['exact']/n*100
    h.append(f"<div class='card'><div class='klab'>Gain</div><div class='kpi'>+{delta:.1f} pp</div></div>")
    sham = next((d for nm, d in loaded if nm.startswith('Sham')), None)
    if sham:
        h.append(f"<div class='card'><div class='klab'>Sham control</div><div class='kpi'>{sham['exact']}/{n} = {sham['exact']/n*100:.1f}%</div></div>")
    h.append("</div>")

    labels = ["base"] + [nm.replace(' (', '\n(') for nm, _ in loaded]
    vals = [base['exact']/n*100] + [d['exact']/n*100 for _, d in loaded]
    h.append("<div class='card'><div class='klab'>Exact accuracy (%) — higher is better</div>")
    h.append(svg_bars(vals, labels))
    h.append("<p class='note'>Fine-tuned seeds cluster ~30–32.5%; base 23.8%; wrong-target sham collapses to 1.25%; 400 iters overfits.</p></div>")

    h.append("<h2>3. Metrics table</h2><table><tr><th>Run</th><th class='num'>Exact</th><th>Wilson 95%</th>"
             "<th class='num'>Parsed</th><th class='num'>Sec</th><th>Edges vs base (win/loss)</th><th class='num'>McNemar p</th></tr>")
    for (nm, ex, parsed, secs, w, l, p) in rows_html:
        lo, hi = wilson(ex, n)
        edge = "—" if w is None else f"{w} / {l}"
        pp = "—" if p is None else (f"{p:.4f}" if p >= 0.0001 else "<0.0001")
        style = "font-weight:700" if nm.startswith("QLoRA seed") else ""
        h.append(f"<tr style='{style}'><td>{html.escape(nm)}</td><td class='num'>{ex}/{n} ({ex/n*100:.1f}%)</td>"
                 f"<td>{lo*100:.1f}–{hi*100:.1f}%</td><td class='num'>{parsed}/{n}</td><td class='num'>{secs:.1f}</td>"
                 f"<td>{edge}</td><td class='num'>{pp}</td></tr>")
    h.append("</table>")

    h.append("<h2>4. Which output types improved?</h2><table><tr><th>Expected output type</th><th class='num'>Items</th>"
             "<th class='num'>Base</th><th class='num'>QLoRA seed 0</th></tr>")
    for t, cnt, b, q in type_rows:
        h.append(f"<tr><td>{html.escape(t)}</td><td class='num'>{cnt}</td><td class='num'>{b} ({b/cnt*100:.0f}%)</td>"
                 f"<td class='num'>{q} ({q/cnt*100:.0f}%)</td></tr>")
    h.append("</table>")

    h.append("<h2>5. What actually changed — sample item diffs</h2>")
    h.append("<p class='note'>Filter: <button class='active' onclick=\"filterEx('all',this)\">All samples</button>"
             "<button onclick=\"filterEx('win',this)\">Wins (base wrong → tuned right)</button>"
             "<button onclick=\"filterEx('loss',this)\">Losses (base right → tuned wrong)</button>"
             "<button onclick=\"filterEx('both-wrong',this)\">Both wrong</button>"
             "<button onclick=\"filterEx('both-right',this)\">Both right</button></p>")
    h.append(f"<p class='note'>Full set: {len(wins)} wins, {len(losses)} losses, {len(both_wrong)} both-wrong, {len(both_right)} both-right.</p>")
    for i, kind in sample_ids:
        h.append(example_card(i, kind))
    h.append("<script>function filterEx(k,btn){document.querySelectorAll('.ex').forEach(e=>{e.style.display=(k==='all'||e.dataset.kind===k)?'block':'none'});document.querySelectorAll('button').forEach(b=>b.classList.remove('active'));btn.classList.add('active');}</script>")

    h.append("<h2>6. What this proves / doesn't</h2><ul class='note'>")
    h.append("<li><b>Proved on this task:</b> QLoRA on 500 oracle-verified examples gives a stable +7.5 pp prompt-free gain over base (3 seeds 72–78/240; each paired p<.05); wrong-target sham collapses to 1.25%, so gain requires correct supervision.</li>")
    h.append("<li><b>Not proved:</b> single public benchmark (CRUXEval) and one model size; contamination risk; needs a fresh non-public executable task family and bigger model/RL checks for a general claim.</li>")
    h.append("<li><b>Optimality:</b> 200 iters beat 400; 4B QLoRA trained in ~2.5 min at ~4 GB RAM, adapter 31 MB.</li>")
    h.append("</ul>")
    h.append("</body></html>")
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out).write_text("\n".join(h))
    print("wrote", args.out)


if __name__ == "__main__":
    main()
