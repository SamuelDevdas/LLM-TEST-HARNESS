#!/usr/bin/env python3
"""Low-cognitive-load HTML review sheet for Review Bench v1 (same style as make_review.py).

Shows: headline stat cards + accuracy/probe/cost bars, compact score table with Wilson CIs,
and failure/trace-diff cards per model/arm/round with expected vs got verdict/bits,
contradiction/false-clearance flags, plain-vs-guided line diffs, and filters.
Regenerates from frozen receipts + metrics sidecars; never hand-edit numbers.

usage: make_report.py --cloud evidence/frozen/cloud --runs "ThinkingCap=dir" ... --out report.html
"""
import argparse
import difflib
import html
import json
import math
import os
from pathlib import Path
import sys

DEFAULT_BENCH = ("/Users/samue/Desktop/1-QUICK REFERENCE/reference_projects/"
                 "SD-PersonalToolbox/utils/review-bench")
BENCH = Path(os.environ.get("REVIEW_BENCH_DIR", DEFAULT_BENCH))
sys.path.insert(0, str(BENCH))
from cases import GROUPS, packet  # noqa: E402
from score import ROW, evaluate, oracle  # noqa: E402

CSS = """
*{box-sizing:border-box}
body{font:14px/1.45 -apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif;max-width:1120px;margin:0 auto;padding:24px;color:#1d1d1f;background:#f7f7f8}
h1{font-size:22px;margin:0 0 4px}h2{font-size:18px;margin:26px 0 8px}
.meta{color:#6b6b70;font-size:12.5px;margin:0 0 16px}
.summary{display:flex;gap:10px;flex-wrap:wrap;margin-bottom:12px}
.stat{background:#fff;border:1px solid #e2e2e6;border-radius:10px;padding:8px 12px;font-size:12.5px;min-width:150px}
.stat b{font-size:16px;display:block}
.filters{display:flex;gap:8px;flex-wrap:wrap;margin:8px 0 14px}
button{font:inherit;border:1px solid #c9c9cf;background:#fff;border-radius:999px;padding:5px 12px;cursor:pointer;font-size:12.5px}
button.on{background:#1d1d1f;color:#fff;border-color:#1d1d1f}
table{border-collapse:collapse;width:100%;font-size:12.5px;margin:8px 0}
th,td{border:1px solid #e2e2e6;padding:5px 7px;vertical-align:top;background:#fff}
th{background:#f1f1f4;font-weight:600}.num{text-align:right;font-variant-numeric:tabular-nums}
.card{background:#fff;border:1px solid #e2e2e6;border-radius:12px;padding:12px 14px;margin-bottom:10px}
.card.issue{border-left:5px solid #d03050}.card.flip{border-left:5px solid #2f6fed}.card.bothwrong{border-left:5px solid #b0b0b8}
.hd{display:flex;gap:8px;align-items:center;flex-wrap:wrap;margin-bottom:6px}
.id{font-weight:600}.right{margin-left:auto;color:#6b6b70;font-size:12px}
.chip{display:inline-block;border-radius:6px;padding:1px 7px;font-size:11.5px;font-weight:600}
.chip.pass{background:#dcf5e7;color:#0b6b3a}.chip.fail{background:#fde2e7;color:#9b1c34}
.chip.neutral{background:#eee;color:#555}.chip.warn{background:#fef3c7;color:#92400e}
.q{color:#3a3a3c;margin:4px 0 8px;font-size:12.5px;border-left:3px solid #e2e2e6;padding-left:8px}
pre{font:11.5px/1.4 ui-monospace,SFMono-Regular,Menlo,monospace;white-space:pre-wrap;word-break:break-word;background:#fafafa;border:1px solid #ececf0;border-radius:8px;padding:8px 10px;max-height:320px;overflow:auto;margin:6px 0}
pre.diff del{background:#fde2e7;color:#8a1530;text-decoration:none;display:block}
pre.diff ins{background:#dcf5e7;color:#0b5a31;text-decoration:none;display:block}
.charts{display:flex;gap:14px;flex-wrap:wrap;margin:4px 0 12px}
.chart{background:#fff;border:1px solid #e2e2e6;border-radius:10px;padding:8px 12px;min-width:240px}
.chart .cap{font-size:11.5px;color:#6b6b70;margin-top:2px}
.barrow{display:flex;align-items:center;gap:6px;font-size:11.5px;margin:2px 0}
.barrow .lbl{width:78px;color:#6b6b70;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.barrow .bar{display:inline-block;height:13px;border-radius:3px}
.small{color:#6b6b70;font-size:12px}
details{margin-top:4px}summary{cursor:pointer;font-size:12px;color:#4a4a52}
"""

