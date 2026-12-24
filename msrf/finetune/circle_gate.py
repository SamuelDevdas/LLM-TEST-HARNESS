#!/usr/bin/env python3
"""Executable anti-circling branch gate.

Reads a proposal JSON (or stdin) and returns PROCEED or CIRCLE with triggered hints.
Policy is Section 8 of the experiment-review skill: any 2 hints stop; closed-branch
variants without a recorded reopen, exposed-sealed reuse, and no-decision-change runs
are single-hint stops.

Proposal fields (defaults in parentheses):
  branch_status "OPEN"; reopen_recorded false; new_task_reality false;
  new_intervention false; new_model false; change_scope "none";
  family_synthetic false; prior_dev_iterations 0; prior_baseline_bad_streak 0;
  prior_negative_screens 0; sealed_exposed_reuse false; fresh_sealed false;
  synthetic_gpu_min 0; can_change_decision true; uncleared_screen false;
  scale_run false; prereq_clear false
"""
import argparse
import json
import sys

CLOSED = {'CLOSED', 'NEGATIVE_CLOSED', 'POSITIVE_CLOSED', 'BLOCKED'}
SYNTH_TWEAKS = {'synthetic_variant', 'prompt_wording', 'seed_only', 'hyperparam', 'mutation', 'generator', 'tiny_sft'}


def gate(p):
    g = lambda k, d=None: p.get(k, d)
    branch = str(g('branch_status', 'OPEN')).upper()
    reopen_ok = bool(g('reopen_recorded', False)) and any(bool(g(k, False)) for k in ('new_task_reality', 'new_intervention', 'new_model'))
    hints = []
    if branch in CLOSED and not reopen_ok:
        hints.append('closed_branch_variant')
    if bool(g('family_synthetic', False)) and str(g('change_scope', 'none')) in SYNTH_TWEAKS and not bool(g('new_task_reality', False)):
        hints.append('synthetic_tweak')
    if int(g('prior_baseline_bad_streak', 0)) >= 2:
        hints.append('baseline_ceiling_floor_twice')
    if int(g('prior_negative_screens', 0)) >= 2:
        hints.append('two_negative_screens')
    if bool(g('sealed_exposed_reuse', False)) and not bool(g('fresh_sealed', False)):
        hints.append('exposed_sealed_reuse')
    if bool(g('family_synthetic', False)) and (int(g('prior_dev_iterations', 0)) >= 2 or int(g('synthetic_gpu_min', 0)) > 30):
        hints.append('synthetic_budget_exceeded')
    if not bool(g('can_change_decision', True)):
        hints.append('cannot_change_decision')
    if bool(g('uncleared_screen', False)) and bool(g('scale_run', False)):
        hints.append('scale_without_clear_screen')
    critical = {'closed_branch_variant', 'exposed_sealed_reuse', 'cannot_change_decision'}
    decision = 'CIRCLE' if (any(h in critical for h in hints) or len(hints) >= 2) else 'PROCEED'
    reasons = []
    if hints:
        reasons = [f'circle hint: {h}' for h in hints]
    if decision == 'PROCEED' and reopen_ok:
        reasons.append('closed branch reopened with recorded new variable/data/model')
    return {'decision': decision, 'hints': hints, 'reasons': reasons,
            'critical': any(h in critical for h in hints)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--proposal', help='JSON file; omit to read stdin')
    args = ap.parse_args()
    raw = open(args.proposal).read() if args.proposal else sys.stdin.read()
    p = json.loads(raw)
    out = gate(p)
    print(json.dumps(out, indent=2))
    if out['decision'] == 'CIRCLE':
        raise SystemExit(2)


if __name__ == '__main__':
    main()
