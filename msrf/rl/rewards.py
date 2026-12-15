#!/usr/bin/env python3
"""rl/rewards.py — Python mirror of msrf/eval/grader.mjs (same spec).

One verifier for both the promptfoo bench (JS) and RL reward (Python).
Self-test:  python3 rewards.py [path/to/grader-cases.json]
"""
import json
import re
import sys

FINAL_RE = re.compile(r"final\s*answer\s*[:：]\s*(.*)$", re.I | re.M)
BOXED_RE = re.compile(r"\\boxed\s*\{([^{}]*)\}")
ANSWER_PHRASE_RE = re.compile(r"(?:the\s+)?(?:final\s+)?answer\s*(?:is|:)\s*([^\n]+)", re.I)
NUMBER_RE = re.compile(r"-?\d[\d,]*(?:\.\d+)?")
LETTER_RE = re.compile(r"\b([A-J])\b")
OPTION_RE = re.compile(r"^([A-J])[.)]\s+(.*)$", re.M)


def clean(v):
    s = str(v if v is not None else "").strip()
    s = re.sub(r"^[*_`\"'()\[\]\s]+", "", s)
    s = re.sub(r"[*_`\"'()\[\]\s]+$", "", s)
    s = re.sub(r"[.;:]+$", "", s)
    return s.strip()


def normalise_text(s):
    s = re.sub(r"[^a-z0-9]+", " ", str(s if s is not None else "").lower())
    return re.sub(r"\s+", " ", s).strip()


def extract_answer(output, expected_type="text"):
    text = str(output if output is not None else "")
    m = FINAL_RE.findall(text)
    if m and clean(m[-1]):
        return clean(m[-1]), "final_answer"
    m = BOXED_RE.findall(text)
    if m and clean(m[-1]):
        return clean(m[-1]), "boxed"
    m = ANSWER_PHRASE_RE.findall(text)
    if m and clean(m[-1]):
        return clean(m[-1]), "answer_phrase"

    if expected_type == "number":
        nums = NUMBER_RE.findall(text)
        if nums:
            return nums[-1], "fallback_last_number"
    if expected_type == "letter":
        ls = LETTER_RE.findall(text)
        if ls:
            return ls[-1], "fallback_last_letter"
    lines = [ln.strip() for ln in text.split("\n") if ln.strip()]
    if lines:
        return clean(lines[-1]), "fallback_last_line"
    return "", "none"


def _numbers_in(s):
    out = []
    for m in NUMBER_RE.finditer(str(s if s is not None else "")):
        try:
            out.append(float(m.group(0).replace(",", "")))
        except ValueError:
            pass
    return out


def _options_from_query(query):
    opts = {}
    if not query:
        return opts
    for m in OPTION_RE.finditer(str(query)):
        opts[m.group(1).upper()] = m.group(2).strip()
    return opts


def is_correct(output, expected, expected_type="text", query=""):
    exp = str(expected if expected is not None else "").strip()
    extracted, via = extract_answer(output, expected_type)
    raw = str(output if output is not None else "")

    if expected_type == "number":
        try:
            ev = float(exp.replace(",", ""))
        except ValueError:
            return dict(pass_=False, via=via, extracted=extracted, expected=exp)
        cand = _numbers_in(extracted)
        ok = any(abs(x - ev) < 1e-6 for x in cand)
        return dict(pass_=ok, via=via, extracted=extracted, expected=exp)

    if expected_type == "letter":
        mm = re.search(r"[A-J]", exp.upper())
        exp_l = mm.group(0) if mm else ""
        ml = re.search(r"\b([A-J])\b", extracted.upper())
        cand_l = ml.group(1) if ml else ""
        if cand_l and cand_l == exp_l:
            return dict(pass_=True, via=via, extracted=extracted, expected=exp)
        opts = _options_from_query(query)
        if exp_l in opts:
            opt_norm = normalise_text(opts[exp_l])
            if opt_norm and (opt_norm in normalise_text(extracted) or opt_norm in normalise_text(raw)):
                return dict(pass_=True, via=via + "+option_text", extracted=extracted, expected=exp)
        return dict(pass_=False, via=via, extracted=extracted, expected=exp)

    e = normalise_text(exp)
    c = normalise_text(extracted)
    ok = (c == e) or ((" " + c + " ").find(" " + e + " ") != -1)
    if not ok and e:
        ok = re.search(r"(^|[^a-z0-9])" + re.escape(e) + r"([^a-z0-9]|$)", raw, re.I) is not None
    return dict(pass_=ok, via=via, extracted=extracted, expected=exp)


def answer_reward(output, expected, expected_type="text", query="", format_bonus=0.0):
    """RL reward: 1.0 if correct, plus optional small format bonus (only when correct)."""
    r = is_correct(output, expected, expected_type, query)
    reward = 1.0 if r["pass_"] else 0.0
    if r["pass_"] and format_bonus:
        txt = str(output or "")
        tags = all(t in txt for t in ("[UNDERSTAND]", "[PLAN]", "[SOLVE]", "[VERIFY]", "[ANSWER]"))
        if tags and "FINAL ANSWER:" in txt:
            reward += format_bonus
    return reward


def _self_test(cases_path):
    cases = json.load(open(cases_path))
    bad = 0
    for i, c in enumerate(cases):
        got = is_correct(c["output"], c["expected"], c.get("expected_type", "text"), c.get("query", ""))["pass_"]
        if bool(got) != bool(c["pass"]):
            bad += 1
            print(f"SELFTEST FAIL [{i}] got={got} want={c['pass']} {c}")
    print(f"rewards.py self-test: {len(cases) - bad}/{len(cases)} passed")
    return 1 if bad else 0


if __name__ == "__main__":
    path = sys.argv[1] if len(sys.argv) > 1 else "grader-cases.json"
    sys.exit(_self_test(path))
