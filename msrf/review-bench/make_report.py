"""Build a self-contained HTML comparison report for Review Bench v1 runs.

Reads frozen cloud evidence + local Pi run directories (receipts + metrics sidecars)
and emits an offline HTML page with charts, per-round stability, failure details,
cost and uncertainty. Standard library only.

Usage:
  python -B make_report.py --cloud <evidence/cloud> --runs lab=dir [lab=dir ...] \
      --out <report.html>
"""
import argparse
import json
import math
from pathlib import Path
import statistics
import sys

DEFAULT_BENCH = ("/Users/samue/Desktop/1-QUICK REFERENCE/reference_projects/"
                 "SD-PersonalToolbox/utils/review-bench")
BENCH = Path(__import__("os").environ.get("REVIEW_BENCH_DIR", DEFAULT_BENCH))
sys.path.insert(0, str(BENCH))
from score import evaluate  # noqa: E402


def wilson(k, n, z=1.96):
    if n == 0:
        return (0.0, 0.0)
    p = k / n
    den = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / den
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return (max(0.0, centre - half), min(1.0, centre + half))


def load_group(receipts):
    """receipts: list of dicts -> per-arm summaries and per-round table."""
    out = {}
    for r in receipts:
        res = evaluate(r)
        out.setdefault(r["arm"], []).append((r, res))
    for arm in out:
        out[arm].sort(key=lambda x: x[0]["round"])
    return out


def summarize_arm(runs):
    n = len(runs)
    row = {k: sum(res[k] for _, res in runs) for k in (
        "witnessed", "history", "patch", "false_alarm", "verdict", "exact",
        "bits", "contradictions", "structured")}
    row["rounds"] = n
    row["complete_rounds"] = sum(1 for _, res in runs if res["complete"])
    row["per_round_exact"] = [res["exact"] for _, res in runs]
    row["per_round_complete"] = [res["complete"] for _, res in runs]
    row["per_round_verdict"] = [res["verdict"] for _, res in runs]
    row["per_round_bits"] = [res["bits"] for _, res in runs]
    row["median_seconds"] = statistics.median(r["seconds"] for r, _ in runs)
    row["mean_seconds"] = statistics.mean(r["seconds"] for r, _ in runs)
    lo, hi = wilson(row["exact"], 15 * n)
    row["exact_wilson"] = (lo, hi)
    comp = [(r, res) for r, res in runs if res["complete"]]
    row["complete_exact"] = sum(res["exact"] for _, res in comp)
    row["complete_n"] = 15 * len(comp)
    row["complete_wilson"] = wilson(row["complete_exact"], row["complete_n"])
    return row


def per_family(runs):
    """Aggregate exact reviews by family/variant across rounds."""
    fam = {}
    for r, res in runs:
        lay = res.get("_layout")
        # recompute from issues + counts is lossy; use evaluate's layout via packet
        from cases import packet
        _, layout = packet(r["round"], r["arm"] == "guided")
        for key, (group, variant, order) in layout.items():
            name = group + str(variant)
            ok = name not in res["issues"]
            fam.setdefault((group, variant), [0, 0])
            fam[(group, variant)][1] += 1
            fam[(group, variant)][0] += int(ok)
    return fam


def collect_failures(runs):
    from cases import packet
    rows = []
    for r, res in runs:
        _, layout = packet(r["round"], r["arm"] == "guided")
        for name, issue in res["issues"].items():
            group, variant = name[0], int(name[1:])
            key = next((k for k, v in layout.items()
                        if v[0] == group and v[1] == variant), "?")
            rows.append({
                "round": r["round"], "row": key, "case": name,
                "issue": issue if isinstance(issue, str) else issue.get("wrong_probes") or "x",
                "verdict": issue.get("verdict") if isinstance(issue, dict) else None,
                "expected": issue.get("expected") if isinstance(issue, dict) else None,
                "wrong_probes": issue.get("wrong_probes") if isinstance(issue, dict) else None,
                "contradicts": issue.get("contradicts_trace") if isinstance(issue, dict) else None,
            })
    return rows


def svg_bars(values, labels, width=520, height=150, color="#3b82f6", maxv=None):
    n = len(values)
    if n == 0:
        return ""
    maxv = maxv or max(values) or 1
    bw = width / n
    bars = []
    for i, (v, lab) in enumerate(zip(values, labels)):
        h = (v / maxv) * (height - 28)
        x = i * bw + 4
        bars.append(
            f'<rect x="{x:.1f}" y="{height-20-h:.1f}" width="{bw-8:.1f}" '
            f'height="{h:.1f}" rx="3" fill="{color}"></rect>'
            f'<text x="{x+(bw-8)/2:.1f}" y="{height-6}" font-size="10" '
            f'text-anchor="middle" fill="#555">{lab}</text>'
            f'<text x="{x+(bw-8)/2:.1f}" y="{height-24-h:.1f}" font-size="10" '
            f'text-anchor="middle" fill="#111">{v:g}</text>')
    return (f'<svg viewBox="0 0 {width} {height}" width="100%" '
            f'style="max-width:{width}px">{"" .join(bars)}</svg>')


