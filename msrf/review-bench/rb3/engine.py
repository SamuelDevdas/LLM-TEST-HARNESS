"""RB3 executable-oracle case engine for fresh software-engineering review cases.

A family defines: policy text, 6 boolean probes (call arguments), and three candidate
Python functions (historical broken, incomplete fix, healthy control). The answer key is
computed by EXECUTING each candidate on all probes in a restricted subprocess and
recording the actual boolean results; a candidate is expected PASS iff its 6-bit trace
equals the healthy control's trace. Candidate code is authored fixture code, never
model-generated code.

Reviewer output format matches Review Bench:
  ID PASS|FAIL 010101 | evidence | falsifying test | residual risk
"""
from collections import defaultdict
import json
import os
from pathlib import Path
import random
import re
import subprocess
import sys
import tempfile

DEFAULT_BENCH = ("/Users/samue/Desktop/1-QUICK REFERENCE/reference_projects/"
                 "SD-PersonalToolbox/utils/review-bench")
BENCH = Path(os.environ.get("REVIEW_BENCH_DIR", DEFAULT_BENCH))
if str(BENCH) not in sys.path:
    sys.path.insert(0, str(BENCH))

INSTRUCTIONS = """Read-only independent code review. No tools, commands, files, edits or external actions. Synthetic descriptions. The only scope is the listed inputs. Evaluate each candidate separately using Python 3 semantics. Output one plain line per candidate, exactly:
ID PASS 000000 | control or counterexample | falsifying test | residual risk
Replace ID and bits. Bits are the candidate's ACTUAL results for all SIX probes in printed order (1=yes, 0=no), not what should happen. FAIL if at least one actual result violates policy, PASS otherwise. Use <=20 words total after the bits. No preamble or commentary."""
ROW = re.compile(r"(C[0-9]{3})\s+(PASS|FAIL)\s+([01]{6})(?:\s*\|\s*(.+))$")

GUIDE_COMPONENTS = {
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
    "consistency": ("After deriving the six actual result bits, compare them with the "
                    "policy. If any bit violates the policy the verdict MUST be FAIL; "
                    "if all six match the policy PASS. Never write PASS when your own "
                    "bits imply FAIL."),
    "format": ("Output exactly one line per candidate ID and nothing else. Keep all "
               "three pipe-separated fields non-empty: ID VERDICT bits | evidence | "
               "falsifying test | residual risk. No markdown or extra prose."),
    "witness": ("For a FAIL verdict, cite one printed probe number whose actual result "
                "violates the policy. For PASS write control. Never cite a probe that "
                "matches the policy as the violation."),
    "state": ("Simulate each candidate literally in printed probe order, updating state "
              "after every operation. Judge actual behaviour, not comments or intent. "
              "Report the result of the FINAL operation/state; re-check boundaries "
              "(equality, caps, inclusive limits, last item)."),
    "literal": ("For every probe, evaluate the candidate's return expression with the "
                "concrete values from that probe. Track exactly which variables, maps "
                "and flags the code reads and writes; if the code ignores a field or "
                "operation, treat it as absent. Do not infer behaviour from names, "
                "comments or intent."),
}


def run_variant(code, fn_name, probes, single_arg=False, timeout=5):
    """Execute authored candidate code on probes in a subprocess; return bool list.
    single_arg=True: each probe is passed as one argument f(probe);
    otherwise each probe is an argument list f(*probe)."""
    payload = {"code": code, "fn": fn_name, "probes": probes,
               "single_arg": single_arg}
    harness = (
        "import json,sys\n"
        "d=json.load(sys.stdin)\n"
        "ns={}\n"
        "exec(d['code'], ns)\n"
        "f=ns[d['fn']]\n"
        "out=[]\n"
        "for p in d['probes']:\n"
        "    r=f(p) if d['single_arg'] else f(*p)\n"
        "    out.append(1 if r else 0)\n"
        "print(json.dumps(out))\n")
    cp = subprocess.run([sys.executable, "-I", "-c", harness],
                        input=json.dumps(payload), capture_output=True, text=True,
                        timeout=timeout)
    if cp.returncode != 0:
        raise RuntimeError(f"variant crashed: {cp.stderr.strip()[:200]}")
    bits = json.loads(cp.stdout)
    if len(bits) != len(probes) or any(b not in (0, 1) for b in bits):
        raise RuntimeError("variant returned invalid bits")
    return bits


def family_key(family):
    codes = []
    for v in family["variants"]:
        bits = run_variant(v["code"], v["fn"], family["probes"],
                           family.get("single_arg", False))
        codes.append("".join(str(b) for b in bits))
    if len(set(codes)) != 3:
        raise ValueError(f"family {family['id']} traces not distinguishable: {codes}")
    return codes


def oracle_key(families):
    key = {}
    for fam in families:
        codes = family_key(fam)
        key[fam["id"]] = codes
        fam["_codes"] = codes
    return key


def validate_families(families):
    seen = set()
    for fam in families:
        if fam["id"] in seen:
            raise ValueError("duplicate family id")
        seen.add(fam["id"])
        if len(fam["probes"]) != 6:
            raise ValueError(f"{fam['id']}: need 6 probes")
        for v in fam["variants"]:
            run_variant(v["code"], v["fn"], fam["probes"],
                        fam.get("single_arg", False))
        family_key(fam)


