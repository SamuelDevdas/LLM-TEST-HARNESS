"""Phase 2: automatic skill discovery vs explicit inline guidance.

Two arms on the frozen Review Bench v1 packets (round r, plain packet = no inline guide):
  advertised : Pi discovers the 3 sanitised skills (skill names/descriptions in system
               prompt) but tools are disabled -> advertisement-only effect.
  autoload   : Pi discovers the skills and has only the `read` tool; the model must
               choose to read a SKILL.md and apply it. Tool calls are recorded.
Skill bodies are byte-identical to the inline GUIDE components in ablate.py; only the
presentation mechanism differs. Receipts use the frozen plain packet digest and arm
"plain" so score.evaluate scores them unchanged; run dir + sidecars record the arm.
"""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time

DEFAULT_BENCH = ("/Users/samue/Desktop/1-QUICK REFERENCE/reference_projects/"
                 "SD-PersonalToolbox/utils/review-bench")
BENCH = Path(os.environ.get("REVIEW_BENCH_DIR", DEFAULT_BENCH))
sys.path.insert(0, str(BENCH))
import bench  # noqa: E402
from cases import digest, packet  # noqa: E402
from score import evaluate  # noqa: E402
from ablate import COMPONENTS  # noqa: E402
from run_with_metrics import bearer, diff, snapshot  # noqa: E402

DESCRIPTIONS = {
    "dev": ("Smart development superskill for building, fixing, shipping, hardening, "
            "scoping, continuing and verifying software. Use to build, implement, fix, "
            "continue, harden, test or verify; reads project rules, activates relevant "
            "lifecycle gates and requires tests."),
    "root-cause": ("Debug any bug or improve any process: Five Whys with defence in depth. "
                   "Use for root cause analysis, corrective action, recurring failures, "
                   "unclear causes or incidents."),
    "pipeline-blindspot-audit": ("Audit pipeline blind spots by comparing independent "
                                 "expected outcomes with actual outputs. Use for missing, "
                                 "duplicated, delayed or misclassified items and coverage "
                                 "checks with an independent oracle."),
}


def make_profile(dest, source, enabled_skills):
    dest.mkdir(parents=True, exist_ok=True)
    for name in ("settings.json", "models.json", "auth.json"):
        src = source / name
        if src.exists():
            shutil.copy2(src, dest / name)
    skills = dest / "skills"
    for comp, slug in (("dev", "dev"), ("root", "root-cause"), ("blind", "pipeline-blindspot-audit")):
        if comp not in enabled_skills:
            continue
        d = skills / slug
        d.mkdir(parents=True, exist_ok=True)
        body = COMPONENTS[comp]
        desc = DESCRIPTIONS[slug].replace('"', '\\"')
        (d / "SKILL.md").write_text(
            f"---\nname: {slug}\ndescription: \"{desc}\"\n---\n\n{body}\n")


def pi_result(output, provider, model, allow_tools):
    texts = []
    tool_calls = []
    for line in output.splitlines():
        if not line.strip():
            continue
        event = json.loads(line)
        if event.get("type") == "tool_execution_start":
            if not allow_tools:
                raise ValueError("Unexpected tool event")
            continue
        if event.get("type") != "message_end":
            continue
        msg = event["message"]
        if msg.get("role") != "assistant":
            continue
        if (msg.get("provider"), msg.get("model"), msg.get("stopReason")) != (provider, model, "stop"):
            raise ValueError("Unconfirmed model or incomplete response")
        parts = msg.get("content", [])
        for part in parts:
            if part["type"] == "toolCall":
                if not allow_tools:
                    raise ValueError("Unexpected tool call")
                tool_calls.append({"name": part.get("name"),
                                   "arguments": part.get("arguments")})
            elif part["type"] not in ("text", "thinking"):
                raise ValueError("Unexpected response part")
        texts.append("".join(p["text"] for p in parts if p["type"] == "text"))
    if len(texts) != 1 or not texts[0].strip():
        raise ValueError("Expected one nonempty assistant reply")
    return texts[0], tool_calls


