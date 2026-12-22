"""Score the pre-registered RB3 sealed confirmation (plain vs root-only)."""
import argparse
import json
import math
from pathlib import Path

def binom_tail_two_sided(b, c):
    # exact McNemar: two-sided binomial test on discordant pairs, p=0.5
    n = b + c
    if n == 0:
        return 1.0
    def pmf(k):
        return math.comb(n, k) / (2 ** n)
    lo = min(b, c)
    p = sum(pmf(k) for k in range(0, lo + 1)) * 2
    return min(1.0, p)

def collect(root, arm):
    res = {}
    for p in range(4):
        d = Path(root) / f"rb3-sealed-{arm}-p{p}"
        files = list(d.glob("result-*.json"))
        if not files:
            print(f"MISSING packet {p} for {arm}")
            continue
        r = json.loads(files[0].read_text())
        key = json.loads((d / "oracle-key.json").read_text())
        lay_files = None
        res[p] = (r, key)
    return res

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", required=True)
    args = ap.parse_args()
    arms = {}
    for arm in ("plain", "root"):
        tot = dict(exact=0, verdict=0, bits=0, contradictions=0,
                   false_alarm=0, false_clearance=0, rows=0, complete_packets=0)
        per_row = {}
        for p in range(4):
            d = Path(args.root) / f"rb3-sealed-{arm}-p{p}"
            fs = list(d.glob("result-*.json"))
            if not fs:
                print(f"{arm} packet {p}: MISSING")
                continue
            r = json.loads(fs[0].read_text())
            for k in tot:
                if k in r:
                    tot[k] += r[k]
            tot["rows"] += 3 * 10
            tot["complete_packets"] += int(r["complete"])
            per_row[p] = r
        arms[arm] = (tot, per_row)
        print(f"[{arm}] rows={tot['rows']} exact={tot['exact']} ({100*tot['exact']/max(1,tot['rows']):.1f}%) "
              f"verdict={tot['verdict']}/{tot['rows']} bits={tot['bits']}/{6*tot['rows']} "
              f"contra={tot['contradictions']} false_clear={tot['false_clearance']} "
              f"false_alarm={tot['false_alarm']} complete_packets={tot['complete_packets']}/4")
    # paired McNemar over rows via issues: need per-row exact flags; recompute from receipts+keys
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import engine
    from families_sealed import FAMILIES
    # rebuild row exactness from result issues: exact iff case not in issues for its packet
    def rowmap(arm):
        m = {}
        for p in range(4):
            d = Path(args.root) / f"rb3-sealed-{arm}-p{p}"
            fs = list(d.glob("result-*.json"))
            if not fs:
                continue
            r = json.loads(fs[0].read_text())
            fams = FAMILIES[p::4]
            for f in fams:
                for vi in range(3):
                    m[(f["id"], vi)] = (FAMILIES.index(f) % 4 == p) and (f["id"]+":"+str(vi) not in r["issues"])
        return m
    mp, mr = rowmap("plain"), rowmap("root")
    common = sorted(set(mp) & set(mr))
    b = sum(1 for k in common if mr[k] and not mp[k])
    c = sum(1 for k in common if mp[k] and not mr[k])
    p = binom_tail_two_sided(b, c)
    print(f"paired rows={len(common)} root-only wins={b} plain wins={c} exact McNemar p={p:.4f}")
    print(f"delta exact pp = {100*(b-c)/max(1,len(common)):+.1f}")

if __name__ == "__main__":
    main()
