#!/usr/bin/env python3
"""Build MSRF sealed eval dataset v2 (harder + more varied than v1).

Pilot v2: 48 items
  12 math_competition   MATH (EleutherAI/hendrycks_math) level 4-5, numeric boxed answers
  14 logic_deduction    BBH: logical_deduction_seven_objects, tracking_shuffled_objects_seven_objects,
                         date_understanding, navigate, penguins_in_a_table, temporal_sequences
   6 abductive_causal   BBH: causal_judgement, web_of_lies, boolean_expressions
   4 counting           BBH: object_counting
  12 knowledge_mmlu_pro TIGER-Lab/MMLU-Pro, 10-option MCQ, mixed categories

Output: promptfoo test YAML (vars = id, category, style, query, expected, expected_type)
Deterministic for a given seed. v1 builder/dataset kept as build_dataset.v1.py / dataset.v1.yaml.
"""
import argparse, json, random, re, time, urllib.request, urllib.parse
from collections import OrderedDict

DSV = "https://datasets-server.huggingface.co"

def fetch_json(url, retries=5):
    last = None
    for i in range(retries):
        try:
            with urllib.request.urlopen(url, timeout=40) as r:
                return json.loads(r.read())
        except Exception as e:
            last = e
            time.sleep(2 + i * 2)
    raise RuntimeError(f"fetch failed {url}: {last}")

def rows(ds, cfg, split, offset, length):
    q = urllib.parse.urlencode({"dataset": ds, "config": cfg, "split": split, "offset": offset, "length": length})
    d = fetch_json(f"{DSV}/rows?{q}")
    return [x["row"] for x in d["rows"]]

def boxed_answer(sol):
    i = sol.rfind("\\boxed{")
    if i < 0: return None
    j = i + 7; depth = 1; k = j
    while k < len(sol) and depth:
        if sol[k] == "{": depth += 1
        elif sol[k] == "}": depth -= 1
        k += 1
    return sol[j:k-1].strip() if depth == 0 else None

# ---------- math (MATH level 4-5, numeric boxed) ----------
MATH_SUBJECTS = ["algebra", "geometry", "counting_and_probability", "number_theory",
                 "intermediate_algebra", "precalculus"]

def math_items(per_subject, rng):
    out = []
    for subj in MATH_SUBJECTS:
        rr = rows("EleutherAI/hendrycks_math", subj, "test", 0, 100)
        ok = []
        for r in rr:
            if r.get("level") not in ("Level 4", "Level 5"): continue
            b = boxed_answer(r.get("solution", ""))
            if not b or not re.fullmatch(r"-?\d+(?:\.\d+)?", b): continue
            ok.append((r, b))
        rng.shuffle(ok)
        for r, b in ok[:per_subject]:
            q = r["problem"].strip().replace("\n", " ")
            out.append(dict(category="math_competition", query=q, expected=b, expected_type="number"))
    # re-id after
    for i, it in enumerate(out): it["id"] = f"math_{i+1:02d}"
    return out

# ---------- BBH ----------
def bbh_clean_target(t):
    t = str(t).strip()
    m = re.fullmatch(r"\(([A-J])\)", t)
    if m: return m.group(1), "letter"
    if re.fullmatch(r"-?\d+", t): return t, "number"
    return t, "text"

def bbh_items(spec, rng):
    # spec: list of (config, count)
    out = []
    for cfg, n in spec:
        rr = rows("lukaemon/bbh", cfg, "test", 0, 100)
        picks = rng.sample(range(len(rr)), min(n, len(rr)))
        for i in picks:
            r = rr[i]
            q = str(r["input"]).strip()
            exp, typ = bbh_clean_target(r["target"])
            if typ == "letter" and "Answer with the letter" not in q:
                q += "\n\nAnswer with the letter of the correct option."
            out.append(dict(category=None, query=q, expected=exp, expected_type=typ, _bbh=cfg))
    return out