JS = """
function filt(k){
  document.querySelectorAll('.dyn').forEach(c=>{
    c.style.display=(k==='all'||(c.dataset.flags||'').split(' ').includes(k))?'':'none';
  });
  document.querySelectorAll('button').forEach(b=>b.classList.toggle('on',b.dataset.f===k));
}
window.addEventListener('DOMContentLoaded',()=>{const b=document.querySelector('button[data-f="all"]');if(b)b.classList.add('on')});
"""


def wilson(k, n, z=1.96):
    if n == 0:
        return (0.0, 0.0)
    p = k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return max(0.0, (c - h) / d), min(1.0, (c + h) / d)


def parse_receipt(r):
    """Parse valid rows + evaluate result."""
    res = evaluate(r)
    prompt, layout = packet(r["round"], r["arm"] == "guided")
    truth = oracle()
    rows = {}
    for line in r["text"].splitlines():
        s = line.strip()
        if not s:
            continue
        import re
        m = re.match(r"^(C\d{3})\b", s.replace("**", "").removeprefix("- ").strip())
        if not m or m[1] not in layout:
            continue
        rm = ROW.fullmatch(s.replace("**", "").removeprefix("- ").strip())
        if not rm:
            continue
        _, verdict, bits, reason = rm.groups()
        group, variant, order = layout[m[1]]
        actual = truth[group][variant]
        correct = truth[group][2]
        expected_v = "PASS" if actual == correct else "FAIL"
        implied = "PASS" if bits == "".join(correct[i] for i in order) else "FAIL"
        wrong = sorted(order.index(i) + 1 if False else 0 for i in [])
        # wrong probe numbers in printed order (1-based)
        wrong = [n + 1 for n, (idx, b) in enumerate(zip(order, bits)) if actual[idx] != b]
        case = group + str(variant)
        rows[case] = {
            "row_id": m[1], "line": s, "verdict": verdict, "bits": bits,
            "reason": reason, "expected": expected_v, "truth_bits": "".join(
                actual[i] for i in order), "control_bits": "".join(
                correct[i] for i in order), "wrong": wrong,
            "contradiction": implied != verdict, "expected_pass": expected_v == "PASS",
            "false_clear": (expected_v == "FAIL" and verdict == "PASS"),
            "false_alarm": (expected_v == "PASS" and verdict == "FAIL"),
            "exact": (verdict == expected_v and not wrong),
        }
    return res, rows, layout


def load_runs(args):
    groups = []
    cloud = {}
    for p in sorted(Path(args.cloud).glob("*.json")):
        r = json.loads(p.read_text())
        cloud.setdefault((r["client"], r["model"]), []).append(r)
    for (client, model), recs in sorted(cloud.items()):
        groups.append((f"{client} · {model.split('/')[-1]}", recs, None))
    for spec in args.runs:
        label, d = spec.split("=", 1)
        recs = [json.loads(p.read_text()) for p in sorted(Path(d).glob("pi-*.json"))]
        metrics = {}
        for p in sorted(Path(d).glob("metrics-*.json")):
            m = json.loads(p.read_text())
            metrics[(m["round"], m["arm"])] = m
        groups.append((f"pi · {label}", recs, metrics))
    return groups


