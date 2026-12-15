#!/usr/bin/env python3
"""Build the MSRF sealed eval dataset (deterministic).

Pilot (default): 16 GSM8K + 8 MMLU + 8 counting + 8 logic/abductive = 40 items.
Scale: pass --n-math/--n-mmlu/--n-counting/--n-logic and --seed; same builder.

Output: YAML list of promptfoo tests (vars = id, category, style, query, expected, expected_type).
No answers are embedded in `query`; `expected` is only used by the grader.
"""
import argparse, json, random, re, time, urllib.request, urllib.parse

GSM8K_URL = ("https://raw.githubusercontent.com/openai/grade-school-math/"
             "master/grade_school_math/data/test.jsonl")

MMLU_SUBJECTS = [
    "high_school_mathematics", "high_school_physics", "college_computer_science",
    "philosophy", "logical_fallacies", "world_religions", "human_aging", "econometrics",
    "college_biology", "sociology", "astronomy", "machine_learning",
]

COUNTING = [
    ("strawberry", "r"), ("STRRRAWBERRRY", "r"), ("mississippi", "s"), ("banana", "a"),
    ("bookkeeper", "e"), ("rhythm", "h"), ("abracadabra", "a"), ("onomatopoeia", "o"),
    ("definitely", "e"), ("parallel", "l"), ("assessment", "s"), ("occurrence", "c"),
]

LOGIC = [
    ("All engineers who worked on the bridge are licensed. Maya worked on the bridge. "
     "Is Maya licensed? Answer YES or NO.", "YES", "text"),
    ("A is taller than B, and B is taller than C. Who is shorter, A or C? Answer A or C.", "C", "text"),
    ("A farmer has 17 sheep, and all but 9 run away. How many sheep are left? Answer with a number.", 9, "number"),
    ("At 6 AM the sidewalk is wet, the sky is clear, and the sprinkler system ran from 5:30 to 6:00. "
     "What most likely made the sidewalk wet? Answer one word: rain, sprinkler, or dew.", "sprinkler", "text"),
    ("The kitchen smells like vinegar. The dishwasher has just finished, and an empty pickle jar is "
     "in the sink. What caused the smell? Answer one word: bleach, vinegar, or smoke.", "vinegar", "text"),
    ("A stone is dropped into a glass of water. Does the water level go up, down, or stay the same? "
     "Answer up, down, or same.", "up", "text"),
    ("Hot is to cold as up is to ___.", "down", "text"),
    ("A bat and a ball cost $1.10 in total. The bat costs $1.00 more than the ball. How much does the "
     "ball cost, in cents? Answer with a number.", 5, "number"),
]

NATURAL_PREFIXES = ["Quick question: ", "I'd love your take on this: ", "Help me out with this one: "]


def fetch(url, retries=5):
    last = None
    for i in range(retries):
        try:
            with urllib.request.urlopen(url, timeout=30) as r:
                return r.read()
        except Exception as e:  # transient 503s from datasets-server
            last = e
            time.sleep(2 + i * 2)
    raise RuntimeError(f"fetch failed {url}: {last}")


def load_gsm8k(path=None):
    if path:
        raw = open(path).read()
    else:
        raw = fetch(GSM8K_URL).decode()
    return [json.loads(line) for line in raw.splitlines() if line.strip()]


def gsm8k_items(n, rng, path=None):
    rows = load_gsm8k(path)
    idxs = sorted(rng.sample(range(len(rows)), min(n, len(rows))))
    out = []
    for i, idx in enumerate(idxs):
        r = rows[idx]
        gold = r["answer"].split("####")[-1].strip().replace(",", "")
        q = r["question"].strip().replace("\n", " ")
        out.append(dict(id=f"gsm8k_{i+1:02d}", category="math_gsm8k", query=q,
                        expected=gold, expected_type="number"))
    return out


def mmlu_items(n, rng):
    out = []
    for i, subj in enumerate(MMLU_SUBJECTS[:n]):
        off = rng.randrange(0, 30) if i else 0
        url = "https://datasets-server.huggingface.co/rows?" + urllib.parse.urlencode(
            {"dataset": "cais/mmlu", "config": subj, "split": "test", "offset": off, "length": 1})
        d = json.loads(fetch(url))
        row = d["rows"][0]["row"]
        q = row["question"].strip().replace("\n", " ")
        choices = row["choices"]
        opts = "\n".join(f"{chr(65+j)}. {c}" for j, c in enumerate(choices))
        query = f"{q}\n\n{opts}\n\nAnswer with the letter of the correct option."
        out.append(dict(id=f"mmlu_{i+1:02d}", category="knowledge_mmlu", query=query,
                        expected=chr(65 + row["answer"]), expected_type="letter"))
    return out


def counting_items(n):
    out = []
    for i, (word, letter) in enumerate(COUNTING[:n]):
        cnt = word.lower().count(letter.lower())
        q = f'How many times does the letter "{letter}" appear in the word "{word}"?'
        out.append(dict(id=f"count_{i+1:02d}", category="counting", query=q,
                        expected=cnt, expected_type="number"))
    return out


def logic_items(n):
    out = []
    for i, (q, exp, typ) in enumerate(LOGIC[:n]):
        out.append(dict(id=f"logic_{i+1:02d}", category="logic_abductive", query=q,
                        expected=exp, expected_type=typ))
    return out


def add_styles(items, rng, natural_frac=0.3):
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


def yaml_scalar(s):
    return json.dumps(s)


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
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--n-math", type=int, default=16)
    ap.add_argument("--n-mmlu", type=int, default=8)
    ap.add_argument("--n-counting", type=int, default=8)
    ap.add_argument("--n-logic", type=int, default=8)
    ap.add_argument("--gsm8k-jsonl", default=None)
    a = ap.parse_args()

    rng = random.Random(a.seed)
    items = []
    if a.n_math:
        items += gsm8k_items(a.n_math, rng, a.gsm8k_jsonl)
    if a.n_mmlu:
        items += mmlu_items(a.n_mmlu, rng)
    if a.n_counting:
        items += counting_items(a.n_counting)
    if a.n_logic:
        items += logic_items(a.n_logic)
    items = add_styles(items, rng)

    header = ("# MSRF sealed eval set - generated by build_dataset.py - do not hand-edit.\n"
              "# each item: vars {id, category, style, query, expected, expected_type}\n")
    open(a.out, "w").write(dump_yaml(items, header))
    print(f"wrote {len(items)} items -> {a.out}")


if __name__ == "__main__":
    main()
