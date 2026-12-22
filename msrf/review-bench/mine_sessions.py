"""Mine historical coding-agent sessions for skill-enforced software-engineering traces.

Exploratory, metadata-only index. Reads local Codex / Pi session JSONL files, finds
sessions where the `dev` skill was loaded/read AND actually applied (assistant emitted a
Dev gates receipt or stage markers), and records executable-ish signals (tests run,
test pass/fail, commits, edits) plus token/turn counts.

Privacy: writes only an index (paths + counters + flags) to a local JSONL; the committed
summary contains aggregate counts and project basenames, never source, prompts or secrets.
Session contents are never sent anywhere or copied into this repo.

Usage:
  python3 mine_sessions.py [--index /tmp/pi/rb-session-index.jsonl] [--summary out.md]
"""
import argparse
from collections import Counter, defaultdict
import json
import os
from pathlib import Path
import re
import subprocess

HOME = Path.home()
ROOTS = {
    "codex": [HOME / ".codex/sessions", HOME / ".codex/archived_sessions"],
    "pi": [HOME / ".pi/agent/sessions"],
    "claude": [HOME / ".claude/projects"],
}
SELF_SESSION = "01a29e16-ff9c-76bd-9cef-60d69ad4b3ed"
MARKERS = [
    "Smart Development Superskill",
    "skills/dev/SKILL.md",
    "Dev gates active",
]
TEST_WORDS = ["pytest", "unittest", "npm test", "pnpm test", "yarn test", "vitest",
              "jest", "cargo test", "go test", "make test", "playwright",
              "review-test", "contract_check", "preflight", "lint", "make check"]
RECEIPT_RE = re.compile(r"Dev gates active\s*:")


def rg_files(roots, markers):
    found = {}
    exe = "rg"
    for m in markers:
        cmd = [exe, "-l", "-F", m, str(roots[0]), *[str(r) for r in roots[1:]],
               "-g", "*.jsonl", "-uu"]
        try:
            cp = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
        except Exception:
            continue
        for line in cp.stdout.splitlines():
            found.setdefault(line, set()).add(m)
    return found


def codex_texts(payload):
    """Return (role, text) for message-like response items."""
    out = []
    if payload.get("type") == "message":
        role = payload.get("role")
        txt = "\n".join(p.get("text", "") for p in payload.get("content", [])
                        if isinstance(p, dict))
        out.append((role, txt))
    elif payload.get("type") == "agent_message":
        txt = "\n".join(p.get("text", "") for p in payload.get("content", [])
                        if isinstance(p, dict))
        out.append(("agent_message", txt))
    return out


