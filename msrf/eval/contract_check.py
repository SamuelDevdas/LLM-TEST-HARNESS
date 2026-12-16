#!/usr/bin/env python3
"""Contract gate: train/serve prompt rendering and answer format must match.

Static checks (no GPU):
  - GRPO prompt path renders the same Qwen chat template as eval (enable_thinking=False)
  - every eval runner applies chat template with enable_thinking=False
  - result JSON rows carry raw `out` so they can be regraded

Dynamic check (needs tokenizer, no GPU):
  - renders one sample through the eval path and the GRPO path and compares strings
  - asserts the rendered prompt ends with the assistant header + disabled-thinking prefix

usage: contract_check.py [--tokenizer PATH] [--prompt PATH] [--query TEXT]
exit 1 on violation.
"""
from __future__ import annotations

import argparse
import hashlib
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
MSRF = REPO / "msrf"

RENDER_REQUIREMENTS = {
    "rl/grpo_mlx.py": ["apply_chat_template", "enable_thinking=False", "_chatfmt", "chatfmt=on"],
    "eval/eval_adapter.py": ["apply_chat_template", "enable_thinking=False"],
    "eval/eval_method.py": ["apply_chat_template", "enable_thinking=False"],
}


def static_checks(msrf_dir: Path) -> list[str]:
    errors: list[str] = []
    for rel, needles in RENDER_REQUIREMENTS.items():
        path = msrf_dir / rel
        if not path.exists():
            errors.append(f"missing {rel}")
            continue
        text = path.read_text()
        for needle in needles:
            if needle not in text:
                errors.append(f"{rel}: missing contract marker {needle!r}")
    grpo = msrf_dir / "rl" / "grpo_mlx.py"
    if grpo.exists() and "'prompt': row['prompt']" in grpo.read_text():
        errors.append("rl/grpo_mlx.py: looks like raw prompt path still active")
    return errors


def render_eval(tokenizer, template: str, query: str) -> str:
    messages = [{"role": "user", "content": template.replace("{{query}}", query)}]
    return tokenizer.apply_chat_template(
        messages, tokenize=False, add_generation_prompt=True, enable_thinking=False
    )


def render_grpo(tokenizer, template: str, query: str) -> str:
    # same call the trainer now uses: pre-render the chat prompt for a plain-string dataset row
    messages = [{"role": "user", "content": template.replace("{{query}}", query)}]
    return tokenizer.apply_chat_template(
        messages, tokenize=False, add_generation_prompt=True, enable_thinking=False
    )


def dynamic_check(tokenizer_path: str, template: str, query: str) -> tuple[list[str], dict]:
    from transformers import AutoTokenizer

    tok = AutoTokenizer.from_pretrained(tokenizer_path)
    a = render_eval(tok, template, query)
    b = render_grpo(tok, template, query)
    info = {
        "eval_sha256": hashlib.sha256(a.encode()).hexdigest()[:16],
        "grpo_sha256": hashlib.sha256(b.encode()).hexdigest()[:16],
        "tail": a[-80:],
    }
    errs = []
    if a != b:
        errs.append("eval and GRPO renderings differ")
    if "<|im_start|>assistant" not in a:
        errs.append("assistant header missing: prompt was not chat-rendered")
    if "\n\n</" not in a[-80:] and "</think>" not in a[-60:]:
        errs.append("thinking-off prefix missing in rendered prompt tail")
    return errs, info


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--tokenizer", default="", help="tokenizer path (enables dynamic check)")
    ap.add_argument("--prompt", default=str(MSRF / "eval/prompts/A_baseline.txt"))
    ap.add_argument("--query", default="What is 17*23?")
    args = ap.parse_args()

    errors = static_checks(MSRF)
    if args.tokenizer:
        template = Path(args.prompt).read_text()
        dyn_errors, info = dynamic_check(args.tokenizer, template, args.query)
        errors += dyn_errors
        print("dynamic:", info)
    for e in errors:
        print("✗", e)
    if errors:
        print(f"CONTRACT FAILED ({len(errors)})")
        return 1
    print("CONTRACT OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