# ---------- MMLU-Pro ----------
def mmlu_pro_items(n, rng):
    pool = []
    seen_cat = {}
    for off in (0, 400, 800, 1200, 1600, 2000):
        for r in rows("TIGER-Lab/MMLU-Pro", "default", "test", off, 100):
            pool.append(r)
    rng.shuffle(pool)
    chosen = []
    used_cats = set()
    for r in pool:
        cat = r.get("category", "")
        if cat in used_cats and len(used_cats) < n: continue
        used_cats.add(cat)
        chosen.append(r)
        if len(chosen) >= n: break
    out = []
    for r in chosen:
        opts = r["options"]
        letters = "ABCDEFGHIJ"
        body = "\n".join(f"{letters[i]}. {c}" for i, c in enumerate(opts))
        q = f"{r['question'].strip()}\n\n{body}\n\nAnswer with the letter of the correct option."
        out.append(dict(category="knowledge_mmlu_pro", query=q,
                        expected=str(r.get("answer") or letters[int(r["answer_index"])]),
                        expected_type="letter"))
    for i, it in enumerate(out): it["id"] = f"mmlupro_{i+1:02d}"
    return out

NATURAL_PREFIXES = ["Quick question: ", "I'd love your take on this: ", "Help me out with this one: "]

def add_styles_and_ids(items, rng, natural_frac=0.3):
    idx = list(range(len(items)))
    rng.shuffle(idx)
    nat = set(idx[: int(len(items) * natural_frac)])
    for i, it in enumerate(items):
        if i in nat:
            it["style"] = "natural"
            it["query"] = NATURAL_PREFIXES[i % len(NATURAL_PREFIXES)] + it["query"]
        else:
            it["style"] = "template"
    return items

def yaml_scalar(s): return json.dumps(s)
def yaml_block(s, indent="      "):
    return "|-\n" + "\n".join(indent + line for line in s.splitlines())

def dump_yaml(items, header=""):
    lines = [header] if header else []
    for it in items:
        lines.append("- vars:")
        lines.append(f"    id: {yaml_scalar(it['id'])}")
        lines.append(f"    category: {yaml_scalar(it['category'])}")
        lines.append(f"    style: {yaml_scalar(it['style'])}")
        lines.append("    query: " + yaml_block(it["query"]))
        lines.append(f"    expected: {yaml_scalar(str(it['expected']))}")
        lines.append(f"    expected_type: {yaml_scalar(it['expected_type'])}")
    return "\n".join(lines) + "\n"

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="dataset.yaml")
    ap.add_argument("--seed", type=int, default=1337)
    a = ap.parse_args()
    rng = random.Random(a.seed)

    items = []
    # math: 12 (2 per subject x 6 subjects)
    items += math_items(2, rng)

    # logic + abductive + counting via BBH
    bbh_logic_spec = [
        ("logical_deduction_seven_objects", 3),
        ("tracking_shuffled_objects_seven_objects", 3),
        ("date_understanding", 2),
        ("navigate", 2),
        ("penguins_in_a_table", 2),
        ("temporal_sequences", 2),
    ]
    logic = bbh_items(bbh_logic_spec, rng)
    for i, it in enumerate(logic): it["id"] = f"logic_{i+1:02d}"; it["category"] = "logic_deduction"
    items += logic

    bbh_abductive_spec = [("causal_judgement", 2), ("web_of_lies", 2), ("boolean_expressions", 2)]
    ab = bbh_items(bbh_abductive_spec, rng)
    for i, it in enumerate(ab): it["id"] = f"abductive_{i+1:02d}"; it["category"] = "abductive_causal"
    items += ab

    cnt = bbh_items([("object_counting", 4)], rng)
    for i, it in enumerate(cnt): it["id"] = f"count_{i+1:02d}"; it["category"] = "counting"
    items += cnt

    items += mmlu_pro_items(12, rng)

    for it in items: it.pop("_bbh", None)
    items = add_styles_and_ids(items, rng)
    # re-assign ids cleanly per category
    from collections import defaultdict
    seen = defaultdict(int)
    for it in items:
        seen[it["category"]] += 1
        it["id"] = f"{it['category']}_{seen[it['category']]:02d}"

    header = ("# MSRF sealed eval set v2 (harder + diverse) - generated by build_dataset.py - do not hand-edit.\n"
              "# categories: math_competition (MATH L4-5), logic_deduction (BBH), abductive_causal (BBH),\n"
              "# counting (BBH object_counting), knowledge_mmlu_pro (MMLU-Pro 10-option)\n")
    open(a.out, "w").write(dump_yaml(items, header))
    from collections import Counter
    print("wrote", len(items), "items ->", a.out, dict(Counter(i["category"] for i in items)),
          dict(Counter(i["style"] for i in items)))

if __name__ == "__main__":
    main()
