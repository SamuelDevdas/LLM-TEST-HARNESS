#!/usr/bin/env python3
"""Shared evaluation provenance: hash the exact contract and reject invalid A/B pairs."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path


PAIR_FIELDS = (
    "model_id", "runner", "dataset_sha256", "grader_sha256", "chat_template_sha256",
    "sampler", "max_tokens", "thinking", "prompt_role", "batch_size",
)


def sha256_file(path: str | Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def sha256_path(path: str | Path | None) -> str | None:
    if not path:
        return None
    p = Path(path)
    if p.is_file():
        return sha256_file(p)
    if not p.is_dir():
        return None
    h = hashlib.sha256()
    for child in sorted(x for x in p.rglob('*') if x.is_file()):
        h.update(str(child.relative_to(p)).encode())
        h.update(bytes.fromhex(sha256_file(child)))
    return h.hexdigest()


def is_reserved_holdout(dataset_path: str | Path, reserved_path: str | Path | None = None) -> bool:
    rp = Path(reserved_path) if reserved_path else Path(__file__).resolve().parent / "holdout_reserved.json"
    if not rp.exists():
        return False
    reserved = json.loads(rp.read_text())
    if Path(dataset_path).resolve() != Path(reserved["dataset"]).resolve():
        return False
    if sha256_file(dataset_path) != reserved["sha256"]:
        raise RuntimeError("reserved holdout hash changed; refuse treating it as untouched")
    return True


def model_fingerprint(model_path: str | Path) -> str:
    """Fast file inventory fingerprint (names/sizes/mtime), avoiding hashing multi-GB weights."""
    p = Path(model_path)
    h = hashlib.sha256()
    if not p.exists():
        return 'missing'
    files = sorted(x for x in p.rglob('*') if x.is_file())
    for f in files:
        st = f.stat()
        h.update(f'{f.relative_to(p)}:{st.st_size}:{st.st_mtime_ns}\\n'.encode())
    return h.hexdigest()


def build_manifest(*, model_id: str, adapter: str | None, runner: str,
                   dataset_path: str | Path, grader_path: str | Path,
                   prompt_path: str | Path, prompt_text: str,
                   chat_template: str, sampler: dict, max_tokens: int,
                   thinking: bool, prompt_role: str, batch_size: int | None) -> dict:
    data = {
        "schema": 1,
        "model_id": model_id,
        "model_fingerprint": model_fingerprint(model_id),
        "adapter": adapter,
        "adapter_sha256": sha256_path(adapter),
        "runner": runner,
        "dataset_path": str(dataset_path),
        "dataset_sha256": sha256_file(dataset_path),
        "grader_sha256": sha256_file(grader_path),
        "prompt_path": str(prompt_path),
        "prompt_sha256": hashlib.sha256(prompt_text.encode()).hexdigest(),
        "chat_template_sha256": hashlib.sha256(chat_template.encode()).hexdigest(),
        "sampler": sampler,
        "max_tokens": int(max_tokens),
        "thinking": bool(thinking),
        "prompt_role": prompt_role,
        "batch_size": batch_size,
    }
    compatible = {k: data[k] for k in PAIR_FIELDS}
    data["compatibility_sha256"] = hashlib.sha256(
        json.dumps(compatible, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()
    return data


def check_pair(a: dict | None, b: dict | None, *, allow_legacy: bool = False,
               allow_differences: tuple[str, ...] = ()) -> list[str]:
    """Return mismatch reasons. Prompt/adapter may vary; other differences need explicit declaration."""
    if not a or not b:
        if allow_legacy:
            return ["legacy result missing provenance; runner/settings equality cannot be verified"]
        return ["run manifest missing; rerun both sides with a provenance-aware runner (or explicitly --allow-legacy)"]
    unknown = set(allow_differences) - set(PAIR_FIELDS)
    if unknown:
        return [f"unknown allowed manifest fields: {sorted(unknown)}"]
    return [f"{key} differs: A={a.get(key)!r}, B={b.get(key)!r}"
            for key in PAIR_FIELDS if key not in allow_differences and a.get(key) != b.get(key)]