def scan_codex(path):
    rec = {"agent": "codex", "path": str(path), "cwd": None, "date": None,
           "model": None, "model_provider": None, "originator": None,
           "thread_source": None, "is_subagent": False, "is_guardian": False,
           "skill_read": False, "dev_receipts": 0, "turns": 0,
           "tool_calls": 0, "test_calls": 0, "commit_calls": 0,
           "edit_calls": 0, "test_pass": False, "test_fail": False,
           "tokens_out": 0, "complete": False, "assistant_chars": 0}
    seen_skill_read = False
    with open(path, encoding="utf-8", errors="replace") as fh:
        for line in fh:
            if '"base_instructions"' in line[:400]:
                # session_meta can be huge; still parse conservatively
                pass
            try:
                o = json.loads(line)
            except Exception:
                continue
            t = o.get("type")
            if t == "session_meta":
                p = o.get("payload", {})
                rec["cwd"] = p.get("cwd")
                rec["date"] = (o.get("timestamp") or p.get("timestamp") or "")[:10]
                rec["originator"] = p.get("originator")
                rec["thread_source"] = p.get("thread_source")
                src = p.get("source") or {}
                rec["model_provider"] = p.get("model_provider")
                rec["is_guardian"] = (p.get("thread_source") == "guardian_review"
                                      or (isinstance(src, dict) and
                                          (src.get("subagent") or {}).get("other") ==
                                          "guardian"))
                rec["is_subagent"] = bool(isinstance(src, dict) and src.get("subagent"))
            elif t == "response_item":
                p = o.get("payload", {})
                pt = p.get("type")
                if pt == "message":
                    for role, txt in codex_texts(p):
                        if role == "assistant":
                            rec["assistant_chars"] += len(txt)
                            if RECEIPT_RE.search(txt):
                                rec["dev_receipts"] += 1
                elif pt in ("custom_tool_call", "function_call"):
                    rec["tool_calls"] += 1
                    body = ""
                    if pt == "custom_tool_call":
                        body = str(p.get("input") or "")
                    else:
                        body = str(p.get("arguments") or "")
                    low = body.lower()
                    if "apply_patch" in low or "write" in low or "edit" in low:
                        rec["edit_calls"] += 1
                    if any(w in low for w in TEST_WORDS):
                        rec["test_calls"] += 1
                    if "git commit" in low:
                        rec["commit_calls"] += 1
                    if "smart development superskill" in low or "skills/dev/skill.md" in low:
                        seen_skill_read = True
                elif pt in ("custom_tool_call_output", "function_call_output"):
                    if isinstance(p.get("output"), list):
                        txt = "\n".join(str(x.get("text", "")) for x in p["output"]
                                        if isinstance(x, dict))
                    else:
                        txt = str(p.get("output") or "")
                    low = txt.lower()
                    if "smart development superskill" in low or "skills/dev/skill.md" in low:
                        rec["skill_read"] = True
                    if any(w in low for w in TEST_WORDS):
                        if re.search(r"\b\d+ passed\b|all tests passed|tests? passed", low):
                            rec["test_pass"] = True
                        if re.search(r"\b\d+ failed\b|tests? failed|failed,", low):
                            rec["test_fail"] = True
            elif t == "event_msg":
                p = o.get("payload", {})
                pt = p.get("type")
                if pt == "task_started":
                    rec["turns"] += 1
                elif pt == "thread_settings_applied":
                    ts = p.get("thread_settings", {})
                    if ts.get("model"):
                        rec["model"] = ts.get("model")
                elif pt == "item_completed":
                    it = p.get("item", {})
                    if it.get("type") == "AgentMessage":
                        txt = "\n".join(x.get("text", "") for x in it.get("content", [])
                                        if isinstance(x, dict))
                        if RECEIPT_RE.search(txt):
                            rec["dev_receipts"] += 1
                elif pt == "task_complete":
                    rec["complete"] = True
                    msg = p.get("last_agent_message") or ""
                    if RECEIPT_RE.search(msg):
                        rec["dev_receipts"] += 1
            elif t == "token_usage_record":
                p = o.get("payload", {})
                if p.get("model"):
                    rec["model"] = rec["model"] or p["model"]
                rec["tokens_out"] += int((p.get("usage") or {}).get("output_tokens") or 0)
    if seen_skill_read:
        rec["skill_read"] = True
    return rec


