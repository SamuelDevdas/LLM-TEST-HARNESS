#!/usr/bin/env python3
"""Build a low-cognitive-load HTML review sheet for two eval runs (A vs B).

Shows per item: expected answer, each side's extracted answer + pass/fail chips,
tokens/time, a line-level diff of the two raw outputs (what actually changed),
and collapsible full outputs. Filters: wins / losses / both wrong / both right.

usage: make_review.py --a base.json --b cand.json --dataset ds.json --out report.html
                       [--title "base vs v5 on val-hard40"] [--label-a base] [--label-b v5]
Regrades both files with current msrf/rl/rewards.py before rendering.
"""
from __future__ import annotations

import argparse
import difflib
import html
import importlib.util
import json
import math
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from msrf.eval.provenance import check_pair

REPO = Path(__file__).resolve().parents[2]


def load_rewards():
    spec = importlib.util.spec_from_file_location("rewards", REPO / "msrf/rl/rewards.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def wilson(k, n, z=1.96):
    if n == 0:
        return 0.0, 0.0
    p = k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return max(0.0, (c - h) / d), min(1.0, (c + h) / d)


def mcnemar(a, b):
    ids = sorted(set(a) & set(b))
    ao = sum(a[i] and not b[i] for i in ids)
    bo = sum(not a[i] and b[i] for i in ids)
    n = ao + bo
    if n == 0:
        return ao, bo, 1.0
    p = min(1.0, 2 * sum(math.comb(n, i) for i in range(min(ao, bo) + 1)) / 2 ** n)
    return ao, bo, p


def diff_html(a: str, b: str) -> tuple[str, int]:
    al = a.splitlines()
    bl = b.splitlines()
    sm = difflib.SequenceMatcher(None, al, bl)
    n_changes = sum(1 for tag, *_ in sm.get_opcodes() if tag != "equal")
    parts = []
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            for line in al[i1:i2][:400]:
                parts.append(html.escape(line))
        else:
            for line in al[i1:i2][:200]:
                parts.append(f'<del>- {html.escape(line)}</del>')
            for line in bl[j1:j2][:200]:
                parts.append(f'<ins>+ {html.escape(line)}</ins>')
    return "\n".join(parts[:1200]), n_changes


CSS = """
*{box-sizing:border-box}
body{font:14px/1.45 -apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif;max-width:1100px;margin:0 auto;padding:24px;color:#1d1d1f;background:#f7f7f8}
h1{font-size:22px;margin:0 0 4px}
.meta{color:#6b6b70;font-size:12.5px;margin:0 0 16px}
.summary{display:flex;gap:10px;flex-wrap:wrap;margin-bottom:12px}
.stat{background:#fff;border:1px solid #e2e2e6;border-radius:10px;padding:8px 12px;font-size:13px}
.stat b{font-size:16px}
.filters{display:flex;gap:8px;flex-wrap:wrap;margin:8px 0 16px}
button{font:inherit;border:1px solid #c9c9cf;background:#fff;border-radius:999px;padding:5px 12px;cursor:pointer}
button.on{background:#1d1d1f;color:#fff;border-color:#1d1d1f}
.card{background:#fff;border:1px solid #e2e2e6;border-radius:12px;padding:12px 14px;margin-bottom:10px}
.card.win{border-left:5px solid #18a058}
.card.loss{border-left:5px solid #d03050}
.card.bothwrong{border-left:5px solid #b0b0b8}
.card.bothright{border-left:5px solid #c9d8ce}
.hd{display:flex;gap:8px;align-items:center;flex-wrap:wrap;margin-bottom:6px}
.id{font-weight:600}
.cat{color:#6b6b70;font-size:12px}
.right{margin-left:auto;color:#6b6b70;font-size:12px}
.chip{display:inline-block;border-radius:6px;padding:1px 7px;font-size:12px;font-weight:600}
.chip.pass{background:#dcf5e7;color:#0b6b3a}
.chip.fail{background:#fde2e7;color:#9b1c34}
.chip.neutral{background:#eee}
.q{color:#3a3a3c;margin:4px 0 8px;font-size:13px;border-left:3px solid #e2e2e6;padding-left:8px}
.answers{display:flex;gap:18px;flex-wrap:wrap;font-size:13px;margin-bottom:6px}
.who{color:#6b6b70;margin-right:4px}
.ans{font-weight:600;font-family:ui-monospace,SFMono-Regular,Menlo,monospace}
details{margin-top:4px}
summary{cursor:pointer;font-size:12.5px;color:#4a4a52;user-select:none}
pre{font:12px/1.4 ui-monospace,SFMono-Regular,Menlo,monospace;white-space:pre-wrap;word-break:break-word;background:#fafafa;border:1px solid #ececf0;border-radius:8px;padding:8px 10px;max-height:420px;overflow:auto;margin:6px 0}
pre.diff del{background:#fde2e7;color:#8a1530;text-decoration:none;display:block}
pre.diff ins{background:#dcf5e7;color:#0b5a31;text-decoration:none;display:block}
.two{display:grid;grid-template-columns:1fr 1fr;gap:8px}
@media (max-width:800px){.two{grid-template-columns:1fr}}
.side-label{font-size:12px;color:#6b8b70;font-weight:600;margin:6px 0 2px}
.charts{display:flex;gap:16px;flex-wrap:wrap;margin:4px 0 14px}
.chart{background:#fff;border:1px solid #e2e2e6;border-radius:10px;padding:8px 12px}
.chart .cap{font-size:12px;color:#6b6b70;margin-top:2px}
"""


def _bar_row(label: str, value: float, vmax: float, color: str, extra: str = "") -> str:
    w = 0 if vmax <= 0 else max(2, 160 * value / vmax)
    return (f"<div style='display:flex;align-items:center;gap:6px;font-size:12px;margin:2px 0'>"
            f"<span style='width:64px;color:#6b6b70'>{html.escape(label)}</span>"
            f"<span style='display:inline-block;height:14px;width:{w:.0f}px;background:{color};border-radius:3px'></span>"
            f"<span>{html.escape(extra)}</span></div>")


def chart_pair(title: str, label_a: str, label_b: str, va: float, vb: float,
               fmt: str, caption: str) -> str:
    vmax = max(va, vb, 1e-9)
    return (f"<div class='chart'><b style='font-size:12.5px'>{html.escape(title)}</b>"
            + _bar_row(label_a, va, vmax, "#9aa0a6", fmt.format(va))
            + _bar_row(label_b, vb, vmax, "#2f6fed", fmt.format(vb))
            + f"<div class='cap'>{html.escape(caption)}</div></div>")

JS = """
function filt(k){
  document.querySelectorAll('.card').forEach(c=>{c.style.display=(k==='all'||c.dataset.kind===k)?'':'none'});
  document.querySelectorAll('button').forEach(b=>b.classList.toggle('on',b.dataset.f===k));
}
window.addEventListener('DOMContentLoaded',()=>{const b=document.querySelector('button[data-f="all"]');if(b)b.classList.add('on')});
"""


def chip(ok: bool, label: str) -> str:
    cls = "pass" if ok else "fail"
    mark = "✓" if ok else "✗"
    return f'<span class="chip {cls}">{html.escape(label)} {mark}</span>'


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--a", required=True)
    ap.add_argument("--b", required=True)
    ap.add_argument("--dataset", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--title", default="")
    ap.add_argument("--label-a", default="base")
    ap.add_argument("--label-b", default="candidate")
    ap.add_argument("--allow-legacy", action="store_true", help="allow missing run manifests (report will be marked unverified)")
    ap.add_argument("--max-tokens", type=int, default=None, help="cap for legacy result files without manifests")
    ap.add_argument("--allow-diff", action="append", default=[], help="explicitly allow one run-manifest field to differ")
    a = ap.parse_args()

    rw = load_rewards()
    ds_rows = json.load(open(a.dataset))
    if isinstance(ds_rows, dict):
        ds_rows = ds_rows.get("rows", ds_rows)
    ds = {r["id"]: r for r in ds_rows}

    def load(path):
        data = json.load(open(path))
        out = {}
        manifest = data.get('run_manifest') or {}
        cap = a.max_tokens or manifest.get('max_tokens')
        for r in data.get("rows", []):
            item = ds[r["id"]]
            res = rw.is_correct(r.get("out", ""), item["expected"], item["expected_type"], item["query"])
            is_capped = bool(r.get('capped') or r.get('finish_reason') == 'length'
                             or (cap and int(r.get('out_tokens', 0)) >= int(cap)))
            explicit = str(res.get('via', '')).startswith(('final_answer', 'boxed'))
            out[r["id"]] = {
                "ok": bool(res["pass_"]) and not (is_capped and not explicit), "capped": is_capped,
                "extracted": res["extracted"], "via": res["via"],
                "out": r.get("out", ""), "tokens": r.get("out_tokens", 0), "time": r.get("time_s", 0),
            }
        rows = data.get("rows", [])
        summary = dict(data.get("summary") or {})
        if rows:
            summary["mean_out_tokens"] = round(sum(r.get("out_tokens", 0) for r in rows) / len(rows), 1)
            summary["mean_time_s"] = round(sum(r.get("time_s", 0) for r in rows) / len(rows), 1)
            summary["n"] = len(rows)
        return out, summary, data.get('run_manifest')

    A, sa, ma = load(a.a)
    B, sb, mb = load(a.b)
    manifest_errors = check_pair(ma, mb, allow_legacy=a.allow_legacy,
                                  allow_differences=tuple(a.allow_diff))
    if manifest_errors and not a.allow_legacy:
        raise SystemExit('REFUSE REVIEW: ' + '; '.join(manifest_errors))
    if manifest_errors:
        print('WARNING:', '; '.join(manifest_errors))
    ids = [i for i in ds if i in A and i in B]
    ka, kb = sum(A[i]["ok"] for i in ids), sum(B[i]["ok"] for i in ids)
    n = len(ids)
    lo_a, hi_a = wilson(ka, n)
    lo_b, hi_b = wilson(kb, n)
    a_only, b_only, p = mcnemar({i: A[i]["ok"] for i in ids}, {i: B[i]["ok"] for i in ids})

    kinds = {}
    for i in ids:
        if B[i]["ok"] and not A[i]["ok"]:
            kinds[i] = "win"
        elif A[i]["ok"] and not B[i]["ok"]:
            kinds[i] = "loss"
        elif not A[i]["ok"] and not B[i]["ok"]:
            kinds[i] = "bothwrong"
        else:
            kinds[i] = "bothright"
    counts = Counter(kinds.values())

    title = a.title or f"{a.label_a} vs {a.label_b} — manual review"
    parts = [f"<!doctype html><html><head><meta charset='utf-8'><title>{html.escape(title)}</title>",
             f"<style>{CSS}</style></head><body>", f"<h1>{html.escape(title)}</h1>",
             f"<p class='meta'>{html.escape(str(a.dataset))} · n={n} · regraded with current rewards.py</p>",
             (f"<div class='card loss'><b>COMPARISON NOT VERIFIED:</b> {html.escape('; '.join(manifest_errors))}</div>" if manifest_errors else ""),
             "<div class='summary'>",
             f"<div class='stat'><b>{a.label_a}: {ka}/{n} = {ka/n:.1%}</b><br>CI {lo_a:.2f}–{hi_a:.2f}</div>",
             f"<div class='stat'><b>{a.label_b}: {kb}/{n} = {kb/n:.1%}</b><br>CI {lo_b:.2f}–{hi_b:.2f}</div>",
             f"<div class='stat'><b>Δ {kb-ka:+d}</b> · flips: +{b_only} / −{a_only}<br>McNemar p={p:.3f}</div>",
             f"<div class='stat'><b>tokens</b><br>{sa.get('mean_out_tokens', '?')} → {sb.get('mean_out_tokens', '?')}</div>",
             f"<div class='stat'><b>time</b><br>{sa.get('mean_time_s', '?')} → {sb.get('mean_time_s', '?')} s</div>",
             f"<div class='stat'><b>capped outputs</b><br>{sum(x['capped'] for x in A.values())} → {sum(x['capped'] for x in B.values())} (counted as no answer)</div>",
             "</div>",
             "<div class='charts'>",
             chart_pair("Accuracy (higher = better)", a.label_a, a.label_b, 100.0 * ka / max(n, 1), 100.0 * kb / max(n, 1), "{:.0f}%", f"{ka}/{n} vs {kb}/{n} correct"),
             chart_pair("Answer length, mean tokens (lower = cheaper)", a.label_a, a.label_b, float(sa.get('mean_out_tokens') or 0), float(sb.get('mean_out_tokens') or 0), "{:.0f}", "tokens the model wrote per answer"),
             chart_pair("Time per answer, seconds (lower = faster)", a.label_a, a.label_b, float(sa.get('mean_time_s') or 0), float(sb.get('mean_time_s') or 0), "{:.1f}", "wall-clock per question"),
             "</div>",
             "<div class='filters'>",
             f"<button data-f='all' onclick=\"filt('all')\">all ({n})</button>",
             f"<button data-f='win' onclick=\"filt('win')\">wins +{counts['win']}</button>",
             f"<button data-f='loss' onclick=\"filt('loss')\">losses −{counts['loss']}</button>",
             f"<button data-f='bothwrong' onclick=\"filt('bothwrong')\">both wrong ({counts['bothwrong']})</button>",
             f"<button data-f='bothright' onclick=\"filt('bothright')\">both right ({counts['bothright']})</button>",
             "</div>"]

    order = {"win": 0, "loss": 1, "bothwrong": 2, "bothright": 3}
    for i in sorted(ids, key=lambda x: (order[kinds[x]], x)):
        it = ds[i]
        A_i, B_i, kind = A[i], B[i], kinds[i]
        d, n_changes = diff_html(A_i["out"], B_i["out"])
        q = " ".join(str(it["query"]).split())
        if len(q) > 320:
            q = q[:320] + "…"
        open_attr = " open" if kind in ("win", "loss") else ""
        parts.append(f"<div class='card {kind}' data-kind='{kind}'>")
        cap_badge = "<span class='chip neutral'>CAP</span>" if A_i['capped'] or B_i['capped'] else ""
        parts.append("<div class='hd'>" + chip(A_i["ok"], a.label_a) + chip(B_i["ok"], a.label_b) + cap_badge +
                     f"<span class='id'>{html.escape(i)}</span><span class='cat'>{html.escape(str(it.get('category','')))}</span>" +
                     f"<span class='right'>expected <b>{html.escape(str(it['expected']))}</b> · tok {A_i['tokens']}→{B_i['tokens']} · {A_i['time']}→{B_i['time']} s</span></div>")
        parts.append(f"<div class='q'>{html.escape(q)}</div>")
        parts.append("<div class='answers'>" +
                     f"<div><span class='who'>{html.escape(a.label_a)}:</span><span class='ans'>{html.escape(str(A_i['extracted']))}</span></div>" +
                     f"<div><span class='who'>{html.escape(a.label_b)}:</span><span class='ans'>{html.escape(str(B_i['extracted']))}</span></div>" +
                     "</div>")
        if n_changes == 0:
            parts.append("<div class='meta'>outputs identical — no diff</div>")
        else:
            parts.append(f"<details{open_attr}><summary>trace diff ({n_changes} changed blocks)</summary><pre class='diff'>{d}</pre></details>")
        parts.append("<details><summary>full outputs</summary><div class='two'>" +
                     f"<div><div class='side-label'>{html.escape(a.label_a)}</div><pre>{html.escape(A_i['out'])}</pre></div>" +
                     f"<div><div class='side-label'>{html.escape(a.label_b)}</div><pre>{html.escape(B_i['out'])}</pre></div>" +
                     "</div></details>")
        parts.append("</div>")

    parts.append(f"<script>{JS}</script></body></html>")
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    # Trace lines can contain trailing whitespace from model generations; keep generated HTML/git diff clean.
    rendered = "\n".join("\n".join(line.rstrip() for line in part.splitlines()) for part in parts) + "\n"
    out.write_text(rendered)
    print(f"wrote {out} ({out.stat().st_size} bytes); {a.label_a} {ka}/{n} vs {a.label_b} {kb}/{n}; "
          f"wins {counts['win']} losses {counts['loss']} bothwrong {counts['bothwrong']} bothright {counts['bothright']}; p={p:.3f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