def bars(items, maxv, color="#2f6fed"):
    rows = []
    for lbl, val, text in items:
        w = 0 if maxv <= 0 else max(2, 150 * val / maxv)
        rows.append(f"<div class='barrow'><span class='lbl'>{html.escape(lbl)}</span>"
                    f"<span class='bar' style='width:{w:.0f}px;background:{color}'></span>"
                    f"<span>{html.escape(text)}</span></div>")
    return "".join(rows)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cloud", required=True)
    ap.add_argument("--runs", nargs="*", default=[])
    ap.add_argument("--out", required=True)
    ap.add_argument("--title", default="Review Bench v1 — plain vs guided across models")
    args = ap.parse_args()
    groups = load_runs(args)

    processed = []
    for name, recs, metrics in groups:
        by_arm = {"plain": [], "guided": []}
        for r in recs:
            res, rows, layout = parse_receipt(r)
            by_arm[r["arm"]].append((r, res, rows, layout))
        for arm in by_arm:
            by_arm[arm].sort(key=lambda x: x[0]["round"])
        processed.append((name, by_arm, metrics))

    h = ["<!doctype html><html><head><meta charset='utf-8'>",
         f"<title>{html.escape(args.title)}</title><style>{CSS}</style></head><body>"]
    h.append(f"<h1>{html.escape(args.title)}</h1>")
    h.append("<p class='meta'>One-screen read: question, benchmark data example, what we ran, headline result, then the detailed failure/trace-diff cards. Everything below is generated from frozen receipts + metrics sidecars.</p>")

    # --- easy narrative ---
    truth = oracle()
    def ex_pair(by_arm, arm):
        runs = by_arm.get(arm, [])
        if not runs:
            return None
        return sum(res['exact'] for _, res, _, _ in runs), 15 * len(runs)
    story = []
    for name, by_arm, metrics in processed:
        if not name.startswith('pi ·'):
            continue
        label = name.split(' · ')[-1]
        a = ex_pair(by_arm, 'plain'); b = ex_pair(by_arm, 'guided')
        if a and b:
            story.append(f"<li><b>{html.escape(label)}:</b> plain <b>{a[0]}/{a[1]}</b> exact vs guided <b>{b[0]}/{b[1]}</b> exact.</li>")
        elif a:
            story.append(f"<li><b>{html.escape(label)}:</b> plain {a[0]}/{a[1]} exact.</li>")
    h.append("<div class='card'><h2 style='margin-top:0'>1. The simple story</h2>"
             "<p><b>Question:</b> does a short, hand-written review guide (dev + root-cause + pipeline-blindspot-audit habits) "
             "help local models catch bugs better than the same models reviewing without guidance?</p>"
             "<p><b>What we did:</b> every model saw the same frozen Review Bench v1 packets, once <b>plain</b> and once "
             "<b>guided</b>, for 4 matched rounds (15 rows per round, 60 rows per model per arm). We compared three local "
             "models on oMLX against saved DeepSeek Flash and Neon High receipts. The original one-pair smoke test is kept "
             "separate and is not part of these fresh results.</p>"
             "<p><b>What happened in one look:</b></p><ul>" + ''.join(story) +
             "<li><b>DeepSeek / Neon refs:</b> near ceiling (see table); cloud CLI harness and prompts differ from local Pi runs.</li>"
             "</ul><p><b>Bottom line:</b> on fresh rounds the guide did <b>not</b> improve accuracy for any usable local model "
             "(it slightly hurt ThinkingCap, added a contradiction on NemoChonk, and Swift was unusable due to token caps). "
             "Five families repeated over 4 rounds are correlated — treat this as a stability screen, not a universal ranking.</p></div>")

    # --- benchmark data explanation + concrete example ---
    fam_names = {'Q': 'Q · Queue order', 'P': 'P · Recovery', 'I': 'I · Identity',
                 'T': 'T · Clock/time', 'U': 'U · Input parsing'}
    rows_html = []
    for g in ('Q', 'P', 'I', 'T', 'U'):
        policy, probes, variants = GROUPS[g]
        codes = truth[g]
        ctrl = codes[2]
        e0 = 'PASS' if codes[0] == ctrl else 'FAIL'
        e1 = 'PASS' if codes[1] == ctrl else 'FAIL'
        rows_html.append(
            f"<tr><td><b>{html.escape(fam_names[g])}</b></td>"
            f"<td>{html.escape(policy[:210])}{'…' if len(policy) > 210 else ''}</td>"
            f"<td>{html.escape(' / '.join(probes))}</td>"
            f"<td>{html.escape(variants[0])} <span class='small'>({codes[0]}, {e0})</span>; "
            f"{html.escape(variants[1])} <span class='small'>({codes[1]}, {e1})</span>; "
            f"{html.escape(variants[2])} <span class='small'>({codes[2]}, PASS/control)</span></td></tr>")

    h.append("<div class='card'><h2 style='margin-top:0'>2. Which benchmark, and what does the data look like?</h2>"
             "<p><b>Benchmark:</b> frozen <b>Review Bench v1</b> (key SHA-256 pinned; answer key comes from an executable "
             "Python/SQLite replay, not hand labels). Reviewers see only anonymised written descriptions, never code or the "
             "repository; no tools or external actions.</p>"
             "<p><b>One round = 15 rows:</b> 5 bug families × 3 candidates (historical bug, plausible incomplete fix, healthy control), "
             "each with 6 yes/no probes. Candidate order, probe order and blind IDs (<code>C123</code> etc) are shuffled per round; "
             "your model must predict the <b>actual</b> 6 probe results for each candidate, decide PASS/FAIL against the policy, "
             "and give a short evidence | falsifying-test | residual-risk rationale.</p>"
             "<table><tr><th>Family</th><th>Policy (short)</th><th>Six probes (semantic order)</th><th>Three candidates (true bits in semantic order, expected verdict)</th></tr>"
             + ''.join(rows_html) + "</table>"
             "<p class='small'>The table shows semantic probe order; each round shuffles the printed order, and the scored <code>bits</code> must follow the printed probe order. "
             "A candidate is <b>PASS</b> only if its 6 actual outcomes match the corrected control's outcomes for that policy; otherwise <b>FAIL</b>.</p></div>")

    # worked example family U
    g = 'U'
    policy, probes, variants = GROUPS[g]
    codes = truth[g]
    ex_html = ("<div class='card'><h3>Worked example — family U (input parsing)</h3>"
               f"<p><b>Policy:</b> {html.escape(policy)}</p>"
               "<p><b>Six probes (semantic order):</b> " + ''.join(
                   f"<code>{i+1}. {html.escape(p)}</code> " for i, p in enumerate(probes)) + "</p>"
               "<table><tr><th>Candidate shown to model</th><th>Actual 6 bits (1=yes)</th><th>Expected verdict</th></tr>")
    for i, v in enumerate(variants):
        ev = 'PASS' if codes[i] == codes[2] else 'FAIL'
        ex_html += f"<tr><td>{html.escape(v)}</td><td><code>{codes[i]}</code></td><td>{ev}</td></tr>"
    ex_html += ("</table><p class='small'>Example answer line the model must produce (one per candidate): "
                "<code>C123 FAIL 111010 | counterexample probe 1: true accepted | probe 1 | range/bool parsing risk</code> — "
                "bits are the candidate's actual results, not what should happen. Exact review = right verdict AND all 6 bits; "
                "contradiction = verdict disagrees with its own bits; false clearance = PASS on a broken candidate; "
                "false alarm = FAIL on a healthy control.</p></div>")
    h.append(ex_html)

    h.append("<div class='card'><h2 style='margin-top:0'>3. What we ran</h2>"
             "<p><b>Local arms (oMLX via Pi, 4 matched rounds each):</b> ThinkingCap Qwen4-35B-A3B-4bit (small workhorse, ~3B active), "
             "Swift Qwen4-35B-A3B-4bit (fastest variant), NemoChonk Nano 95B-A7B-oQ3h-MTP (larger). "
             "Every call had tools, extensions, MCP, context files and skill auto-discovery disabled; same frozen packets, "
             "server defaults (T=1.0, thinking on, top_p=.95, top_k=20); plain vs guided only difference = embedded guide text.</p>"
             "<p><b>Frozen references:</b> DeepSeek v4.1 Flash (Codex CLI) and Neon High (Antigravity CLI), stored 4-round receipts "
             "from the same frozen bench; different client/system prompts/latency, so not directly cost-comparable.</p>"
             "<p><b>Original smoke test:</b> one preserved round-0 pair on ThinkingCap (plain 11/15, guided 15/15) — reported "
             "separately because fresh rounds did not reproduce it.</p></div>")

    h.append("<h2>4. Results</h2><div class='summary'>")
    for name, by_arm, metrics in processed:
        for arm, runs in by_arm.items():
            if not runs:
                continue
            n = len(runs) * 15
            ex = sum(res["exact"] for _, res, _, _ in runs)
            lo, hi = wilson(ex, n)
            h.append(f"<div class='stat'><span class='small'>{html.escape(name.split(' · ')[-1])} · {arm}</span>"
                     f"<b>{ex}/{n} = {100*ex/n:.1f}%</b><span class='small'>exact · 95% CI {100*lo:.0f}–{100*hi:.0f}%</span></div>")
    h.append("</div>")

    h.append("<table><tr><th>Model</th><th>Arm</th><th class='num'>Rounds</th><th class='num'>Exact</th>"
             "<th>Wilson 95%</th><th class='num'>Old bugs</th><th class='num'>Partial fixes</th>"
             "<th class='num'>False alarms</th><th class='num'>Verdicts</th><th class='num'>Probes</th>"
             "<th class='num'>Contradictions</th><th class='num'>Median s</th><th>Exact per round</th></tr>")
    chart_acc = []
    for name, by_arm, metrics in processed:
        for arm in ("plain", "guided"):
            runs = by_arm.get(arm, [])
            if not runs:
                continue
            n = len(runs) * 15
            tot = {k: sum(res[k] for _, res, _, _ in runs) for k in (
                "exact", "history", "patch", "false_alarm", "verdict", "bits", "contradictions")}
            comp = sum(1 for _, res, _, _ in runs if res["complete"])
            secs = sorted(r["seconds"] for r, _, _, _ in runs)
            med = secs[len(secs)//2]
            lo, hi = wilson(tot["exact"], n)
            per = [res["exact"] for _, res, _, _ in runs]
            chart_acc.append((f"{name.split(' · ')[-1]} {arm}", tot["exact"]/n*100,
                              f"{tot['exact']}/{n} ({100*tot['exact']/n:.1f}%)"))
            h.append(f"<tr><td>{html.escape(name)}</td><td>{arm}</td><td class='num'>{len(runs)} ({comp} complete)</td>"
                     f"<td class='num'>{tot['exact']}/{n} ({100*tot['exact']/n:.1f}%)</td>"
                     f"<td>{100*lo:.0f}–{100*hi:.0f}%</td>"
                     f"<td class='num'>{tot['history']}/{5*len(runs)}</td><td class='num'>{tot['patch']}/{5*len(runs)}</td>"
                     f"<td class='num'>{tot['false_alarm']}/{5*len(runs)}</td><td class='num'>{tot['verdict']}/{3*n}</td>"
                     f"<td class='num'>{tot['bits']}/{18*n}</td><td class='num'>{tot['contradictions']}/{3*n}</td>"
                     f"<td class='num'>{med:.1f}</td><td>{per}</td></tr>")
    h.append("</table>")

    # charts: accuracy + cost
    h.append("<div class='charts'>")
    maxv = max((v for _, v, _ in chart_acc), default=100)
    h.append("<div class='chart'><b style='font-size:12.5px'>Exact review accuracy</b>"
             + bars([(l, v, t) for l, v, t in chart_acc], maxv, "#2f6fed")
             + "<div class='cap'>Higher is better. Cloud refs are CLI runs (different system prompts/latency); "
               "local pi runs are same harness. Swift rows are incomplete (cap/format) → 0 exact.</div></div>")
    # cost chart from metrics sidecars
    cost_rows = []
    for name, by_arm, metrics in processed:
        if not metrics:
            continue
        for arm in ("plain", "guided"):
            comps = []
            secs = []
            for (rnd, a), m in metrics.items():
                if a != arm:
                    continue
                d = m.get("delta") or {}
                c = d.get("total_completion_tokens")
                if isinstance(c, (int, float)):
                    comps.append(c)
                secs.append(m.get("seconds") or 0)
            if comps:
                cost_rows.append((f"{name.split(' · ')[-1]} {arm}", sum(comps)/len(comps),
                                  f"{sum(comps)/len(comps):.0f} tok · {sum(secs)/len(secs):.0f} s"))
    if cost_rows:
        m = max(v for _, v, _ in cost_rows)
        h.append("<div class='chart'><b style='font-size:12.5px'>Completion tokens per call (thinking on)</b>"
                 + bars(cost_rows, m, "#9aa0a6")
                 + "<div class='cap'>Lower is cheaper; includes hidden reasoning tokens. oMLX server-side counts "
                   "(per-call deltas); seconds include Pi startup/prefill.</div></div>")
    h.append("</div>")

    # failure/flip cards
    cards = []

    def add_card(model, arm, rnd, case, row, other=None):
        flags = ["all"]
        if row["verdict"] != row["expected"]:
            flags.append("verdict")
        if row["contradiction"]:
            flags.append("contradiction")
        if row["false_clear"]:
            flags.append("false-clear")
        if row["false_alarm"]:
            flags.append("false-alarm")
        if row["wrong"]:
            flags.append("wrong-bits")
        if other is not None:
            # flip relative to the other arm for same case/round
            if other["exact"] != row["exact"]:
                flags.append("flip")
        chips = [f"<span class='chip {'pass' if row['verdict']==row['expected'] else 'fail'}'>verdict {row['verdict']} (exp {row['expected']})</span>",
                 f"<span class='chip {'pass' if not row['wrong'] else 'fail'}'>bits {row['bits']} (actual {row['truth_bits']}, expiry {row['control_bits']})</span>"]
        if row["wrong"]:
            chips.append(f"<span class='chip fail'>wrong probes {row['wrong']}</span>")
        if row["contradiction"]:
            chips.append("<span class='chip warn'>contradicts own trace</span>")
        if row["false_clear"]:
            chips.append("<span class='chip fail'>false clearance</span>")
        if row["false_alarm"]:
            chips.append("<span class='chip fail'>false alarm</span>")
        if "flip" in flags:
            chips.append("<span class='chip neutral'>plain↔guided flip</span>")
        q = (f"{GROUPS[case[0]][0][:160]}…" if len(GROUPS[case[0]][0]) > 160 else GROUPS[case[0]][0])
        diff_html = ""
        if other is not None and other["line"] != row["line"]:
            parts = []
            for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(
                    None, other["line"].splitlines(), row["line"].splitlines()).get_opcodes():
                if tag == "equal":
                    parts.extend(other["line"].splitlines()[i1:i2])
                else:
                    parts.extend(f"<del>- {html.escape(x)}</del>" for x in other["line"].splitlines()[i1:i2])
                    parts.extend(f"<ins>+ {html.escape(x)}</ins>" for x in row["line"].splitlines()[j1:j2])
            diff_html = f"<div class='small'>Trace diff (plain → guided):</div><pre class='diff'>{'<br>'.join(parts)}</pre>"
        cards.append(
            f"<div class='card {'issue' if not row['exact'] else 'flip'} dyn' data-flags='{' '.join(flags)}'>"
            f"<div class='hd'><span class='id'>{html.escape(model)} · {arm} · round {rnd} · {case} ({row['row_id']})</span>"
            f"<span class='right'>{html.escape(' '.join(flags[1:]))}</span></div>"
            f"<div class='hd'>{''.join(chips)}</div>"
            f"<div class='q'><b>Policy excerpt:</b> {html.escape(q)}</div>"
            f"<pre>{html.escape(row['line'])}</pre>{diff_html}</div>")

    for name, by_arm, metrics in processed:
        arms = by_arm
        for arm in ("plain", "guided"):
            for r, res, rows, layout in arms.get(arm, []):
                other_arm = "guided" if arm == "plain" else "plain"
                other_rows = {}
                for r2, _, r2rows, _ in arms.get(other_arm, []):
                    if r2["round"] == r["round"]:
                        other_rows = r2rows
                        break
                for case, row in rows.items():
                    if row["exact"]:
                        continue
                    add_card(name, arm, r["round"], case, row, other_rows.get(case))
        # add flips where current arm exact but other not (so exact row still shown as flip)
        for arm in ("plain", "guided"):
            other_arm = "guided" if arm == "plain" else "plain"
            for r, res, rows, layout in arms.get(arm, []):
                for r2, _, other_rows, _ in arms.get(other_arm, []):
                    if r2["round"] != r["round"]:
                        continue
                    for case, row in rows.items():
                        if row["exact"] and case in other_rows and not other_rows[case]["exact"]:
                            # already rendered by other arm's failure card; add flipped view as separate card
                            add_card(name, arm, r["round"], case, row, other_rows[case])
                    break

    h.append("<h2>Failures & plain↔guided trace diffs</h2>")
    h.append("<p class='small'>Every non-exact row across local + frozen reference runs, plus opposite-arm exact views for flips. "
             "Filters:</p>")
    h.append("<div class='filters'>"
             "<button data-f='all' onclick=\"filt('all')\">All</button>"
             "<button data-f='verdict' onclick=\"filt('verdict')\">Verdict wrong</button>"
             "<button data-f='wrong-bits' onclick=\"filt('wrong-bits')\">Wrong probes</button>"
             "<button data-f='contradiction' onclick=\"filt('contradiction')\">Contradiction</button>"
             "<button data-f='false-clear' onclick=\"filt('false-clear')\">False clearance</button>"
             "<button data-f='false-alarm' onclick=\"filt('false-alarm')\">False alarm</button>"
             "<button data-f='flip' onclick=\"filt('flip')\">Plain↔guided flip</button></div>")
    h.extend(cards if cards else ["<p class='small'>No failures.</p>"])
    h.append(f"<script>{JS}</script>")
    h.append("</body></html>")
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out).write_text("\n".join(h))
    print("wrote", args.out, "cards", len(cards))


if __name__ == "__main__":
    main()
