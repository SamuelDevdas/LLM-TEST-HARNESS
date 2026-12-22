"""RB2: blind explanation-quality grading for Review Bench v1 replies.

Separates explanation evidence from executable accuracy. Parses the frozen row format
`ID VERDICT BITS | control/counterexample | falsifying test | residual risk`, checks the
cited input against the case probes and the candidate's true differing probes, and
reports:
  E1 cited evidence exists in the case inputs/policy
  E2 (FAIL rows) cited input is an actual violating probe for that candidate
  E4 falsifying test names a concrete input/probe
  E5 verdict agrees with own trace (contradiction)
  E3/PASS rows flagged for manual review when a PASS rationale asserts a violation
Also emits a blinded shuffled row file and a key file; never executes model text.
"""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import random
import re
import sys

DEFAULT_BENCH = ("/Users/samue/Desktop/1-QUICK REFERENCE/reference_projects/"
                 "SD-PersonalToolbox/utils/review-bench")
BENCH = Path(__import__("os").environ.get("REVIEW_BENCH_DIR", DEFAULT_BENCH))
sys.path.insert(0, str(BENCH))
from cases import GROUPS, packet  # noqa: E402
from score import evaluate, oracle, ROW  # noqa: E402

# Semantic probe strings per group (same order as cases.GROUPS semantic order).
SYNONYMS = {
    "true": ["true", "bool", "boolean"],
    '"1"': ['"1"', "'1'", "string", '\\"1\\"'],
    "1.0": ["1.0", "whole float", "float"],
    "nan": ["nan"],
    "false": ['"false"', "false", "string"],
    "none": ["none", "null"],
    "retry": ["retry"],
    "queued": ["queued"],
    "sending": ["sending"],
    "accepted": ["accepted"],
    "unknown": ["unknown"],
    "0": ["zero", "0"],
    "1": ["one", "1"],
    "empty": ["empty"],
}


def probe_tokens(group):
    toks = []
    for probe in GROUPS[group][1]:
        toks.append(probe)
        parts = probe.replace('"', "").split()
        toks.extend(parts)
    return [t for t in toks if t]


def cited(text, group):
    low = text.lower()
    hits = []
    for tok in probe_tokens(group):
        tl = tok.lower()
        if len(tl) <= 1:
            continue
        if tl in SYNONYMS and any(s in low for s in SYNONYMS[tl]):
            hits.append(tok)
        elif tl in low:
            hits.append(tok)
    for key, syns in SYNONYMS.items():
        if key not in [h.lower() for h in hits] and any(s in low for s in syns):
            hits.append(key)
    return sorted(set(hits))


def parse_rows(receipt):
    prompt, layout = packet(receipt["round"], receipt["arm"] == "guided")
    rows = {}
    for line in receipt["text"].splitlines():
        line = line.strip().replace("**", "").removeprefix("- ").strip()
        if not line:
            continue
        m = re.match(r"^(C\d{3})\b", line)
        if m and m[1] in layout:
            rm = ROW.fullmatch(line)
            rows[m[1]] = (line, rm)
    return layout, rows


