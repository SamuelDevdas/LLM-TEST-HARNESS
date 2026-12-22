"""CRUXEval output-prediction slice runner (plain vs adapted v4 constraint rules)."""
import argparse
import ast
import hashlib
import json
import os
from pathlib import Path
import random
import re
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))
import engine  # noqa: E402
from run_with_metrics import bearer, diff, snapshot  # noqa: E402

DATA = Path('/tmp/pi/cruxeval/cruxeval.jsonl')
RULES = (
    "Rules:\n"
    "- Simulate each function literally line by line on the given input, updating all "
    "variables, lists and dicts exactly in order. Judge actual behaviour, not comments "
    "or intent.\n"
    "- Track exactly which variables, containers and values the code reads and writes; "
    "evaluate the return expression with concrete values.\n"
    "- Re-check boundaries and mutations (empty, duplicates, inclusive/exclusive, last "
    "item). Report the FINAL returned value.\n"
    "- Your output literal must match your simulation and be a literal (no function "
    "calls or expressions).\n")
SHAM_RULES = (
    "Rules:\n"
    "- Read each function carefully and think about what it is doing before answering.\n"
    "- Consider the kinds of values and operations involved in the code.\n"
    "- Double-check your answer before writing it to make sure it looks reasonable.\n"
    "- Write only the literal value you believe is correct.\n")
RECOMPUTE_RULES = RULES + (
    "- After your first simulation, recompute the result from scratch once; if the two "
    "results differ, re-check the differing step and use the corrected literal.\n")
MUTATION_RULES = RULES + (
    "- Track in-place mutation and aliases: if two variables refer to the same list or "
    "dict, a change through one affects both; respect copies, slices and iteration over "
    "collections that are being mutated.\n")
EXCEPTION_RULES = RULES + (
    "- If any operation is undefined for the concrete values (missing substring, index "
    "out of range, type error), the result is that exception/error, not an invented "
    "value. Conversely, do not claim an exception unless the code actually raises one.\n")


def load_items(n, seed=7, subset=None):
    items = [json.loads(l) for l in DATA.read_text().splitlines() if l.strip()]
    if subset:
        idx = json.loads(Path(subset).read_text())
        idx = sorted(set(int(x) for x in idx))
    else:
        rng = random.Random(seed)
        idx = sorted(rng.sample(range(len(items)), min(n, len(items))))
    return [items[i] for i in idx], idx


def build_packet(items, packet_items, round_id, arm, mode="output"):
    rng = random.Random(2026 + round_id * 31 + sum(ord(c) for c in arm))
    order = rng.sample(packet_items, len(packet_items))
    if mode == "output":
        lines = [
            "Compute the exact output when executing each Python function on its given input. "
            "The code may be incorrect or unusual. Do not include explanation.",
            "Output exactly one line per ID in the format: ID: <output literal>",
        ]
    else:
        lines = [
            "Find any input such that executing the given Python function on it returns the "
            "given output. The code may be unusual. Do not include explanation.",
            "Output exactly one line per ID in the format: ID: <comma-separated Python "
            "literal arguments, e.g. 5 or 1, 'a'>",
        ]
    if arm == "v4":
        lines.append(RULES)
    elif arm == "sham":
        lines.append(SHAM_RULES)
    elif arm == "v4_recompute":
        lines.append(RECOMPUTE_RULES)
    elif arm == "v4_mutation":
        lines.append(MUTATION_RULES)
    elif arm == "v4_exception":
        lines.append(EXCEPTION_RULES)
    layout = {}
    for i, it in enumerate(order):
        cid = f"X{i+1:02d}"
        layout[cid] = it
        if mode == "output":
            lines.append(f"--- {cid}\n```python\n{it['code'].strip()}\n```\n"
                         f"assert f({it['input']}) == ?")
        else:
            lines.append(f"--- {cid}\n```python\n{it['code'].strip()}\n```\n"
                         f"assert f(??) == {it['output']}")
    return "\n\n".join(lines), layout


def normalize_pred(text):
    s = text.strip()
    s = re.sub(r'^```[a-zA-Z]*\s*|```$', '', s).strip()
    s = s.strip('`').strip()
    return s


def same_value(pred, expected):
    p = normalize_pred(pred)
    e = expected.strip()
    if not p:
        return False
    try:
        return ast.literal_eval(p) == ast.literal_eval(e)
    except Exception:
        return re.sub(r'\s+', '', p) == re.sub(r'\s+', '', e)


def verify_input(code, pred, expected):
    """Safe: parse model input as literal; execute trusted dataset code in subprocess."""
    try:
        args = ast.literal_eval(f"({pred},)")
        exp = ast.literal_eval(expected)
    except Exception:
        return False
    payload = json.dumps({"code": code, "args": list(args), "expected": exp})
    harness = (
        "import json,sys\n"
        "d=json.load(sys.stdin)\n"
        "ns={}\n"
        "exec(d['code'], ns)\n"
        "r=ns['f'](*d['args'])\n"
        "print(json.dumps(r == d['expected']))\n")
    try:
        cp = subprocess.run([sys.executable, "-I", "-c", harness], input=payload,
                            capture_output=True, text=True, timeout=5)
        return cp.returncode == 0 and cp.stdout.strip() == "true"
    except Exception:
        return False


