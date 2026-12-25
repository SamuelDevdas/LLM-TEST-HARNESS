#!/usr/bin/env python3
"""Build an offline interactive 'Would you merge this?' demo from final fresh results."""
import argparse, html, json
from pathlib import Path

STORIES = {
    '_mcmf_ref': (
        'A cost/scheduling calculator could hang',
        'The patch changed one internal field in a flow-planning algorithm. On a valid task the solver gets stuck instead of returning a result.',
        'The job hangs; a real workflow would stall or timeout.'),
    'parse_response': (
        'A result checker would discard valid answers',
        'The patch made the parser read the last line instead of the first. A valid “FAIL” reply is misread as malformed.',
        'Valid results would be thrown away or scored wrong.'),
    'text_of': (
        'An audit log would silently go blank',
        'A field name was typo-ed, so text extracted from recorded traces comes back empty.',
        'Investigation reports would look empty even though logs exist.'),
    'tool_registry': (
        'Tool routing could break',
        'A typo in the namespace check meant grouped tools lost their group name.',
        'Calls could be routed to the wrong tool or fail to find it.'),
    'compact_runs': (
        'Performance data would silently disappear',
        'A timing field was renamed in the experiment-record code.',
        'Reports keep working but quietly lose how long runs took.'),
    'bar': (
        'A report graphic would change without notice',
        'The patch changed the default styling class in the chart-bar generator.',
        'Dashboard visuals change silently; nobody gets warned.'),
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--sealed', required=True)
    ap.add_argument('--base', required=True)
    ap.add_argument('--s0', required=True)
    ap.add_argument('--s1', required=True)
    ap.add_argument('--s2', required=True)
    ap.add_argument('--out', required=True)
    args = ap.parse_args()
    rows = {json.loads(l)['id']: json.loads(l) for l in Path(args.sealed).read_text().splitlines() if l.strip()}
    def load(p): return {x['id']: x for x in json.loads(Path(p).read_text())['rows']}
    base = load(args.base); seeds = {k: load(getattr(args, k)) for k in ('s0', 's1', 's2')}
    ids = sorted(rows)
    fa = [i for i in ids if rows[i]['expected'] == 'FAIL' and base[i]['normalized'] == 'PASS']
    caught = [i for i in fa if sum(seeds[n][i]['exact'] for n in seeds) >= 2]
    chosen = []
    for fn in STORIES:
        ids_fn = [i for i in caught if rows[i]['function'] == fn]
        if ids_fn:
            chosen.append(ids_fn[0])
    cards = []
    for n, i in enumerate(chosen, 1):
        fn = rows[i]['function']
        title, what, consequence = STORIES[fn]
        base_resp = base[i]['normalized']
        s0_resp = seeds['s0'][i]['normalized']
        caught_n = sum(1 for k in seeds if seeds[k][i]['exact'])
        cards.append(f"""
<article class="card" data-id="{html.escape(i)}">
  <div class="topline"><span class="num">Case {n}</span><span class="tag">real repo function</span></div>
  <h2>{html.escape(title)}</h2>
  <p class="what">{html.escape(what)}</p>
  <div class="buttons">
    <button class="btn base" onclick="reveal(this,'base')">Ask original 4B</button>
    <button class="btn tuned" onclick="reveal(this,'tuned')">Ask fine-tuned 4B</button>
    <button class="btn truth" onclick="reveal(this,'truth')">Reveal hidden test</button>
  </div>
  <div class="answers">
    <div class="answer base" hidden><b>Original 4B said</b><span class="chip red">APPROVED as safe</span><small>The change would actually break behaviour.</small></div>
    <div class="answer tuned" hidden><b>Fine-tuned 4B said</b><span class="chip green">REJECTED — needs changes</span><small>Caught by {caught_n}/3 fine-tuned seeds.</small></div>
    <div class="answer truth" hidden><b>Hidden test result</b><span class="chip red">FAIL — change is broken</span><small>{html.escape(consequence)}</small></div>
  </div>
  <details><summary>What was the change? (technical detail)</summary><p><code>{html.escape(fn)}</code> · expected label <b>FAIL</b> · base response <code>{html.escape(base_resp)}</code> · fine-tuned seed0 response <code>{html.escape(s0_resp)}</code></p></details>
</article>""")
    doc = f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Would you merge this change? — interactive review demo</title>
<style>
:root{{--ink:#111827;--muted:#6b7280;--line:#e5e7eb;--bg:#f8fafc;--red:#b91c1c;--redbg:#fee2e2;--green:#166534;--greenbg:#dcfce7;--blue:#1d4ed8;--bluebg:#dbeafe}}
*{{box-sizing:border-box}} body{{margin:0;background:#fff;color:var(--ink);font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,Arial,sans-serif;line-height:1.5}}
main{{max-width:1060px;margin:0 auto;padding:32px 18px 48px}}
h1{{font-size:clamp(28px,4vw,42px);line-height:1.12;letter-spacing:-.02em;margin:0 0 8px}}
.lead{{font-size:18px;color:#374151;max-width:800px}}
.meterbox{{background:var(--bg);border:1px solid var(--line);border-radius:16px;padding:16px 18px;margin:18px 0 24px}}
.meter{{display:flex;gap:12px;flex-wrap:wrap}} .m{{flex:1;min-width:180px}} .m .big{{font-size:26px;font-weight:800}} .m .sub{{font-size:12px;color:var(--muted)}}
.cards{{display:grid;grid-template-columns:1fr 1fr;gap:14px}}
.card{{border:1px solid var(--line);border-radius:16px;padding:18px 18px 14px;background:#fff}}
.topline{{display:flex;justify-content:space-between;align-items:center;margin-bottom:4px}}
.num{{font-size:12px;font-weight:700;color:var(--muted)}} .tag{{font-size:11px;background:#f3f4f6;color:#374151;padding:2px 8px;border-radius:99px}}
h2{{font-size:18px;margin:4px 0 6px}} .what{{color:#374151;font-size:14px;margin:0 0 12px;min-height:50px}}
.buttons{{display:flex;gap:8px;flex-wrap:wrap}}
.btn{{border:1px solid #d1d5db;border-radius:10px;padding:8px 11px;font-size:13px;font-weight:650;cursor:pointer;background:#fff}}
.btn.base:hover{{background:var(--redbg);border-color:#fecaca}} .btn.tuned:hover{{background:var(--greenbg);border-color:#bbf7d0}} .btn.truth:hover{{background:var(--bluebg);border-color:#bfdbfe}}
.answers{{margin-top:10px;display:grid;gap:8px}}
.answer{{border-radius:10px;padding:9px 11px;font-size:13px;display:flex;flex-direction:column;gap:4px}}
.answer.base{{background:var(--redbg);border:1px solid #fecaca}} .answer.tuned{{background:var(--greenbg);border:1px solid #bbf7d0}} .answer.truth{{background:var(--bluebg);border:1px solid #bfdbfe}}
.answer b{{font-size:11px;text-transform:uppercase;letter-spacing:.04em;opacity:.75}} .answer small{{color:#4b5563;font-size:12px}}
.chip{{display:inline-block;width:fit-content;border-radius:99px;padding:3px 9px;font-size:12px;font-weight:700}} .chip.red{{background:#fecaca;color:#7f1d1d}} .chip.green{{background:#bbf7d0;color:#14532d}}
details{{margin-top:10px;color:var(--muted);font-size:12px}} summary{{cursor:pointer;color:#4b5563;font-weight:600}} code{{background:#f3f4f6;padding:1px 4px;border-radius:4px}}
.note{{background:#fffbeb;border:1px solid #fde68a;border-radius:14px;padding:14px 16px;margin:24px 0 0;color:#78350f;font-size:14px}}
@media(max-width:760px){{.cards{{grid-template-columns:1fr}}}}
</style></head><body><main>
<h1>Would you merge this change?</h1>
<p class="lead">Six real code changes from the project's own tools. Each one looks plausible — but all six are broken. Ask the original 4B model, the fine-tuned 4B model, then reveal the hidden test.</p>
<div class="meterbox"><div class="meter">
  <div class="m"><div class="big bad">31/41</div><div class="sub">broken patches the original 4B approved (75.6%)</div></div>
  <div class="m"><div class="big good">7.3%</div><div class="sub">broken patches the fine-tuned 4B approved (mean of 3 seeds)</div></div>
  <div class="m"><div class="big">52% → 93%</div><div class="sub">overall correct decisions, original → fine-tuned</div></div>
</div></div>
<p class="lead" style="font-size:15px">These are real repository utility patches (not made-up snippets); the hidden test suite is the judge. Click each button to reveal one answer at a time.</p>
<div class="cards">{''.join(cards)}</div>
<div class="note"><b>Why it matters:</b> the original 4B model approves unsafe real-world changes; after fine-tuning on verified examples, the same 4B model rejects almost all of them while matching a much larger 35B local model. The six cards above are among <b>29/31</b> base false approvals caught by at least 2/3 fine-tuned seeds.</div>
<p class="muted" style="font-size:12px;margin-top:16px">Offline static demo · fresh real-repo suite · details and raw data: <code>REAL-WORLD-USE-CASES.md</code>, <code>REAL-REVIEW-PILOT.md</code>, <code>real-world-wow-cases-plain.html</code>.</p>
</main>
<script>
function reveal(btn, kind) {{
  const card = btn.closest('.card');
  const answer = card.querySelector('.answer.' + kind);
  answer.hidden = false;
  btn.disabled = true;
  btn.style.opacity = '.55';
}}
</script>
</body></html>"""
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out).write_text(doc)
    print('wrote', args.out, 'cases', len(cards))


if __name__ == '__main__':
    main()