def pct(k, n):
    return f"{100*k/n:.1f}%" if n else "—"


def build(args):
    bench = BENCH
    cloud = {}
    for p in sorted(Path(args.cloud).glob("*.json")):
        r = json.loads(p.read_text())
        cloud.setdefault((r["client"], r["model"]), []).append(r)

    runs = {}
    for spec in args.runs:
        label, d = spec.split("=", 1)
        recs = [json.loads(p.read_text()) for p in sorted(Path(d).glob("pi-*.json"))]
        metrics = {}
        for p in sorted(Path(d).glob("metrics-*.json")):
            m = json.loads(p.read_text())
            metrics[(m["round"], m["arm"])] = m
        cfg = None
        if (Path(d) / "run-config.json").exists():
            cfg = json.loads((Path(d) / "run-config.json").read_text())
        runs[label] = {"dir": d, "receipts": recs, "metrics": metrics, "cfg": cfg}

    def cost(label, arm, run):
        ms = [run["metrics"][(r["round"], r["arm"])] for r, _ in arm
              if (r["round"], r["arm"]) in run["metrics"]]
        if not ms:
            return {}
        def avg(field):
            vals = [m.get("delta", {}).get(field) for m in ms
                    if isinstance(m.get("delta", {}).get(field), (int, float))]
            return statistics.mean(vals) if vals else None
        mem = [m.get("after", {}).get("health", {}).get("current_model_memory")
               for m in ms if m.get("after", {}).get("health", {}).get("current_model_memory")]
        return {
            "prompt_tokens": avg("total_prompt_tokens"),
            "completion_tokens": avg("total_completion_tokens"),
            "cached_tokens": avg("total_cached_tokens"),
            "requests": avg("total_requests"),
            "gen_tps": (statistics.mean(
                [m.get("after", {}).get("stats", {}).get("avg_generation_tps") or 0 for m in ms])
                if ms else None),
            "peak_memory_gib": (max(mem) / 2**30) if mem else None,
        }

    sections = []
    summary_rows = []
    groups = []
    for (client, model), recs in cloud.items():
        g = load_group(recs)
        groups.append((f"{client} · {model}", g, None))
    for label, run in runs.items():
        g = load_group(run["receipts"])
        groups.append((f"pi · {label}", g, run))

    for name, g, run in groups:
        arms = {}
        for arm in ("plain", "guided"):
            if arm in g:
                arms[arm] = summarize_arm(g[arm])
                s = arms[arm]
                summary_rows.append((name, arm, s))
        if "plain" in arms and "guided" in arms:
            diffs, labels = [], []
            for (rp, resp), (rq, resq) in zip(g["plain"], g["guided"]):
                if resp["complete"] and resq["complete"]:
                    diffs.append(resq["exact"] - resp["exact"])
                    labels.append(f"r{rp['round']}")
            sections.append((name, g, run, arms, diffs, labels))

    h = []
    h.append("<!doctype html><html><head><meta charset='utf-8'>")
    h.append("<title>Review Bench v1 — RB1 comparison</title>")
    h.append("""<style>
body{font-family:-apple-system,Segoe UI,Roboto,Helvetica,Arial,sans-serif;margin:24px auto;
max-width:1180px;color:#111;line-height:1.45;padding:0 16px}
h1{font-size:24px;margin:0 0 4px}h2{font-size:19px;margin-top:34px;border-bottom:2px solid #eee;padding-bottom:6px}
h3{font-size:15px;margin:18px 0 6px}
table{border-collapse:collapse;width:100%;font-size:13px;margin:10px 0}
th,td{border:1px solid #e3e3e3;padding:5px 7px;text-align:left;vertical-align:top}
th{background:#f7f7f8}.num{text-align:right;font-variant-numeric:tabular-nums}
.note{color:#555;font-size:12.5px;margin:6px 0 14px}
.pill{display:inline-block;padding:1px 7px;border-radius:9px;font-size:11.5px;font-weight:600}
.ok{background:#dcfce7;color:#166534}.bad{background:#fee2e2;color:#991b1b}
.warn{background:#fef3c7;color:#92400e}.card{border:1px solid #eee;border-radius:10px;padding:14px 16px;margin:12px 0;background:#fcfcfd}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));gap:14px}
.kpi{font-size:22px;font-weight:700}.klab{font-size:12px;color:#666}
details{margin:8px 0}summary{cursor:pointer;font-weight:600}
code{background:#f4f4f5;padding:1px 4px;border-radius:4px;font-size:12px}
.chartrow{display:flex;gap:22px;flex-wrap:wrap}.chartbox{flex:1;min-width:280px}
</style></head><body>""")
    h.append("<h1>Review Bench v1 — local skill-guidance comparison (RB1)</h1>")
    h.append("<p class='note'>Frozen 5 defect families (Q queue, P recovery, I identity, T clock, "
             "U input), 3 candidates each (history / incomplete fix / healthy control), 6 probes "
             "per candidate = 15 rows × 6 probes per round. Plain = no guide; guided = sanitised "
             "dev + root-cause + pipeline-blindspot-audit embedded in the packet. Pi runs disable "
             "skills, tools, extensions, MCP, context files. Rounds repeat the same families "
             "(correlated), so intervals describe run-to-run stability, not independent new bugs. "
             "Exact = right verdict + all 6 predicted outcomes.</p>")

    h.append("<h2>1. Headline table</h2>")
    h.append("<table><tr><th>Model / arm</th><th>Rounds (complete)</th><th>Exact reviews</th>"
             "<th>Exact old bugs</th><th>Exact partial fixes</th><th>False alarms</th>"
             "<th>Verdicts</th><th>Probes</th><th>Contradictions</th>"
             "<th>Median s</th><th>Exact per round</th></tr>")
    for name, arm, s in summary_rows:
        n = 15 * s["rounds"]
        cls = "ok" if arm == "guided" else ""
        per_round = " ".join(f"r{i+1}:{v if c else 'INCOMPLETE'}"
                             for i, (v, c) in enumerate(zip(s["per_round_exact"],
                                                          s["per_round_complete"])))
        exact_cell = f"{s['exact']}/{n} ({pct(s['exact'], n)})"
        if s["complete_rounds"] < s["rounds"]:
            exact_cell += f" · complete cells {s['complete_exact']}/{s['complete_n']}"
        h.append(
            f"<tr><td>{name} · <span class='pill {cls}'>{arm}</span></td>"
            f"<td class='num'>{s['rounds']} ({s['complete_rounds']})</td>"
            f"<td class='num'>{exact_cell}</td>"
            f"<td class='num'>{s['history']}/{5*s['rounds']}</td>"
            f"<td class='num'>{s['patch']}/{5*s['rounds']}</td>"
            f"<td class='num'>{s['false_alarm']}/{5*s['rounds']}</td>"
            f"<td class='num'>{s['verdict']}/{3*n}</td>"
            f"<td class='num'>{s['bits']}/{18*n}</td>"
            f"<td class='num'>{s['contradictions']}/{3*n}</td>"
            f"<td class='num'>{s['median_seconds']:.1f}</td>"
            f"<td>{per_round}</td></tr>")
    h.append("</table>")

    # Charts per group
    h.append("<h2>2. Per-round exact reviews and paired guide effect</h2>")
    for name, g, run, arms, diffs, labels in sections:
        h.append(f"<div class='card'><h3>{name}</h3><div class='chartrow'>")
        for arm in ("plain", "guided"):
            s = arms[arm]
            h.append("<div class='chartbox'>")
            h.append(f"<div class='klab'>Exact reviews per round — {arm}</div>")
            h.append(svg_bars(s["per_round_exact"],
                              [f"r{r['round']}" for r, _ in sorted(g[arm], key=lambda x: x[0]['round'])],
                              maxv=15, color="#64748b" if arm == "plain" else "#2563eb"))
            h.append("</div>")
        h.append("<div class='chartbox'>")
        h.append("<div class='klab'>Paired difference in exact reviews (guided − plain)</div>")
        h.append(svg_bars([d if d >= 0 else 0 for d in diffs], labels,
                          maxv=max(15, 1), color="#16a34a"))
        if diffs:
            h.append("<div class='klab'>mean = "
                     f"{statistics.mean(diffs):+.2f}; range {min(diffs):+d} to {max(diffs):+d}</div>")
        else:
            h.append("<div class='klab'>no paired complete rounds</div>")
        h.append("</div></div>")
        # cost table
        if run:
            cost_by_arm = {arm: cost(name, g[arm], run) for arm in ("plain", "guided")}
            h.append("<h3>Inference cost (oMLX server deltas per call)</h3>")
            h.append("<table><tr><th>Arm</th><th>Prompt tok</th><th>Completion tok</th>"
                     "<th>Cached tok</th><th>Requests</th><th>Server gen tok/s</th>"
                     "<th>Completion tok / wall s</th>"
                     "<th>Loaded model GiB</th><th>Median s</th></tr>")
            for arm, c in cost_by_arm.items():
                if not c:
                    continue
                h.append(f"<tr><td>{arm}</td>"
                         f"<td class='num'>{c.get('prompt_tokens',0):.0f}</td>"
                         f"<td class='num'>{c.get('completion_tokens',0):.0f}</td>"
                         f"<td class='num'>{c.get('cached_tokens',0):.0f}</td>"
                         f"<td class='num'>{c.get('requests',0):.1f}</td>"
                         f"<td class='num'>{c.get('gen_tps',0):.1f}</td>"
                         f"<td class='num'>{c.get('eff_tps') or 0:.1f}</td>"
                         f"<td class='num'>{c.get('peak_memory_gib') or 0:.1f}</td>"
                         f"<td class='num'>{arms[arm]['median_seconds']:.1f}</td></tr>")
            h.append("</table>")
        h.append(f"<p class='note'>Paired per-round exact differences: {diffs}. "
                 "Same 5 families in every round — repeated rounds add stability evidence, "
                 "not new independent defect types.</p></div>")

    # Family-level table
    h.append("<h2>3. Per-family accuracy across rounds</h2>")
    h.append("<table><tr><th>Model / arm</th><th>Q queue</th><th>P recovery</th>"
             "<th>I identity</th><th>T clock</th><th>U input</th></tr>")
    for name, g, run, arms, diffs, labels in sections:
        for arm in ("plain", "guided"):
            fam = per_family(g[arm])
            cells = []
            for grp in ("Q", "P", "I", "T", "U"):
                k = sum(fam.get((grp, v), [0, 0])[0] for v in range(3))
                n = sum(fam.get((grp, v), [0, 0])[1] for v in range(3))
                cells.append(f"<td class='num'>{k}/{n}</td>")
            h.append(f"<tr><td>{name} · {arm}</td>{''.join(cells)}</tr>")
    h.append("</table>")

    # Failures
    h.append("<h2>4. Individual failures</h2>")
    for name, g, run, arms, diffs, labels in sections:
        h.append(f"<details><summary>{name} — failure rows</summary>")
        h.append("<table><tr><th>Arm</th><th>Round</th><th>Row</th><th>Case</th>"
                 "<th>Verdict</th><th>Expected</th><th>Wrong probes</th>"
                 "<th>Contradicts trace</th><th>Issue</th></tr>")
        for arm in ("plain", "guided"):
            for f in collect_failures(g[arm]):
                h.append(
                    f"<tr><td>{arm}</td><td>{f['round']}</td><td>{f['row']}</td>"
                    f"<td>{f['case']}</td><td>{f['verdict'] or ''}</td>"
                    f"<td>{f['expected'] or ''}</td>"
                    f"<td>{f['wrong_probes'] if f['wrong_probes'] is not None else ''}</td>"
                    f"<td>{f['contradicts'] if f['contradicts'] is not None else ''}</td>"
                    f"<td>{f['issue']}</td></tr>")
        h.append("</table></details>")

    h.append("<h2>5. Uncertainty and interpretation notes</h2>")
    h.append("<ul class='note'>")
    h.append("<li>Wilson 95% intervals on exact-review rate per arm are shown in the "
             "detail table below; they treat rows as independent, which overstates "
             "precision because rounds reuse the 5 families.</li>")
    h.append("<li>Paired guide effect is the per-round difference (guided − plain); "
             "report the range and sign pattern alongside the mean.</li>")
    h.append("<li>Frontier references (DeepSeek Flash, Neon High) are cloud CLI runs with "
             "their own system prompts/latency; cost comparison is not apples-to-apples.</li>")
    h.append("</ul>")
    h.append("<table><tr><th>Model / arm</th><th>Exact / n</th><th>Wilson 95%</th></tr>")
    for name, arm, s in summary_rows:
        n = 15 * s["rounds"]
        lo, hi = s["exact_wilson"]
        h.append(f"<tr><td>{name} · {arm}</td><td>{s['exact']}/{n} = {pct(s['exact'],n)}</td>"
                 f"<td>{100*lo:.1f}% – {100*hi:.1f}%</td></tr>")
    h.append("</table>")

    h.append("</body></html>")
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out).write_text("\n".join(h))
    print(f"wrote {args.out}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--cloud", required=True)
    ap.add_argument("--runs", nargs="*", default=[])
    ap.add_argument("--out", required=True)
    build(ap.parse_args())
