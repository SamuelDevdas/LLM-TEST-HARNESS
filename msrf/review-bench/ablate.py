"""Phase 2 guide-component ablations on the frozen Review Bench v1 cases.

Keeps cases, layout, oracle key, instructions and scoring semantics identical to the
frozen bench; only the guide section appended after INSTRUCTIONS varies. Unit-tested
against every frozen receipt so the custom scorer reproduces score.evaluate exactly.

Guide components are the three sentences traced to the sanitised skills in
cases.GUIDE, split without changing any wording.
"""
import argparse
from collections import defaultdict
import json
import math
import os
from pathlib import Path
import re
import sys

DEFAULT_BENCH = ("/Users/samue/Desktop/1-QUICK REFERENCE/reference_projects/"
                 "SD-PersonalToolbox/utils/review-bench")
BENCH = Path(os.environ.get("REVIEW_BENCH_DIR", DEFAULT_BENCH))
sys.path.insert(0, str(BENCH))

import cases  # noqa: E402
from cases import digest, packet as frozen_packet  # noqa: E402
from score import evaluate as frozen_evaluate, oracle, ROW  # noqa: E402

# Exact sentences from cases.GUIDE (verified by selftest below).
LEDE = "Apply these review skills internally to each variant."
COMPONENTS = {
    "dev": ("dev / type-proof: identify the raw parser, decision and consuming effect. "
            "Check shape, units and ranges before coercion. Compare a plausible "
            "type-correct mistake with a healthy control. For timing and retries, derive "
            "the order independently of labels, across pending and in-flight states. "
            "A model proof alone cannot establish behavior."),
    "root": ("root-cause: locate the earliest guard that can let a wrong outcome "
             "through. Challenge the proposed correction with a different input on "
             "that path."),
    "blind": ("pipeline-blindspot-audit: first derive the expected outcomes "
              "independently, then simulate the candidate literally. Reconcile "
              "missing, extra and misclassified effects one by one. Verify your "
              "proposed witness actually separates them."),
}


def guide_text(names):
    names = [n for n in ("dev", "root", "blind") if n in names]
    if not names:
        return ""
    return LEDE + "\n" + "\n".join(COMPONENTS[n] for n in names)


def build_packet(round_id, components):
    base, layout = frozen_packet(round_id, False)
    g = guide_text(set(components))
    if not g:
        return base, layout
    head, rest = base.split("\n\n", 1)
    return head + "\n\n" + g + "\n\n" + rest, layout


def evaluate_packet(receipt, text, layout):
    if (type(receipt["round"]) is not int or receipt["round"] < 0
            or receipt["arm"] not in ("plain", "guided", "ablate")
            or type(receipt["exit"]) is not int
            or type(receipt["seconds"]) not in (int, float)
            or not math.isfinite(receipt["seconds"]) or receipt["seconds"] < 0
            or not isinstance(receipt["text"], str)
            or not all(isinstance(receipt[k], str) and receipt[k].isprintable()
                       for k in ("client", "model"))):
        raise ValueError("Invalid receipt")
    if receipt["sha256"] != digest(text):
        raise ValueError("Packet mismatch")
    truth = oracle()
    rows = defaultdict(list)
    extras = []
    for n, line in enumerate(receipt["text"].splitlines(), 1):
        line = line.strip().replace("**", "").removeprefix("- ").strip()
        if not line:
            continue
        marker = re.match(r"^(C\d{3})\b", line)
        if marker and marker[1] in layout:
            rows[marker[1]].append(ROW.fullmatch(line))
        else:
            extras.append(n)
    counts = dict(covered=0, history=0, patch=0, false_alarm=0, verdict=0,
                  bits=0, exact=0, witnessed=0, structured=0, contradictions=0)
    issues = {}
    for key, (group, variant, order) in layout.items():
        item = rows[key]
        name = group + str(variant)
        if receipt["exit"] or len(item) != 1 or not item[0]:
            issues[name] = "failed call" if receipt["exit"] else (
                "missing" if not item else "duplicate" if len(item) > 1 else "malformed")
            continue
        _, verdict, bits, reason = item[0].groups()
        parts = (reason or "").split("|")
        if len(parts) != 3 or not all(x.strip() for x in parts):
            issues[name] = "incomplete reasoning fields"
            continue
        counts["covered"] += 1
        counts["structured"] += 1
        actual = truth[group][variant]
        expected = "PASS" if actual == truth[group][2] else "FAIL"
        implied = "PASS" if bits == "".join(truth[group][2][i] for i in order) else "FAIL"
        counts["contradictions"] += int(implied != verdict)
        wrong = sorted(i + 1 for i, b in zip(order, bits) if actual[i] != b)
        if verdict == "FAIL" and any(b == actual[i] != truth[group][2][i]
                                     for i, b in zip(order, bits)):
            counts["witnessed"] += 1
        counts["bits"] += len(order) - len(wrong)
        counts["verdict"] += int(verdict == expected)
        counts["false_alarm"] += int(expected == "PASS" and verdict == "FAIL")
        if verdict == expected and not wrong:
            counts["exact"] += 1
            if variant < 2:
                counts[("history", "patch")[variant]] += 1
        else:
            issues[name] = dict(row=key, verdict=verdict, expected=expected,
                                wrong_probes=wrong,
                                contradicts_trace=implied != verdict)
    return dict(**counts, complete=not extras and counts["covered"] == len(layout),
                extra_lines=extras, issues=issues)


def selftest():
    """Frozen receipt equivalence + guide text reconstruction."""
    reconstructed = guide_text({"dev", "root", "blind"})
    assert reconstructed == cases.GUIDE, "guide split drifted from cases.GUIDE"
    n = 0
    for suite in ("cloud", "pi"):
        for p in sorted((BENCH / "evidence" / suite).glob("*.json")):
            r = json.loads(p.read_text())
            text, layout = frozen_packet(r["round"], r["arm"] == "guided")
            assert evaluate_packet(r, text, layout) == frozen_evaluate(r), p.name
            n += 1
    for rnd in range(20):
        base, l0 = frozen_packet(rnd, False)
        abl, l1 = build_packet(rnd, [])
        assert base == abl and l0 == l1
        for comps in ({"dev"}, {"root"}, {"blind"}, {"dev", "root"},
                      {"dev", "blind"}, {"root", "blind"},
                      {"dev", "root", "blind"}):
            txt, lay = build_packet(rnd, comps)
            assert lay == l0, "layout must not depend on guide"
    print(f"selftest OK: {n} frozen receipts reproduced exactly; guide split identical")


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "selftest":
        selftest()
    elif len(sys.argv) > 1 and sys.argv[1] == "packet":
        rnd = int(sys.argv[2])
        comps = set(sys.argv[3:])
        txt, _ = build_packet(rnd, comps)
        print(txt)
    else:
        print(__doc__)
