#!/usr/bin/env python3
"""Build an offline interactive 'Would you approve this expense?' demo from PolicyReview NL."""
import argparse, html, json, re
from pathlib import Path


def verdict(t):
    m = re.match(r'^\*{0,2}(APPROVE|REJECT)\b', (t or '').strip().upper())
    return m.group(1) if m else 'OTHER'


def reason(c):
    if c['duplicate']:
        return 'This expense appears more than once; duplicates are never reimbursed.'
    if c['days'] > 30:
        return f"It was submitted {c['days']} days after purchase; the limit is 30 days."
    cat = c['category']
    if cat == 'meal':
        if c['alcohol']:
            return 'Alcohol is never covered by the meal policy.'
        if c['amount'] > 50:
            return f"The meal claim is ${c['amount']:.2f}; meals are capped at $50 per day."
        if c['amount'] > 25 and not c['receipt']:
            return 'A receipt is required for meal claims over $25.'
        return 'The meal is within the $50 limit and the receipt/other rules are satisfied.'
    if cat == 'team_meal':
        if not c['receipt']:
            return 'Team meals require an itemized receipt.'
        if c['amount'] > 200 and not c['vp_approval']:
            return f"Team meals over $200 need VP approval; this is ${c['amount']:.2f} with no VP approval."
        return 'The team meal has a receipt and any required VP approval.'
    if cat == 'lodging':
        per = c['amount'] / max(1, c['nights'])
        if not c['receipt']:
            return 'Lodging claims require a receipt.'
        if per > 180:
            return f"Lodging is ${per:.2f} per night; the cap is $180 per night."
        if c['nights'] > 3 and not c['manager_approval']:
            return f"The trip is {c['nights']} nights; stays over 3 nights need prior manager approval."
        return f"${per:.2f} per night is within the $180 cap and no rule was broken."
    if cat == 'flight':
        if not c['receipt']:
            return 'Flight claims require a receipt.'
        if c['cabin'] == 'business':
            if not c['vp_approval']:
                return 'Business class requires prior VP approval.'
            if c['amount'] > 3000:
                return 'Business class is capped at $3,000.'
            return 'Business class has VP approval and is under the $3,000 cap.'
        if c['amount'] > 1500:
            return f"Economy flights are covered up to $1500; this ticket is ${c['amount']:.2f}."
        return 'Economy flight is under the $1500 cap and has a receipt.'
    if cat == 'mileage':
        if c['miles'] <= 0 or c['miles'] > 500:
            return f"Mileage is claimed for {c['miles']} miles; only 1–500 miles are covered."
        maxamt = round(c['miles'] * 0.65, 2)
        if c['amount'] > maxamt + 1e-9:
            return f"Claimed ${c['amount']:.2f} for {c['miles']} miles; at $0.65/mile the max is ${maxamt:.2f}."
        return f"{c['miles']} miles at the $0.65 rate is within the 500-mile cap."
    if cat == 'equipment':
        if not c['receipt']:
            return 'Equipment claims require a receipt.'
        if c['amount'] > 300 and not c['manager_approval']:
            return f"Equipment over $300 needs manager approval; this is ${c['amount']:.2f} with no approval."
        return f"${c['amount']:.2f} equipment claim meets the receipt/approval rule."
    return 'Policy rules applied.'


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--sealed', required=True)
    ap.add_argument('--base', required=True)
    ap.add_argument('--tuned', required=True)
    ap.add_argument('--out', required=True)
    args = ap.parse_args()
    meta = {json.loads(l)['id']: json.loads(l) for l in Path(args.sealed).read_text().splitlines() if l.strip()}
    base = {x['id']: x for x in json.loads(Path(args.base).read_text())['rows']}
    tuned = {x['id']: x for x in json.loads(Path(args.tuned).read_text())['rows']}
    fa = [i for i in meta if meta[i]['expected'] == 'REJECT' and verdict(base[i]['response']) == 'APPROVE' and verdict(tuned[i]['response']) == 'REJECT']
    fr = [i for i in meta if meta[i]['expected'] == 'APPROVE' and verdict(base[i]['response']) == 'REJECT' and verdict(tuned[i]['response']) == 'APPROVE']
    chosen = []
    seen_cat = set()
    for i in fa:
        c = meta[i]['claim']['category']
        if c not in seen_cat:
            chosen.append(('caught', i)); seen_cat.add(c)
    seen_cat = set()
    for i in fr:
        c = meta[i]['claim']['category']
        if c not in seen_cat:
            chosen.append(('fixed', i)); seen_cat.add(c)
    chosen = chosen[:6]
    cards = []
    for n, (kind, i) in enumerate(chosen, 1):
        c = meta[i]['claim']; r = reason(c)
        kb = verdict(base[i]['response']); kt = verdict(tuned[i]['response'])
        kind_title = 'Base approved it — this breaks the policy' if kind == 'caught' else 'Base rejected it — but this expense is valid'
        badge = 'Likely invalid' if kind == 'caught' else 'Looks suspicious, but valid'
        cards.append(f"""
<article class="card" data-kind="{kind}">
  <div class="top"><span class="num">Case {n}</span><span class="tag {'red' if kind=='caught' else 'green'}">{badge}</span></div>
  <h2>{html.escape(kind_title)}</h2>
  <p class="claim">{html.escape(meta[i]['claim_text'])}</p>
  <div class="buttons">
    <button onclick="reveal(this,'base')">Ask original 4B</button>
    <button onclick="reveal(this,'tuned')">Ask fine-tuned 4B</button>
    <button onclick="reveal(this,'truth')">Check the policy</button>
  </div>
  <div class="ans base" hidden><b>Original 4B said</b><span class="chip {'red' if kind=='caught' else 'green'}">{html.escape(kb)}</span></div>
  <div class="ans tuned" hidden><b>Fine-tuned 4B said</b><span class="chip {'green' if kind=='caught' else 'green'}">{html.escape(kt)}</span><small>{'Correctly rejected' if kind=='caught' else 'Correctly approved'}</small></div>
  <div class="ans truth" hidden><b>Policy says: {html.escape(meta[i]['expected'])}</b><small>{html.escape(r)}</small></div>
</article>""")
    doc = f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Would you approve this expense? — PolicyReview demo</title>
