"""Run RB3 executable-oracle families through the frozen Pi harness.

Usage:
  python run_rb3.py --model ThinkingCap-... --families dev --rounds 1 \
      --components "" --output <new dir>
Families are authored fixtures; the key comes from executing variants, not labels.
"""
import argparse
import importlib
import json
import os
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))
import engine  # noqa: E402
from run_with_metrics import bearer, diff, snapshot  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--provider", default="omlx")
    ap.add_argument("--model", required=True)
    ap.add_argument("--families", default="families_dev")
    ap.add_argument("--packet", type=int, default=None,
                    help="run families[packet::n_packets] (frozen sealed split)")
    ap.add_argument("--n-packets", type=int, default=4)
    ap.add_argument("--rounds", type=int, default=1)
    ap.add_argument("--only-round", type=int, default=None)
    ap.add_argument("--components", default="", help="dev,root,blind or empty")
    ap.add_argument("--timeout", type=int, default=300)
    ap.add_argument("--allow-incomplete", action="store_true")
    ap.add_argument("--output", type=Path, required=True)
    args = ap.parse_args()
    os.umask(0o077)
    n24 = Path.home() / ".nvm/versions/node/v24.15.0/bin"
    if n24.is_dir():
        os.environ["PATH"] = str(n24) + os.pathsep + os.environ.get("PATH", "")
    os.environ["PI_OFFLINE"] = "1"
    # Pi blocks on inherited non-TTY stdin (D38); detach fd 0 before spawning.
    devnull = os.open(os.devnull, os.O_RDONLY)
    os.dup2(devnull, 0)
    mod = importlib.import_module(args.families)
    families = mod.FAMILIES
    if args.packet is not None:
        families = families[args.packet::args.n_packets]
    engine.validate_families(families)
    key = engine.oracle_key(families)
    comps = [c for c in args.components.split(",") if c]
    out = args.output
    out.mkdir(parents=True, exist_ok=False, mode=0o700)
    (out / "oracle-key.json").write_text(json.dumps(key, indent=1) + "\n")
    (out / "run-config.json").write_text(json.dumps({
        "model": args.model, "families_module": args.families,
        "family_ids": [f["id"] for f in families], "components": comps,
        "rounds": args.rounds, "timeout_seconds": args.timeout,
        "env": {"PI_OFFLINE": "1", "stdin": "/dev/null"},
        "oracle": "executed candidate variants on probes; key file in this dir"},
        indent=2) + "\n")
    provider, model = args.provider, args.model
    round_ids = [args.only_round] if args.only_round is not None else list(range(args.rounds))
    for rnd in round_ids:
        text, layout = engine.build_packet(families, rnd, comps)
        receipt, metrics = engine.run_round(provider, model, text, args.timeout,
                                            arm="plain" if not comps else "guided")
        receipt["round"] = rnd
        res = engine.evaluate(receipt, key, text, layout)
        dest = out / f"pi-{rnd}.json"
        dest.write_text(json.dumps(receipt, indent=2) + "\n")
        (out / f"metrics-{rnd}.json").write_text(json.dumps(
            {"round": rnd, "components": comps, **metrics}, indent=2) + "\n")
        print(f"round {rnd} exit={receipt['exit']} sec={receipt['seconds']} "
              f"exact={res['exact']}/{3*len(families)} verdict={res['verdict']}/{3*len(families)} "
              f"bits={res['bits']}/{18*len(families)} contra={res['contradictions']} "
              f"false_clear={res['false_clearance']} false_alarm={res['false_alarm']} "
              f"complete={res['complete']}", flush=True)
        (out / f"result-{rnd}.json").write_text(json.dumps(res, indent=2) + "\n")
        if receipt["exit"] or not res["complete"]:
            print("Incomplete response; keep receipt.", file=sys.stderr)
            if not args.allow_incomplete:
                return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