def scan_pi(path):
    rec = {"agent": "pi", "path": str(path), "cwd": None, "date": None,
           "model": None, "model_provider": None, "originator": "pi",
           "thread_source": None, "is_subagent": False, "is_guardian": False,
           "skill_read": False, "dev_receipts": 0, "turns": 0,
           "tool_calls": 0, "test_calls": 0, "commit_calls": 0,
           "edit_calls": 0, "test_pass": False, "test_fail": False,
           "tokens_out": 0, "complete": True, "assistant_chars": 0}
    sid = None
    with open(path, encoding="utf-8", errors="replace") as fh:
        for line in fh:
            try:
                o = json.loads(line)
            except Exception:
                continue
            if o.get("type") == "session":
                sid = o.get("id")
                rec["cwd"] = o.get("cwd")
                rec["date"] = (o.get("timestamp") or "")[:10]
                continue
            if o.get("type") != "message":
                continue
            m = o.get("message", {})
            role = m.get("role")
            model = m.get("model")
            if model:
                rec["model"] = model
                rec["model_provider"] = m.get("provider")
            content = m.get("content")
            if isinstance(content, str):
                content = [{"type": "text", "text": content}]
            if not isinstance(content, list):
                continue
            if role == "assistant":
                rec["turns"] += 1
                for part in content:
                    if not isinstance(part, dict):
                        continue
                    if part.get("type") == "text":
                        txt = part.get("text", "")
                        rec["assistant_chars"] += len(txt)
                        if RECEIPT_RE.search(txt):
                            rec["dev_receipts"] += 1
                        if "smart development superskill" in txt.lower():
                            rec["skill_read"] = True
                    elif part.get("type") == "toolCall":
                        rec["tool_calls"] += 1
                        body = json.dumps(part.get("arguments", {}), ensure_ascii=False)
                        low = body.lower()
                        if any(w in low for w in ("edit", "write", "patch")):
                            rec["edit_calls"] += 1
                        if any(w in low for w in TEST_WORDS):
                            rec["test_calls"] += 1
                        if "git commit" in low:
                            rec["commit_calls"] += 1
                        if "smart development superskill" in low or "skills/dev/skill.md" in low:
                            rec["skill_read"] = True
                u = m.get("usage") or {}
                rec["tokens_out"] += int(u.get("output") or u.get("outputTokens") or 0)
            elif role == "toolResult":
                parts = []
                for part in content:
                    if isinstance(part, dict):
                        parts.append(str(part.get("text") or ""))
                    else:
                        parts.append(str(part))
                txt = "\n".join(parts)
                low = txt.lower()
                if "smart development superskill" in low or "skills/dev/skill.md" in low:
                    rec["skill_read"] = True
                if any(w in low for w in TEST_WORDS):
                    if re.search(r"\b\d+ passed\b|all tests passed|tests? passed", low):
                        rec["test_pass"] = True
                    if re.search(r"\b\d+ failed\b|tests? failed|failed,", low):
                        rec["test_fail"] = True
    rec["session_id"] = sid
    if sid == SELF_SESSION:
        rec["self_current"] = True
    return rec


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--index", default="/tmp/pi/rb-session-index.jsonl")
    ap.add_argument("--summary", default=None)
    args = ap.parse_args()

    per_agent = {}
    for agent, roots in ROOTS.items():
        roots = [r for r in roots if r.exists()]
        if not roots:
            per_agent[agent] = {}
            continue
        per_agent[agent] = rg_files(roots, MARKERS)
    all_paths = []
    for agent, files in per_agent.items():
        for p in files:
            all_paths.append((agent, p))

    records = []
    for agent, p in sorted(all_paths):
        try:
            rec = scan_codex(Path(p)) if agent == "codex" else (
                scan_pi(Path(p)) if agent == "pi" else None)
        except Exception as exc:
            rec = {"agent": agent, "path": p, "error": type(exc).__name__}
        if rec:
            rec["rg_markers"] = sorted(per_agent[agent].get(p, []))
            rec["dev_loaded"] = bool(rec.get("skill_read") and not rec.get("is_guardian")
                                     and not rec.get("self_current"))
            rec["dev_executed"] = bool(rec.get("dev_loaded")
                                       and rec.get("dev_receipts", 0) > 0)
            # Verified-good candidate: skill actually loaded in a user session, plus
            # measurable implementation/verification activity (tests passed or commits).
            rec["candidate_good"] = bool(
                rec["dev_loaded"] and not rec.get("is_subagent")
                and (rec.get("test_pass") or rec.get("commit_calls", 0) > 0)
                and (rec.get("test_calls", 0) > 0 or rec.get("edit_calls", 0) > 0))
            rec["verification_signal"] = bool(
                rec["dev_loaded"]
                and (rec.get("test_pass") or rec.get("commit_calls", 0) > 0))
            try:
                rec["bytes"] = Path(p).stat().st_size
            except OSError:
                rec["bytes"] = None
            records.append(rec)

    idx = Path(args.index)
    idx.parent.mkdir(parents=True, exist_ok=True)
    with idx.open("w") as fh:
        for r in records:
            fh.write(json.dumps(r) + "\n")

    def base(r):
        cwd = r.get("cwd") or ""
        return Path(cwd).name if cwd else "?"

    print(f"candidate files scanned: {len(records)}")
    by_agent = defaultdict(list)
    for r in records:
        by_agent[r["agent"]].append(r)
    for agent, rs in sorted(by_agent.items()):
        executed = [r for r in rs if r.get("dev_executed")]
        loaded = [r for r in rs if r.get("dev_loaded")]
        verified = [r for r in rs if r.get("verification_signal")]
        good = [r for r in rs if r.get("candidate_good")]
        guardian = [r for r in rs if r.get("is_guardian")]
        sub = [r for r in rs if r.get("is_subagent")]
        selfcur = [r for r in rs if r.get("self_current")]
        print(f"\n[{agent}] files={len(rs)} skill_read={sum(1 for r in rs if r.get('skill_read'))} "
              f"dev_loaded={len(loaded)} dev_executed(receipt)={len(executed)} "
              f"verification_signal={len(verified)} candidate_good={len(good)} "
              f"guardian={len(guardian)} subagent={len(sub)} self_current={len(selfcur)}")
        dates = sorted(r["date"] for r in loaded if r.get("date"))
        print("  dev_loaded date range:", (dates[0], dates[-1]) if dates else "-")
        print("  dev_loaded models:", Counter(r.get("model") for r in loaded).most_common(8))
        print("  dev_loaded projects:", Counter(base(r) for r in loaded).most_common(10))
        print("  verified projects:", Counter(base(r) for r in verified).most_common(10))
        print("  good signals: test_pass", sum(1 for r in good if r.get("test_pass")),
              "commit", sum(1 for r in good if r.get("commit_calls", 0) > 0),
              "test_fail_seen", sum(1 for r in good if r.get("test_fail")),
              "complete", sum(1 for r in good if r.get("complete")))
        print("  top verified sessions (metadata):")
        for r in sorted(verified, key=lambda x: -(x.get("tokens_out") or 0))[:8]:
            print("   ", r.get("date"), r.get("model"), base(r),
                  f"tok={r.get('tokens_out')} tools={r.get('tool_calls')} "
                  f"tests={r.get('test_calls')} pass={r.get('test_pass')} "
                  f"commit={r.get('commit_calls')} sub={r.get('is_subagent')} "
                  f"mb={round((r.get('bytes') or 0)/1e6,1)}")
    print(f"\nindex written: {idx}")

    if args.summary:
        lines = ["# Historical session mining (dev-skill traces)", "",
                 "Aggregate, metadata-only index of local coding-agent sessions. No source, "
                 "prompts or secrets copied. `skill_read` = dev SKILL.md content loaded into "
                 "the session. `dev_loaded` additionally excludes guardian reviews, self "
                 "session and non-user sessions. `verification_signal` = dev loaded plus a "
                 "passing test run or a git commit. `candidate_good` = user session with dev "
                 "loaded, test/commit evidence and test or edit activity. The literal "
                 "`Dev gates active:` receipt is rare in real sessions and kept only as a "
                 "bonus signal.", ""]
        for agent, rs in sorted(by_agent.items()):
            loaded = [r for r in rs if r.get("dev_loaded")]
            verified = [r for r in rs if r.get("verification_signal")]
            good = [r for r in rs if r.get("candidate_good")]
            lines += [f"## {agent}", "",
                      f"- candidate files: {len(rs)}",
                      f"- skill loaded/read: {sum(1 for r in rs if r.get('skill_read'))}",
                      f"- dev loaded (user sessions): {len(loaded)}",
                      f"- verification signal: {len(verified)}",
                      f"- candidate good: {len(good)}",
                      f"- guardian/subagent: "
                      f"{sum(1 for r in rs if r.get('is_guardian'))}/"
                      f"{sum(1 for r in rs if r.get('is_subagent'))}",
                      f"- models (dev loaded): "
                      f"{dict(Counter(r.get('model') for r in loaded).most_common(8))}",
                      f"- projects (dev loaded): "
                      f"{dict(Counter(base(r) for r in loaded).most_common(12))}",
                      f"- test_pass: {sum(1 for r in good if r.get('test_pass'))}, "
                      f"commit: {sum(1 for r in good if r.get('commit_calls', 0) > 0)}, "
                      f"saw_fail_then_pass: {sum(1 for r in good if r.get('test_fail') and r.get('test_pass'))}",
                      ""]
        Path(args.summary).write_text("\n".join(lines) + "\n")
        print("summary written:", args.summary)


if __name__ == "__main__":
    main()
