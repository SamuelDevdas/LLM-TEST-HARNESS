#!/usr/bin/env python3
"""Build a fresh, reserved MSRF confirmation set from source data, before calibration.

Only writes IDs/queries/expected answers and a content hash manifest. Does not call a model
or inspect model pass rates. Refuses to overwrite an existing holdout.

usage: python msrf/eval/build_holdout.py [--out msrf/eval/slices/holdout-v1.json] [--n 120]
"""
from __future__ import annotations

import argparse
import collections
import hashlib
import json
import random
import re
import sys
import urllib.parse
import urllib.request
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
DATA = REPO / "msrf/datagen/data"
SLICES = REPO / "msrf/eval/slices"


def norm(text: str) -> str:
    return re.sub(r"\s+", " ", str(text or "").lower()).strip()


def fetch_rows(dataset: str, config: str, split: str, offset: int, length: int):
    query = urllib.parse.urlencode({"dataset": dataset, "config": config, "split": split,
                                    "offset": offset, "length": length})
    url = "https://datasets-server.huggingface.co/rows?" + query
    request = urllib.request.Request(url, headers={"User-Agent": "msrf-holdout-builder/1"})
    with urllib.request.urlopen(request, timeout=90) as response:
        return [x["row"] for x in json.loads(response.read().decode())["rows"]]


def boxed_answer(solution: str):
    marker = "\\boxed{"
    pos = solution.rfind(marker)
    if pos < 0:
        return None
    start = pos + len(marker)
    depth = 1
    end = start
    while end < len(solution) and depth:
        if solution[end] == "{":
            depth += 1
        elif solution[end] == "}":
            depth -= 1
        end += 1
    return solution[start:end - 1].strip() if depth == 0 else None


