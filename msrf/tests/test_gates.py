"""Unit tests for MSRF process gates (stdlib unittest, no GPU).

Run:  python3 -m unittest discover -s msrf/tests -p 'test_*.py' -v
"""
from __future__ import annotations

import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
MSRF = REPO / "msrf"


def load(rel: str, name: str):
    spec = importlib.util.spec_from_file_location(name, MSRF / rel)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


stats = load("eval/stats.py", "msrf_stats")
audit = load("datagen/audit_traces.py", "msrf_audit")
calib = load("rl/calib_pool.py", "msrf_calib")
contract = load("eval/contract_check.py", "msrf_contract")
provenance = load("eval/provenance.py", "msrf_provenance")


class TestStatsRegrade(unittest.TestCase):
    def test_regrade_ignores_stale_correct_flag(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            dataset = [{"id": "x", "expected": "Yes", "expected_type": "text",
                        "query": "Is the sky blue?"}]
            result = {"rows": [{"id": "x", "expected": "Yes", "expected_type": "text",
                                "out": "FINAL ANSWER: No", "correct": True}]}
            (root / "ds.json").write_text(json.dumps(dataset))
            (root / "res.json").write_text(json.dumps(result))
            rows = json.loads((root / "ds.json").read_text())
            ds = {r["id"]: r for r in rows}
            verifier = stats.load_verifier()
            scores = stats.regrade(str(root / "res.json"), ds, verifier)
            self.assertFalse(scores["x"], "stale correct=true must not survive regrade")

    def test_mcnemar_and_wilson_sanity(self):
        self.assertEqual(stats.exact_mcnemar({"a": True}, {"a": True}), (0, 0, 1.0))
        a_only, b_only, p = stats.exact_mcnemar(
            {"a": True, "b": False, "c": False}, {"a": False, "b": True, "c": False})
        self.assertEqual((a_only, b_only), (1, 1))
        self.assertAlmostEqual(p, 1.0)
        lo, hi = stats.wilson(21, 24)
        self.assertLess(lo, 21 / 24)
        self.assertGreater(hi, 21 / 24)

    def test_capped_output_cannot_pass_by_lucky_fallback(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            ds = {"x": {"id": "x", "expected": "1", "expected_type": "number", "query": "count"}}
            result = {"run_manifest": {"max_tokens": 20}, "rows": [{
                "id": "x", "out": "long derivation contains a final-looking number 1 but no final line", "out_tokens": 20,
                "capped": True, "correct": True,
            }]}
            path = root / "capped.json"; path.write_text(json.dumps(result))
            scores = stats.regrade(str(path), ds, stats.load_verifier())
            self.assertFalse(scores["x"], "capped output must be no-answer even if fallback matches")

    def test_compare_rejects_missing_output(self):
        rows = {"rows": [{"id": "x"}]}
        verifier = stats.load_verifier()
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
            json.dump(rows, f)
            path = f.name
        with self.assertRaises(ValueError):
            stats.regrade(path, {"x": {"expected": "1", "expected_type": "number", "query": "q"}},
                          verifier)


class TestTraceAudit(unittest.TestCase):
    def test_missing_stage_and_zero_switch_detected(self):
        good = {"completion": [{"content": "[FRAME] [ROUTE] [REASON] [REOPEN] [ANSWER] "
                                          "FINAL ANSWER: 1"}]}
        rows = [good, good]
        s = audit.audit(rows)
        self.assertEqual(s["switch"], 0)
        self.assertEqual(s["missing_stage"]["[FRAME]"], 0)
        errs = audit.check(s, min_switch=0.15, max_mean_chars=None)
        self.assertTrue(any("switch rate" in e for e in errs))
        broken = {"completion": [{"content": "FINAL ANSWER: 1"}]}
        self.assertEqual(audit.audit([broken])["missing_stage"]["[ROUTE]"], 1)


class TestCalibration(unittest.TestCase):
    def test_capped_samples_excluded(self):
        samples = [
            {"ok": True, "finish_reason": "stop"},
            {"ok": False, "finish_reason": "length"},  # cap hit -> invalid sample
        ]
        s = calib.summarise(samples)
        self.assertEqual(s["n_valid"], 1)
        self.assertEqual(s["capped"], 1)
        self.assertEqual(s["pass_rate"], 1.0)


class TestProvenance(unittest.TestCase):
    def test_runner_mismatch_is_rejected(self):
        a = {k: 1 for k in provenance.PAIR_FIELDS}; b = dict(a); b['runner'] = 'batch'
        self.assertTrue(any('runner differs' in e for e in provenance.check_pair(a, b)))

    def test_prompt_may_differ_as_declared_experiment_variable(self):
        a = {k: 1 for k in provenance.PAIR_FIELDS}; b = dict(a)
        self.assertEqual(provenance.check_pair(a, b), [])


class TestContract(unittest.TestCase):
    def test_static_contract_passes(self):
        self.assertEqual(contract.static_checks(MSRF), [])

    def test_prompt_render_is_chat_and_thinking_off(self):
        class FakeTok:
            def apply_chat_template(self, messages, **kw):
                assert kw.get("enable_thinking") is False
                return "<|im_start|>user\n" + messages[0]["content"] + "<|im_end|>\n" + \
                       "<|im_start|>assistant\n<think>\n\n</think>\n\n"
        tmpl = "Q: {{query}}\nGive your final answer on its own line as: FINAL ANSWER: <answer>\n"
        rendered = contract.render_eval(FakeTok(), tmpl, "hi")
        self.assertIn("<|im_start|>assistant", rendered)
        self.assertIn("</think>", rendered)


if __name__ == "__main__":
    unittest.main()
