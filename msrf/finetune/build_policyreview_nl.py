#!/usr/bin/env python3
"""PolicyReview NL: plain-English expense claim narratives, same deterministic policy oracle."""
import argparse, hashlib, json, random
from pathlib import Path
from build_policyreview import POLICY, evaluate_claim, random_claim


def render_nl(c, rng=None):
    rng = rng or random.Random(0)
    parts = []
    cat = c['category']
    if cat == 'meal':
        amt = c['amount']
        opener = rng.choice([
            f"I bought myself lunch for ${amt:.2f}.",
            f"Personal meal claim: ${amt:.2f}.",
            f"Lunch on a workday cost ${amt:.2f}.",
        ])
        parts.append(opener)
        if c['alcohol']:
            parts.append(rng.choice(["The bill included a glass of wine.", "I had one beer with the meal."]))
        else:
            parts.append(rng.choice(["No alcohol was included.", "It was a non-alcoholic meal."]))
    elif cat == 'team_meal':
        parts.append(rng.choice([
            f"Team dinner for the group totaled ${c['amount']:.2f}.",
            f"We hosted a team meal; the bill came to ${c['amount']:.2f}.",
            f"Group meal claim: ${c['amount']:.2f}.",
        ]))
        parts.append("Prior VP approval was " + ("obtained." if c['vp_approval'] else "NOT obtained."))
    elif cat == 'lodging':
        per = c['amount'] / c['nights'] if c['nights'] else 0
        parts.append(rng.choice([
            f"Hotel stay for {c['nights']} nights at ${per:.2f} per night (total ${c['amount']:.2f}).",
            f"Lodging: {c['nights']} nights, ${c['amount']:.2f} total (${per:.2f}/night).",
        ]))
        parts.append("Prior manager approval was " + ("granted." if c['manager_approval'] else "NOT granted."))
    elif cat == 'flight':
        parts.append(rng.choice([
            f"Flight booked in {c['cabin']} class for ${c['amount']:.2f}.",
            f"Airfare: {c['cabin']} cabin, total ${c['amount']:.2f}.",
        ]))
        parts.append("VP approval was " + ("on file." if c['vp_approval'] else "NOT on file."))
    elif cat == 'mileage':
        parts.append(rng.choice([
            f"Claiming mileage for {c['miles']} miles; requested reimbursement ${c['amount']:.2f}.",
            f"Personal car used for {c['miles']} business miles; claim amount ${c['amount']:.2f}.",
        ]))
    else:
        parts.append(rng.choice([
            f"Equipment purchase: ${c['amount']:.2f}.",
            f"Bought equipment for ${c['amount']:.2f}.",
        ]))
        parts.append("Prior manager approval was " + ("granted." if c['manager_approval'] else "NOT granted."))
    parts.append("A receipt was " + ("attached." if c['receipt'] else "NOT attached."))
    if c['duplicate']:
        parts.append(rng.choice(["This is a duplicate claim submitted earlier.", "The same expense was already claimed."]))
    parts.append(rng.choice([
        f"Submitted {c['days']} days after purchase.",
        f"The purchase was made {c['days']} days before submission.",
    ]))
    return " ".join(parts)


def prompt_nl(c, rng):
    return ("You are an expense reviewer. Apply the policy below exactly to the employee's "
            "expense claim and decide whether it should be reimbursed.\n\n" + POLICY +
            "\nEmployee claim:\n" + render_nl(c, rng) + "\n\nReply with exactly APPROVE or REJECT.")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', required=True)
    ap.add_argument('--seed', type=int, default=20270115)
    args = ap.parse_args()
    out = Path(args.out); out.mkdir(parents=True, exist_ok=True)
    rng = random.Random(args.seed)
    quotas = {'train': 500, 'valid': 60, 'sealed': 240}
    need = {'APPROVE': sum(quotas.values()) // 2, 'REJECT': sum(quotas.values()) // 2}
    seen = set(); buckets = {'APPROVE': [], 'REJECT': []}
    tries = 0
    while any(len(v) < need[k] for k, v in buckets.items()):
        tries += 1
        if tries > 500000:
            raise SystemExit('not enough unique NL claims')
        c = random_claim(rng)
        text = render_nl(c, rng)
        if text in seen:
            continue
        seen.add(text)
        lab = evaluate_claim(c)
        if len(buckets[lab]) < need[lab]:
            buckets[lab].append((c, text, lab))
    rng.shuffle(buckets['APPROVE']); rng.shuffle(buckets['REJECT'])
    splits = {k: [] for k in quotas}
    for lab in ('APPROVE', 'REJECT'):
        items = buckets[lab]; idx = 0
        for split, n in quotas.items():
            take = items[idx:idx + n // 2]; idx += n // 2
            for c, text, l in take:
                splits[split].append((c, text, l))
    meta = {'name': 'PolicyReview NL', 'seed': args.seed}
    allout = {}
    for split, items in splits.items():
        rng.shuffle(items)
        rows = []
        for i, (c, text, lab) in enumerate(items):
            rows.append({'id': f'policynl_{split}_{i:04d}',
                         'prompt': prompt_nl(c, random.Random(args.seed + i)),
                         'expected': lab, 'claim': c, 'claim_text': text})
        allout[split] = rows
        if split in ('train', 'valid'):
            with open(out / f'{split}.jsonl', 'w') as f:
                for r in rows:
                    f.write(json.dumps({'messages': [
                        {'role': 'user', 'content': r['prompt']},
                        {'role': 'assistant', 'content': r['expected']}]}) + '\n')
    sealed = allout['sealed']
    (out / 'sealed.jsonl').write_text('\n'.join(json.dumps(r) for r in sealed) + '\n')
    (out / 'test.jsonl').write_text('\n'.join(json.dumps({'messages': [{'role': 'user', 'content': r['prompt']}, {'role': 'assistant', 'content': r['expected']}]}) for r in sealed[:10]) + '\n')
    meta['counts'] = {s: len(v) for s, v in allout.items()}
    meta['labels'] = {s: {lab: sum(1 for r in v if r['expected'] == lab) for lab in ('APPROVE', 'REJECT')} for s, v in allout.items()}
    meta['sealed_sha256'] = hashlib.sha256((out / 'sealed.jsonl').read_bytes()).hexdigest()
    (out / 'meta.json').write_text(json.dumps(meta, indent=1) + '\n')
    print('wrote', meta)


if __name__ == '__main__':
    main()