def bbh_answer(target):
    target = str(target).strip()
    m = re.fullmatch(r"\(([A-J])\)", target)
    if m:
        return m.group(1), "letter"
    if re.fullmatch(r"-?\d+", target):
        return target, "number"
    return target, "text"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", default=str(SLICES / "holdout-v1.json"))
    ap.add_argument("--n", type=int, default=120)
    a = ap.parse_args()
    out_path = Path(a.out)
    manifest_path = out_path.with_suffix(".manifest.json")
    hold_path = REPO / "msrf/eval/holdout_reserved.json"
    reserved = json.loads(hold_path.read_text()) if hold_path.exists() else None
    if out_path.exists() or manifest_path.exists() or reserved:
        raise SystemExit("refusing to overwrite/rebuild a reserved holdout; open a new version explicitly")

    # Every query already seen in an existing screen/split is excluded. No model responses are read.
    used_files = [DATA / "grader-v41.jsonl", SLICES / "val-hard40.json", SLICES / "val-diverse55.json"]
    used = set()
    for p in used_files:
        content = p.read_text()
        records = json.loads(content) if p.suffix == ".json" else [json.loads(line) for line in content.splitlines() if line.strip()]
        for row in records:
            if isinstance(row, dict):
                used.add(norm(row.get("query", "")))
    cache = Path("/tmp/pi/msrf-build")
    p24, pgen = cache / "val-24.json", cache / "fresh-pool-candidates.jsonl"
    for p in (p24, pgen):
        if not p.exists():
            raise SystemExit(f"missing exclusion list: {p}")
        if p == p24:
            prior_rows = json.loads(p.read_text())
            if isinstance(prior_rows, dict):
                prior_rows = prior_rows.get("rows", [])
            for row in prior_rows:
                if isinstance(row, dict) and not isinstance(row.get("query"), list):
                    used.add(norm(row.get("query", "")))
        else:
            for line in p.read_text().splitlines():
                if line.strip():
                    used.add(norm(json.loads(line)["query"]))

    rng = random.Random(90129)  # fresh stream; separate from training/calibration seeds
    rows = []

    def add(category, query, expected, expected_type):
        key = norm(query)
        if key in used or not query or expected is None or str(expected) == "":
            return False
        used.add(key)
        rows.append({"category": category, "query": str(query).strip().replace("\n", " "),
                     "expected": str(expected), "expected_type": expected_type})
        return True

    # MATH L4-5 numeric, new test page 201-400 plus a large training-range pool, selected without a model.
    subjects = ["algebra", "geometry", "counting_and_probability", "number_theory",
                "intermediate_algebra", "precalculus"]
    for subj in subjects:
        for split, offset in (("test", 200), ("train", 2000)):
            try:
                fetched = fetch_rows("EleutherAI/hendrycks_math", subj, split, offset, 100)
            except Exception as exc:
                print(f"MATH {subj}/{split}: {exc}", file=sys.stderr)
                continue
            rng.shuffle(fetched)
            for r in fetched:
                if r.get("level") not in ("Level 4", "Level 5"):
                    continue
                answer = boxed_answer(r.get("solution", ""))
                if answer and re.fullmatch(r"-?\d+(?:\.\d+)?", answer):
                    add("math_competition", r.get("problem", ""), answer, "number")
                if sum(x["category"] == "math_competition" for x in rows) >= 30:
                    break
            if sum(x["category"] == "math_competition" for x in rows) >= 30:
                break

    # BBH task pages with offset 200 onward; no overlap with old screens.
    bbh_specs = [
        ("logical_deduction_seven_objects", "logic_deduction", 10),
        ("tracking_shuffled_objects_seven_objects", "logic_deduction", 10),
        ("date_understanding", "logic_deduction", 8),
        ("navigate", "logic_deduction", 8),
        ("penguins_in_a_table", "logic_deduction", 8),
        ("temporal_sequences", "logic_deduction", 8),
        ("causal_judgement", "abductive_causal", 8),
        ("web_of_lies", "abductive_causal", 8),
        ("boolean_expressions", "abductive_causal", 8),
        ("object_counting", "counting", 8),
    ]
    for task, category, want in bbh_specs:
        try:
            fetched = fetch_rows("lukaemon/bbh", task, "test", 200, 80)
        except Exception as exc:
            print(f"BBH {task}: {exc}", file=sys.stderr)
            continue
        rng.shuffle(fetched)
        added = 0
        for r in fetched:
            q = str(r.get("input", "")).strip()
            exp, typ = bbh_answer(r.get("target", ""))
            if typ == "letter" and "Answer with the letter" not in q:
                q += "\n\nAnswer with the letter of the correct option."
            if add(category, q, exp, typ):
                added += 1
            if added >= want:
                break

    # MMLU-Pro offsets 2400..5000, different page from all previous selected offsets.
    mmlu_pool = []
    for offset in (2400, 2800, 3200, 3600, 4000, 4400, 4800):
        try:
            mmlu_pool += fetch_rows("TIGER-Lab/MMLU-Pro", "default", "test", offset, 100)
        except Exception as exc:
            print(f"MMLU-Pro {offset}: {exc}", file=sys.stderr)
    rng.shuffle(mmlu_pool)
    for r in mmlu_pool:
        letters = "ABCDEFGHIJ"
        options = r.get("options", [])
        if not options:
            continue
        question = r.get("question", "").strip()
        q = question + "\n\n" + "\n".join(f"{letters[i]}. {opt}" for i, opt in enumerate(options)) + \
            "\n\nAnswer with the letter of the correct option."
        answer = str(r.get("answer") or letters[int(r["answer_index"])])
        add("knowledge_mmlu_pro", q, answer, "letter")
        if sum(x["category"] == "knowledge_mmlu_pro" for x in rows) >= 40:
            break

    if len(rows) < a.n:
        raise SystemExit(f"only {len(rows)} unique fresh items collected; need {a.n}; no holdout written")
    rng.shuffle(rows)
    chosen = rows[:a.n]
    chosen.sort(key=lambda x: (x["category"], norm(x["query"])))
    for i, x in enumerate(chosen):
        x["id"] = f"holdout_v1_{i:04d}"

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(chosen, indent=1) + "\n")
    digest = hashlib.sha256(out_path.read_bytes()).hexdigest()
    manifest = {"schema": 1, "dataset": str(out_path), "n": len(chosen),
                "sha256": digest, "seed": 90129,
                "categories": dict(collections.Counter(x["category"] for x in chosen)),
                "selection": "source data only; no model pass-rate measurement",
                "reserved": True,
                "excluded_sources": [str(p) for p in used_files] + [str(p24), str(pgen)],
                "rule": "only after preregistration compare one prompt; never calibrate or train on this file"}
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n")
    hold_path.write_text(json.dumps({"dataset": str(out_path), "sha256": digest, "n": len(chosen),
                                     "version": out_path.stem}, indent=2) + "\n")
    print(f"HOLDOUT RESERVED: {len(chosen)} items -> {out_path}")
    print("categories:", manifest["categories"], "sha256:", digest)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