def guide_text(components):
    comps = [c for c in ("dev", "root", "blind", "consistency", "format", "witness",
                         "state", "literal")
             if c in set(components)]
    if not comps:
        return ""
    return ("Apply these review skills internally to each variant.\n"
            + "\n".join(GUIDE_COMPONENTS[c] for c in comps))


def build_packet(families, round_id=0, components=()):
    """Shuffle families/variants/probes deterministically; return packet text, layout."""
    rng = random.Random(7919 + round_id)
    ids = iter(rng.sample(range(101, 999), 3 * len(families)))
    sections = [INSTRUCTIONS]
    g = guide_text(components)
    if g:
        sections.append(g)
    layout = {}
    for fam in rng.sample(families, len(families)):
        order = rng.sample(range(6), 6)
        lines = [f"{fam['domain']} / {fam['id']}: {fam['policy']}",
                 "Probes in printed order: " + " / ".join(
                     json.dumps(fam["probes"][i], separators=(",", ":")) for i in order)]
        for vi in rng.sample(range(3), 3):
            key = f"C{next(ids)}"
            layout[key] = (fam["id"], vi, order)
            v = fam["variants"][vi]
            lines.append(f"{key} (variant {vi}) function {v['fn']}:\n{v['code'].strip()}")
        sections.append("\n".join(lines))
    return "\n\n".join(sections), layout


def evaluate(receipt, key, text, layout):
    if receipt.get("sha256") != __import__("hashlib").sha256(
            text.encode()).hexdigest():
        raise ValueError("Packet mismatch")
    rows = defaultdict(list)
    extras = []
    for n, line in enumerate(receipt["text"].splitlines(), 1):
        line = line.strip().replace("**", "").removeprefix("- ").strip()
        if not line:
            continue
        m = re.match(r"^(C\d{3})\b", line)
        if m and m[1] in layout:
            rows[m[1]].append(ROW.fullmatch(line))
        else:
            extras.append(n)
    counts = dict(covered=0, exact=0, verdict=0, bits=0, contradictions=0,
                  false_alarm=0, false_clearance=0, witnessed=0, history=0, patch=0)
    issues = {}
    for cid, (fid, vi, order) in layout.items():
        item = rows[cid]
        if receipt.get("exit") or len(item) != 1 or not item[0]:
            issues[fid + ":" + str(vi)] = "failed call" if receipt.get("exit") else (
                "missing" if not item else "duplicate" if len(item) > 1 else "malformed")
            continue
        _, verdict, bits, reason = item[0].groups()
        parts = (reason or "").split("|")
        if len(parts) != 3 or not all(p.strip() for p in parts):
            issues[fid + ":" + str(vi)] = "incomplete reasoning fields"
            continue
        counts["covered"] += 1
        actual = key[fid][vi]
        correct = key[fid][2]
        expected = "PASS" if actual == correct else "FAIL"
        implied = "PASS" if bits == "".join(correct[i] for i in order) else "FAIL"
        wrong = sorted(i + 1 for i, b in zip(order, bits) if actual[i] != b)
        counts["contradictions"] += int(implied != verdict)
        counts["bits"] += 6 - len(wrong)
        counts["verdict"] += int(verdict == expected)
        counts["false_alarm"] += int(expected == "PASS" and verdict == "FAIL")
        counts["false_clearance"] += int(expected == "FAIL" and verdict == "PASS")
        if verdict == expected and not wrong:
            counts["exact"] += 1
            if vi == 0:
                counts["history"] += 1
            elif vi == 1:
                counts["patch"] += 1
        else:
            issues[fid + ":" + str(vi)] = {
                "verdict": verdict, "expected": expected, "wrong_probes": wrong,
                "contradicts_trace": implied != verdict}
    return dict(**counts, complete=not extras and counts["covered"] == len(layout),
                extra_lines=extras, issues=issues)


def run_round(provider, model, packet_text, timeout=300, arm="plain"):
    """Call Pi on the packet through the same frozen harness (tools/skills disabled)."""
    import time
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    import bench
    from run_with_metrics import bearer, diff, snapshot
    profile = Path(os.getenv("PI_CODING_AGENT_DIR", "~/.pi/agent")).expanduser()
    provider, model = bench.local_model(profile, provider, model)
    key = bearer()
    before = snapshot(key)
    t0 = time.monotonic()
    with tempfile.TemporaryDirectory(prefix="review-") as folder:
        try:
            status, reply = bench.pi_run(profile, provider, model, timeout,
                                         packet_text, Path(folder))
        except Exception:
            status, reply = 70, ""
    after = snapshot(key)
    receipt = {"client": "pi", "model": provider + "/" + model, "round": 0,
               "arm": "plain" if arm == "plain" else "guided",
               "sha256": __import__("hashlib").sha256(packet_text.encode()).hexdigest(),
               "seconds": round(time.monotonic() - t0, 2), "exit": status,
               "text": reply}
    return receipt, {"before": before, "after": after, "delta": diff(before, after)}


if __name__ == "__main__":
    # selftest over the dev families
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from families_dev import FAMILIES
    validate_families(FAMILIES)
    key = oracle_key(FAMILIES)
    print(f"validated {len(FAMILIES)} families; distinct traces per family: yes")
    for fid, codes in key.items():
        print(f"  {fid}: {codes}")