def grade_receipt(receipt, model_label, source):
    truth = oracle()
    layout, rows = parse_rows(receipt)
    out = []
    for key, (group, variant, order) in layout.items():
        if key not in rows:
            continue
        line, rm = rows[key]
        if not rm:
            out.append({"row_id": key, "case": group + str(variant), "malformed": True,
                        "text": line[:300]})
            continue
        _, verdict, bits, reason = rm.groups()
        parts = (reason or "").split("|")
        if len(parts) != 3 or not all(p.strip() for p in parts):
            out.append({"row_id": key, "case": group + str(variant),
                        "malformed_fields": True, "text": line[:300]})
            continue
        e1, e4, resid = (p.strip() for p in parts)
        actual = truth[group][variant]
        correct = truth[group][2]
        actual_bits = [int(c) for c in actual]
        correct_bits = [int(c) for c in correct]
        expected_verdict = "PASS" if actual == correct else "FAIL"
        bits_actual = [int(b) for b in bits]
        wrong = sorted(i + 1 for i, (idx, b) in enumerate(zip(order, bits_actual))
                       if actual_bits[idx] != b)
        implied = "PASS" if bits == "".join(correct[i] for i in order) else "FAIL"
        # true differing semantic probes (where candidate differs from corrected)
        diff_sem = [i + 1 for i in range(6) if actual_bits[i] != correct_bits[i]]
        cited_vals = cited(e1, group)
        # map cited value tokens to semantic probe indices
        cited_sem = set()
        for tok in cited_vals:
            for i, probe in enumerate(GROUPS[group][1]):
                if tok.lower() in probe.lower().replace('"', "") or probe.lower().replace('"', "") in tok.lower():
                    cited_sem.add(i + 1)
        # explicit "probe N" / "probe1/6" / "p1" references in printed order
        def probe_refs(text):
            refs = set()
            for m in re.finditer(r"(?:probes?|p)\s*\.?\s*(\d(?:[\s,/–-]*\d)*)", text.lower()):
                nums = [int(x) for x in re.findall(r"\d", m.group(1))]
                for n in nums:
                    if 1 <= n <= 6:
                        refs.add(order[n - 1] + 1)  # semantic 1-based
            return refs
        combined = e1 + " | " + e4
        cited_all = cited(combined, group)
        cited_sem_all = set(cited_sem)
        for tok in cited_all:
            for i, probe in enumerate(GROUPS[group][1]):
                if tok.lower() in probe.lower().replace('"', "") or probe.lower().replace('"', "") in tok.lower():
                    cited_sem_all.add(i + 1)
        refs_all = probe_refs(combined)
        cited_sem_all |= refs_all
        e1_ok = bool(cited_all or refs_all or cited_vals)
        e2_ok = None
        if expected_verdict == "FAIL":
            e2_ok = bool(cited_sem_all & set(diff_sem))
        e4_ok = bool(cited(e4, group) or probe_refs(e4))
        e5_ok = implied == verdict
        e3_flag = (expected_verdict == "PASS" and
                   bool(re.search(r"accepts? forbidden|violat|should fail|wrongly accept", e1.lower())))
        out.append({
            "row_id": key, "case": group + str(variant), "group": group,
            "variant": variant, "verdict": verdict, "expected_verdict": expected_verdict,
            "bits": bits, "wrong_probes": wrong, "diff_probes": diff_sem,
            "contradicts_trace": not e5_ok, "cited": cited_vals,
            "cited_semantic": sorted(cited_sem), "E1": e1_ok, "E2": e2_ok,
            "E3_flag": e3_flag, "E4": e4_ok, "E5": e5_ok,
            "fields": {"evidence": e1, "test": e4, "residual": resid},
            "executable_exact": (verdict == expected_verdict and not wrong),
            "model": model_label, "source": source, "round": receipt["round"],
            "arm": receipt["arm"],
        })
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", nargs="+", required=True,
                    help="label=dir entries containing pi-*.json receipts")
    ap.add_argument("--out-dir", required=True)
    args = ap.parse_args()
    outdir = Path(args.out_dir)
    outdir.mkdir(parents=True, exist_ok=True)
    all_rows = []
    for spec in args.runs:
        label, d = spec.split("=", 1)
        for p in sorted(Path(d).glob("*.json")):
            try:
                r = json.loads(p.read_text())
            except Exception:
                continue
            if not isinstance(r, dict) or "text" not in r or r.get("exit"):
                continue
            eff = label
            if label == "Cloud":
                eff = f"{r.get('client')}/{r.get('model')}"
            all_rows.extend(grade_receipt(r, eff, str(p)))

    # Blinded shuffled view (no model/arm/round labels) + key
    rng = random.Random(20261222)
    order = list(range(len(all_rows)))
    rng.shuffle(order)
    blinded, key = [], []
    for n, i in enumerate(order):
        row = all_rows[i]
        bid = f"R{n+1:04d}"
        blinded.append({"blind_id": bid, "blind_case": hashlib.sha256(
            (row["row_id"] + row["case"]).encode()).hexdigest()[:8],
            "verdict": row.get("verdict"), "bits": row.get("bits"),
            "fields": row.get("fields"), "flags": {
                "malformed": row.get("malformed", False),
                "E1": row.get("E1"), "E2": row.get("E2"),
                "E4": row.get("E4"), "E5": row.get("E5")}})
        key.append({"blind_id": bid, "model": row.get("model"), "arm": row.get("arm"),
                    "round": row.get("round"), "row_id": row.get("row_id"),
                    "case": row.get("case")})
    (outdir / "rb2-blinded.jsonl").write_text("\n".join(json.dumps(x) for x in blinded) + "\n")
    (outdir / "rb2-key.jsonl").write_text("\n".join(json.dumps(x) for x in key) + "\n")
    (outdir / "rb2-graded.jsonl").write_text("\n".join(json.dumps(x) for x in all_rows) + "\n")

    print(f"graded rows: {len(all_rows)}")
    per_arm = defaultdict(list)
    for r in all_rows:
        if r.get("malformed") or r.get("malformed_fields"):
            per_arm[(r["model"], r.get("arm", "?"), "malformed")].append(r)
        else:
            per_arm[(r["model"], r["arm"])].append(r)
    for (model, arm), rows in sorted(per_arm.items(), key=lambda x: str(x[0])):
        if isinstance(arm, str) and arm == "malformed":
            print(f"{model}: malformed rows {len(rows)}")
            continue
        fail_rows = [r for r in rows if r["expected_verdict"] == "FAIL"]
        pass_rows = [r for r in rows if r["expected_verdict"] == "PASS"]
        print(f"\n[{model} · {arm}] rows={len(rows)}")
        print("  exact", sum(r["executable_exact"] for r in rows),
              "| E1", sum(r["E1"] for r in rows),
              "| E2 FAIL", sum(1 for r in fail_rows if r["E2"]),
              "/", len(fail_rows),
              "| E4 FAIL", sum(1 for r in fail_rows if r["E4"]),
              "/", len(fail_rows),
              "| E5", sum(r["E5"] for r in rows), "/", len(rows),
              "| E3 flags", sum(1 for r in pass_rows if r["E3_flag"]))
        # regression cases
        for r in rows:
            if r["case"] in ("U0", "U1") and (not r["E2"] or not r["E5"]
                                               or r["case"] == "U0" and r["verdict"] == "PASS"):
                if r["case"] == "U1" or r["contradicts_trace"] or not r["E2"]:
                    pass
    # C569 = U0 and C835 = U1 only valid at round 0; report all non-exact E2/E5 cases
    print("\nRows with E2 fail or contradiction (FAIL expected):")
    for r in all_rows:
        if r.get("expected_verdict") == "FAIL" and (r.get("E2") is False or r.get("E5") is False):
            print(" ", r["model"], r["arm"], "r"+str(r["round"]), r["row_id"], r["case"],
                  "verdict", r["verdict"], "expected", r["expected_verdict"],
                  "E2", r["E2"], "E5", r["E5"], "cited", r["cited"],
                  "fields", r["fields"]["evidence"][:60])


if __name__ == "__main__":
    main()