def run_pi(profile, provider, model, timeout, prompt, root, arm):
    cmd = ["pi", "--agent-dir", str(profile), "--mode", "json", "--no-session",
           "--no-extensions", "--no-mcp", "--no-context-files",
           "--no-prompt-templates", "--provider", provider, "--model", model]
    # Restrict discovery to only our sanitised skills (global ~/.agents palette off).
    cmd.append("--no-skills")
    if arm == "autodiscover":
        cmd += ["--tools", "read"]
        for slug in ("dev", "root-cause", "pipeline-blindspot-audit"):
            cmd += ["--skill", str(profile / "skills" / slug)]
    elif arm == "tool-control":
        cmd += ["--tools", "read"]
    else:
        cmd.append("--no-tools")
    cmd += ["-p", prompt]
    cp = subprocess.run(cmd, cwd=root, text=True, capture_output=True, timeout=timeout,
                        env={**os.environ, "PI_OFFLINE": "1"})
    if cp.returncode:
        print(f"pi exit {cp.returncode}: {cp.stderr.strip()[:300]}", file=sys.stderr)
        return cp.returncode, "", []
    try:
        text, calls = pi_result(cp.stdout, provider, model, arm == "autodiscover")
        return 0, text, calls
    except (ValueError, TypeError, KeyError):
        return 65, "", []


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--provider", default="omlx")
    ap.add_argument("--model", required=True)
    ap.add_argument("--rounds", type=int, default=4)
    ap.add_argument("--arm", choices=["autodiscover", "tool-control"], required=True)
    ap.add_argument("--timeout", type=int, default=300)
    ap.add_argument("--allow-incomplete", action="store_true")
    ap.add_argument("--output", type=Path, required=True)
    args = ap.parse_args()

    os.umask(0o077)
    n24 = Path.home() / ".nvm/versions/node/v24.15.0/bin"
    if n24.is_dir():
        os.environ["PATH"] = str(n24) + os.pathsep + os.environ.get("PATH", "")
    os.environ["PI_OFFLINE"] = "1"
    devnull = os.open(os.devnull, os.O_RDONLY)
    os.dup2(devnull, 0)
    source = Path(os.getenv("PI_CODING_AGENT_DIR", "~/.pi/agent")).expanduser()
    provider, model = bench.local_model(source, args.provider, args.model)
    out = args.output
    out.mkdir(parents=True, exist_ok=False, mode=0o700)
    prof = (out / "agent-profile").resolve()
    make_profile(prof, source, {"dev", "root", "blind"})
    key = bearer()
    (out / "run-config.json").write_text(json.dumps({
        "model": provider + "/" + model, "arm": args.arm,
        "skills": (["dev", "root-cause", "pipeline-blindspot-audit"]
                   if args.arm == "autodiscover" else []),
        "tools": "read",
        "note": "skill bodies identical to inline GUIDE components",
        "timeout_seconds": args.timeout, "rounds": args.rounds,
        "stdin": "/dev/null", "PI_OFFLINE": "1"}, indent=2) + "\n")
    for rnd in range(args.rounds):
        prompt, _ = packet(rnd, False)
        dest = out / f"pi-{rnd}-plain.json"
        before = snapshot(key)
        with dest.open("x") as fh:
            info = dict(client="pi", model=provider + "/" + model, round=rnd,
                        arm="plain", sha256=digest(prompt))
            t0 = time.monotonic()
            calls = []
            with tempfile.TemporaryDirectory(prefix="review-") as folder:
                try:
                    status, reply, calls = run_pi(prof, provider, model, args.timeout,
                                                  prompt, Path(folder), args.arm)
                except Exception:
                    status, reply = 70, ""
            info.update(seconds=round(time.monotonic() - t0, 2), exit=status, text=reply)
            json.dump(info, fh, indent=2)
            fh.write("\n")
        after = snapshot(key)
        res = evaluate(info)
        (out / f"metrics-{rnd}-plain.json").write_text(json.dumps({
            "round": rnd, "arm": args.arm, "seconds": info["seconds"],
            "exit": info["exit"], "tool_calls": calls,
            "before": before, "after": after, "delta": diff(before, after)}, indent=2) + "\n")
        print(f"round {rnd} arm={args.arm} exit={status} sec={info['seconds']} "
              f"exact={res['exact']}/15 verdict={res['verdict']}/45 bits={res['bits']}/90 "
              f"contra={res['contradictions']} complete={res['complete']} "
              f"tools={[c.get('name') for c in calls]}", flush=True)
        if status or not res["complete"]:
            if not args.allow_incomplete:
                print("Incomplete; stopping without retry.", file=sys.stderr)
                return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