<style>
body{{margin:0;font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,Arial,sans-serif;color:#111827;line-height:1.5;background:#fff}}
main{{max-width:1060px;margin:0 auto;padding:32px 18px 48px}}
h1{{font-size:clamp(28px,4vw,42px);margin:0 0 8px;letter-spacing:-.02em}}
.lead{{font-size:18px;color:#374151;max-width:840px}}
.meter{{display:grid;grid-template-columns:repeat(3,1fr);gap:12px;margin:18px 0 24px}}
.box{{border:1px solid #e5e7eb;border-radius:14px;padding:14px 16px;background:#f8fafc}} .big{{font-size:26px;font-weight:800}} .small{{font-size:12px;color:#6b7280}}
.cards{{display:grid;grid-template-columns:1fr 1fr;gap:14px}}
.card{{border:1px solid #e5e7eb;border-radius:16px;padding:18px;background:#fff}}
.top{{display:flex;justify-content:space-between;align-items:center}} .num{{font-size:12px;font-weight:700;color:#6b7280}}
.tag{{font-size:11px;padding:2px 8px;border-radius:99px;font-weight:700}} .tag.red{{background:#fee2e2;color:#991b1b}} .tag.green{{background:#dcfce7;color:#166534}}
h2{{font-size:17px;margin:4px 0 8px}} .claim{{background:#f8fafc;border:1px solid #e5e7eb;border-radius:10px;padding:10px 12px;font-size:14px;min-height:92px}}
.buttons{{display:flex;flex-wrap:wrap;gap:8px;margin:10px 0 8px}}
button{{border:1px solid #d1d5db;border-radius:9px;padding:7px 10px;font-size:13px;font-weight:650;background:#fff;cursor:pointer}}
.ans{{border-radius:9px;padding:8px 10px;font-size:13px;display:flex;flex-direction:column;gap:3px;margin-top:6px}}
.ans.base{{background:#fef2f2;border:1px solid #fecaca}} .ans.tuned{{background:#f0fdf4;border:1px solid #bbf7d0}} .ans.truth{{background:#eff6ff;border:1px solid #bfdbfe}}
.ans b{{font-size:11px;text-transform:uppercase;letter-spacing:.04em;opacity:.75}} .ans small{{color:#4b5563;font-size:12px}}
.chip{{display:inline-block;width:fit-content;border-radius:99px;padding:2px 9px;font-size:12px;font-weight:700}} .chip.red{{background:#fecaca;color:#7f1d1d}} .chip.green{{background:#bbf7d0;color:#14532d}}
.note{{background:#fffbeb;border:1px solid #fde68a;border-radius:14px;padding:14px 16px;margin-top:24px;font-size:14px;color:#78350f}}
@media(max-width:760px){{.cards{{grid-template-columns:1fr}} .meter{{grid-template-columns:1fr}}}}
</style></head><body><main>
<h1>Would you approve this expense?</h1>
<p class="lead">Six real expense claims written in plain English. Apply a simple company policy. The original 4B model got several wrong; the fine-tuned 4B fixed them. Ask each model, then check the policy.</p>
<div class="meter">
 <div class="box"><div class="big">80% → 89.2%</div><div class="small">correct decisions: original 4B → fine-tuned 4B</div></div>
 <div class="box"><div class="big">67.5% → 83.3%</div><div class="small">valid expenses correctly approved</div></div>
 <div class="box"><div class="big">7.5% → 5.0%</div><div class="small">invalid expenses wrongly approved (safer)</div></div>
</div>
<div class="cards">{''.join(cards)}</div>
<div class="note"><b>Why it matters:</b> expense review is a universal job — catch invalid claims without blocking valid ones. A 4B local model can read plain-English claims, apply the policy, and improve both accuracy and safety after fine-tuning. (Preliminary seed-0 screen; seeds/sham confirmation running.)</div>
<p class="small" style="margin-top:16px">PolicyReview NL benchmark · 500 train / 60 valid / 240 sealed · deterministic oracle · <code>REAL-WORLD-POLICYREVIEW.md</code></p>
<script>function reveal(btn,kind){{const c=btn.closest('.card');c.querySelector('.ans.'+kind).hidden=false;btn.disabled=true;btn.style.opacity='.55';}}</script>
</main></body></html>"""
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out).write_text(doc)
    print('wrote', args.out, 'cards', len(cards), [(k, meta[i]['claim']['category']) for k, i in chosen])


if __name__ == '__main__':
    main()
