#!/usr/bin/env python3
"""Render a plain-language gallery of a PatchReview task set."""
import argparse, html, json
from collections import Counter
from pathlib import Path


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--tasks', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--title', default='PatchReview v4 witness set')
    ap.add_argument('--baseline', default=None, help='optional witness eval JSON')
    args = ap.parse_args()
    rows = [json.loads(l) for l in Path(args.tasks).read_text().splitlines() if l.strip()]
    byfn = Counter(r['function'] for r in rows)
    bylab = Counter(r['expected'] for r in rows)
    eval_summary = ''
    if args.baseline and Path(args.baseline).exists():
        b = json.loads(Path(args.baseline).read_text())
        eval_summary = (f"<div class='card'><b>Base Qwen3.5-4B baseline:</b> graded "
                        f"<b>{b['graded_score']*100:.1f}%</b> · exact witness {b['accuracy']*100:.1f}% · "
                        f"verdict {b['verdict_accuracy']*100:.1f}% · valid witnesses "
                        f"{b['witness_valid_count']}/{b['fail_total']}.</div>")
    cards = []
    for r in rows:
        bag = 'pass' if r['expected'] == 'PASS' else 'fail'
        w = ''
        if r.get('witness'):
            w = f"<div class='muted'>builder witness: <code>{html.escape(str(r['witness'].get('input')))}</code></div>"
        cards.append(f"""
<div class='task {bag}' data-label='{r['expected']}' data-fn='{html.escape(r['function'])}'>
 <div class='thead'><span class='pill {bag}'>{r['expected']}</span> <b>{html.escape(r['function'])}</b>
 <span class='muted'>{html.escape(r['id'])}</span></div>
 <div class='two'><div><div class='lbl'>original</div><pre>{html.escape(r['original'].strip())}</pre></div>
 <div><div class='lbl'>patched</div><pre>{html.escape(r['patched'].strip())}</pre></div></div>
 {w}
</div>""")
    fns = ''.join(f"<option value='{html.escape(f)}'>{html.escape(f)} ({n})</option>" for f, n in sorted(byfn.items()))
    doc = f"""<!doctype html><html><head><meta charset='utf-8'><title>{html.escape(args.title)}</title>
<style>
body{{font-family:-apple-system,Segoe UI,Roboto,Arial,sans-serif;max-width:1150px;margin:24px auto;padding:0 16px;color:#111;line-height:1.45}}
h1{{font-size:24px;margin-bottom:4px}} .muted{{color:#666;font-size:12px}} .card{{border:1px solid #e5e7eb;background:#fcfcfd;border-radius:10px;padding:12px 16px;margin:12px 0}}
.grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:10px}} .kpi{{font-size:24px;font-weight:700}} .klab{{font-size:12px;color:#666}}
.pill{{display:inline-block;padding:2px 8px;border-radius:9px;font-size:11px;font-weight:700}} .pass{{background:#dcfce7;color:#166534}} .fail{{background:#fee2e2;color:#991b1b}}
.two{{display:grid;grid-template-columns:1fr 1fr;gap:10px}} pre{{background:#f6f7f9;border:1px solid #e5e7eb;border-radius:6px;padding:8px;font-size:12px;overflow:auto;white-space:pre-wrap}}
.task{{border:1px solid #e5e7eb;border-radius:8px;padding:10px 12px;margin:10px 0;background:#fff}} .thead{{margin-bottom:6px}} .lbl{{font-size:11px;color:#555;margin-bottom:3px}}
select,button{{padding:5px 9px;margin-right:8px}} code{{background:#f4f4f5;padding:1px 4px;border-radius:4px}}
</style></head><body>
<h1>{html.escape(args.title)}</h1>
<p class='muted'>Frozen executable code-review tasks · labels computed by exhaustive finite-domain execution · function-disjoint split.</p>
<div class='grid'>
 <div class='card'><div class='kpi'>{len(rows)}</div><div class='klab'>tasks</div></div>
 <div class='card'><div class='kpi'>{bylab.get('FAIL',0)} / {bylab.get('PASS',0)}</div><div class='klab'>FAIL / PASS</div></div>
 <div class='card'><div class='kpi'>{len(byfn)}</div><div class='klab'>functions</div></div>
</div>
{eval_summary}
<div class='card'><b>How a task works.</b> The model reads a contract, a finite valid-input domain, the original function and the patched function. It replies <code>PASS</code> if the patch is identical on every valid input, otherwise <code>FAIL &lt;JSON list of positional arguments&gt;</code> with one executable witness. The oracle checks the whole domain; no LLM judge is used.</div>
<div class='card'><b>Per function:</b> {', '.join(f'{f}: {n}' for f,n in sorted(byfn.items()))}.</div>
<div style='margin:12px 0'>
<label>Filter labels <select id='lab' onchange='filt()'><option value=''>all</option><option value='FAIL'>FAIL</option><option value='PASS'>PASS</option></select></label>
<label>Function <select id='fn' onchange='filt()'><option value=''>all</option>{fns}</select></label>
<span id='count' class='muted'></span></div>
<div id='tasks'>{''.join(cards)}</div>
<script>
function filt(){{const l=document.getElementById('lab').value,f=document.getElementById('fn').value;let n=0;document.querySelectorAll('.task').forEach(e=>{{const ok=(!l||e.dataset.label===l)&&(!f||e.dataset.fn===f);e.style.display=ok?'':'none';if(ok)n++;}});document.getElementById('count').textContent=n+' shown';}}
filt();
</script></body></html>"""
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out).write_text(doc)
    print('wrote', args.out, len(rows))


if __name__ == '__main__':
    main()