def parse_reply(text, layout):
    found = {}
    for line in text.splitlines():
        m = re.match(r'^\s*([A-Za-z0-9_]+)\s*[:|]\s*(.+?)\s*$', line)
        if m and m.group(1) in layout:
            found[m.group(1)] = m.group(2)
    return found


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--provider", default="omlx")
    ap.add_argument("--model", required=True)
    ap.add_argument("--n-items", type=int, default=12)
    ap.add_argument("--packet-size", type=int, default=6)
    ap.add_argument("--rounds", type=int, default=4)
    ap.add_argument("--arm", choices=["plain", "v4", "sham", "v4_recompute",
                                       "v4_mutation", "v4_exception"], required=True)
    ap.add_argument("--mode", choices=["output", "input"], default="output")
    ap.add_argument("--subset", default=None, help="JSON list of dataset indices")
    ap.add_argument("--timeout", type=int, default=300)
    ap.add_argument("--output", type=Path, required=True)
    args = ap.parse_args()
    os.umask(0o077)
    n24 = Path.home() / ".nvm/versions/node/v24.15.0/bin"
    if n24.is_dir():
        os.environ["PATH"] = str(n24) + os.pathsep + os.environ.get("PATH", "")
    os.environ["PI_OFFLINE"] = "1"
    devnull = os.open(os.devnull, os.O_RDONLY)
    os.dup2(devnull, 0)
    items, idx = load_items(args.n_items, subset=args.subset)
    out = args.output
    out.mkdir(parents=True, exist_ok=False, mode=0o700)
    (out / "run-config.json").write_text(json.dumps({
        "model": args.model, "arm": args.arm, "mode": args.mode, "n_items": len(items),
        "indices": idx, "data_sha256": hashlib.sha256(DATA.read_bytes()).hexdigest(),
        "packet_size": args.packet_size, "rounds": args.rounds,
        "env": {"PI_OFFLINE": "1", "stdin": "/dev/null"}}, indent=2) + "\n")
    packets = [items[i:i + args.packet_size] for i in range(0, len(items), args.packet_size)]
    totals = {"rows": 0, "exact": 0, "parsed": 0, "packets": 0, "complete_packets": 0}
    per_round = []
    for rnd in range(args.rounds):
        round_exact = 0
        round_rows = 0
        for pidx, pitems in enumerate(packets):
            text, layout = build_packet(items, pitems, rnd * 10 + pidx, args.arm, args.mode)
            receipt, metrics = engine.run_round(args.provider, args.model, text,
                                                args.timeout, arm="plain")
            receipt["round"] = rnd
            receipt["packet"] = pidx
            receipt["sha256"] = hashlib.sha256(text.encode()).hexdigest()
            parsed = parse_reply(receipt["text"], layout)
            exact = 0
            for cid, it in layout.items():
                totals["rows"] += 1
                round_rows += 1
                if cid in parsed:
                    totals["parsed"] += 1
                    totality = (verify_input(it["code"], parsed[cid], it["output"])
                                if args.mode == "input"
                                else same_value(parsed[cid], it["output"]))
                else:
                    totality = False
                if totality:
                    exact += 1
                    totals["exact"] += 1
                    round_exact += 1
            complete = len(parsed) == len(layout) and receipt["exit"] == 0
            totals["packets"] += 1
            totals["complete_packets"] += int(complete)
            rec = out / f"pi-r{rnd}-p{pidx}.json"
            rec.write_text(json.dumps(receipt, indent=2) + "\n")
            (out / f"metrics-r{rnd}-p{pidx}.json").write_text(json.dumps(
                {"round": rnd, "packet": pidx, **metrics}, indent=2) + "\n")
            preds = {cid: {"id": it.get("id"), "pred": parsed.get(cid),
                           "expected": it["output"],
                           "ok": bool(cid in parsed and (
                               verify_input(it["code"], parsed[cid], it["output"])
                               if args.mode == "input"
                               else same_value(parsed[cid], it["output"])))}
                     for cid, it in layout.items()}
            (out / f"preds-r{rnd}-p{pidx}.json").write_text(json.dumps(preds, indent=2) + "\n")
            print(f"r{rnd} p{pidx} arm={args.arm} exit={receipt['exit']} "
                  f"exact={exact}/{len(layout)} parsed={len(parsed)}/{len(layout)} "
                  f"sec={receipt['seconds']}", flush=True)
        per_round.append(round_exact)
    totals["per_round"] = per_round
    (out / "summary.json").write_text(json.dumps(totals, indent=2) + "\n")
    print("TOTAL", totals)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
