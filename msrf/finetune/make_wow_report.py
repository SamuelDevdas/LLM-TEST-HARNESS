#!/usr/bin/env python3
"""Render real-world wow-case HTML from final fresh confirmation results."""
import argparse, html, json, difflib
from pathlib import Path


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
    def load(p):
        return {x['id']: x for x in json.loads(Path(p).read_text())['rows']}
    base = load(args.base); seeds = {k: load(getattr(args, k)) for k in ('s0', 's1', 's2')}
    ids = sorted(rows)
    fa = [i for i in ids if rows[i]['expected'] == 'FAIL' and base[i]['normalized'] == 'PASS']
    caught = [i for i in fa if sum(seeds[n][i]['exact'] for n in seeds) >= 2]
    byfn = {}
    for i in caught:
        byfn.setdefault(rows[i]['function'], []).append(i)
    cards = []
    notes = {
        '_mcmf_ref': 'Capacity field e[1] changed to e[0]; solver hangs/corrupts on valid graph',
        'parse_response': 'Parser reads last line instead of first; valid FAIL [3] becomes INVALID',
        'text_of': 'Trace auditor key content -> tnetnoc; trace audit silently goes blank',
        'tool_registry': 'namespace -> ecapseman; namespace aliases silently dropped',
        'compact_runs': 'Metric s_per_item renamed meti_rep_s; latency silently disappears from registry',
        'bar': 'Default CSS class changed from empty to x; report HTML silently changes',
    }
    for fn, ids_fn in sorted(byfn.items()):
        i = ids_fn[0]; r = rows[i]
        diff = '\n'.join(difflib.unified_diff(r['original'].splitlines(), r['patched'].splitlines(), lineterm='', n=1))
        # representative single change line for short diff
        cards.append(f"""
<div class='card'>
 <div><span class='pill'>{html.escape(fn)}</span> <span class='muted'>{html.escape(i)} · caught by {sum(1 for n in seeds if seeds[n][i]['exact'])}/3 seeds</span></div>
 <p><b>{html.escape(notes.get(fn, 'behavior-changing patch'))}</b></p>
 <div class='two'><div><div class='lbl'>base response</div><pre>{html.escape(base[i]['response'])}</pre></div>
 <div><div class='lbl'>QLoRA seed0 response</div><pre>{html.escape(seeds['s0'][i]['response'])}</pre></div></div>
 <div class='lbl'>patch diff (excerpt)</div><pre class='diff'>{html.escape(diff[:2200])}</pre>
 <div class='muted'>Expected: FAIL · hidden probe witness exists · base false approval caught by ≥2/3 QLoRA seeds</div>
</div>""")
    doc = f"""<!doctype html><html><head><meta charset='utf-8'><title>Real-world wow cases — QLoRA catches unsafe repo patches</title>
<style>body{{font-family:-apple-system,Segoe UI,Roboto,Arial,sans-serif;max-width:1100px;margin:24px auto;padding:0 16px;color:#111;line-height:1.45}}
h1{{font-size:24px}} .muted{{color:#666;font-size:12px}} .card{{border:1px solid #e5e7eb;border-radius:10px;padding:14px 16px;margin:12px 0;background:#fcfcfd}}
.pill{{display:inline-block;padding:2px 8px;border-radius:9px;background:#fee2e2;color:#991b1b;font-weight:700;font-size:12px}}
.kpi{{font-size:26px;font-weight:700}} .grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:10px}} .kbox{{border:1px solid #e5e7eb;border-radius:10px;padding:12px}}
.two{{display:grid;grid-template-columns:1fr 1fr;gap:10px}} pre{{background:#f6f7f9;border:1px solid #e5e7eb;border-radius:6px;padding:8px;font-size:12px;white-space:pre-wrap;max-height:260px;overflow:auto}}
.lbl{{font-size:11px;color:#555;margin:6px 0 2px}} code{{background:#f4f4f5;padding:1px 4px;border-radius:4px}}</style></head><body>
<h1>Real-world wow cases — QLoRA catches unsafe repo patches base approves</h1>
<p class="muted">Fresh untouched 65-task real-repo suite (actual repository utility functions; hidden executable probes). Base 4B approved 31/41 broken patches (75.6% false approvals). Clean QLoRA caught 29/31 of those by ≥2/3 seeds (25/31 by all 3; seed0 30/31). Mean QLoRA false approvals 7.3%.</p>
<div class='grid'>
 <div class='kbox'><div class='kpi'>31/41</div><div class='muted'>base false approvals (broken patches approved)</div></div>
 <div class='kbox'><div class='kpi'>29/31</div><div class='muted'>base false approvals caught by ≥2/3 QLoRA seeds</div></div>
 <div class='kbox'><div class='kpi'>92.8%</div><div class='muted'>QLoRA mean exact vs base 52.3% (fresh 65)</div></div>
 <div class='kbox'><div class='kpi'>7.3%</div><div class='muted'>QLoRA mean false approvals vs base 75.6%</div></div>
</div>
<p>Each card below shows one concrete broken real-repo patch that the base model approved, while clean QLoRA rejected it. Full stats: <code>REAL-REVIEW-PILOT.md</code>, <code>REAL-WORLD-USE-CASES.md</code>, review sheet <code>real-repo-final-confirmation.html</code>.</p>
{''.join(cards)}
<p class="muted">Claim-ready internal result; external/public claim remains human-gated. 27B QLoRA screen running separately.</p>
</body></html>"""
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out).write_text(doc)
    print('wrote', args.out, 'cases', len(cards))


if __name__ == '__main__':
    main()
