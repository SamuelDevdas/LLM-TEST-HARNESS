#!/usr/bin/env python3
"""PolicyReview: universal expense-policy approve/reject benchmark with deterministic oracle.

Policy is explicit; every claim is labelled by applying the policy function. Splits are
item-disjoint and balanced. Outputs train/valid/test chat JSONL + sealed eval JSONL.
"""
import argparse, hashlib, json, random
from pathlib import Path

POLICY = """Expense policy (apply exactly):
1. Duplicate claims are rejected. Claims submitted more than 30 days after purchase are rejected.
2. Meals: reimbursable up to $50 per day. Alcohol is never reimbursable. A receipt is required when the claimed amount is more than $25.
3. Team meals: an itemized receipt is required. Prior VP approval is required when the total is more than $200.
4. Lodging: a receipt is required. Reimbursable up to $180 per night. Trips longer than 3 nights require prior manager approval.
5. Flights: a receipt is required. Economy class is allowed up to $1500. Business class requires prior VP approval and is allowed up to $3000.
6. Mileage: reimbursable at $0.65 per mile up to 500 miles. Claimed amount may not exceed miles x $0.65.
7. Equipment: a receipt is required. Amounts more than $300 require prior manager approval.
"""


def evaluate_claim(c):
    if c['duplicate']:
        return 'REJECT'
    if c['days'] > 30:
        return 'REJECT'
    cat = c['category']
    if cat == 'meal':
        if c['alcohol'] or c['amount'] > 50:
            return 'REJECT'
        if c['amount'] > 25 and not c['receipt']:
            return 'REJECT'
        return 'APPROVE'
    if cat == 'team_meal':
        if not c['receipt']:
            return 'REJECT'
        if c['amount'] > 200 and not c['vp_approval']:
            return 'REJECT'
        return 'APPROVE'
    if cat == 'lodging':
        if not c['receipt'] or c['nights'] <= 0:
            return 'REJECT'
        if c['amount'] / c['nights'] > 180:
            return 'REJECT'
        if c['nights'] > 3 and not c['manager_approval']:
            return 'REJECT'
        return 'APPROVE'
    if cat == 'flight':
        if not c['receipt']:
            return 'REJECT'
        if c['cabin'] == 'business':
            if not c['vp_approval'] or c['amount'] > 3000:
                return 'REJECT'
        else:
            if c['amount'] > 1500:
                return 'REJECT'
        return 'APPROVE'
    if cat == 'mileage':
        if c['miles'] <= 0 or c['miles'] > 500:
            return 'REJECT'
        if c['amount'] > c['miles'] * 0.65 + 1e-9:
            return 'REJECT'
        return 'APPROVE'
    if cat == 'equipment':
        if not c['receipt']:
            return 'REJECT'
        if c['amount'] > 300 and not c['manager_approval']:
            return 'REJECT'
        return 'APPROVE'
    return 'REJECT'


def render_claim(c):
    lines = [
        f"Category: {c['category']}",
        f"Amount: ${c['amount']:.2f}",
        f"Receipt attached: {'yes' if c['receipt'] else 'no'}",
        f"Days since purchase: {c['days']}",
        f"Duplicate claim: {'yes' if c['duplicate'] else 'no'}",
    ]
    if c['category'] in ('meal', 'team_meal'):
        lines.append(f"Alcohol included: {'yes' if c['alcohol'] else 'no'}")
    if c['category'] == 'team_meal':
        lines.append(f"VP approval: {'yes' if c['vp_approval'] else 'no'}")
    if c['category'] == 'lodging':
        lines.append(f"Nights: {c['nights']}")
        lines.append(f"Manager approval: {'yes' if c['manager_approval'] else 'no'}")
    if c['category'] == 'flight':
        lines.append(f"Cabin class: {c['cabin']}")
        lines.append(f"VP approval: {'yes' if c['vp_approval'] else 'no'}")
    if c['category'] == 'mileage':
        lines.append(f"Miles: {c['miles']}")
    if c['category'] == 'equipment':
        lines.append(f"Manager approval: {'yes' if c['manager_approval'] else 'no'}")
    return '\n'.join(lines)


def prompt_for(c):
    return ("You are an expense reviewer. Apply the policy below exactly and decide whether "
            "this single expense claim should be reimbursed.\n\n" + POLICY +
            "\nClaim:\n" + render_claim(c) + "\n\nReply with exactly APPROVE or REJECT.")


def random_claim(rng):
    cat = rng.choice(['meal', 'team_meal', 'lodging', 'flight', 'mileage', 'equipment'])
    receipt = rng.random() < 0.65
    days = rng.choice([0, 1, 5, 10, 12, 20, 25, 30, 31, 35, 45])
    duplicate = rng.random() < 0.12
    c = {'category': cat, 'amount': 0.0, 'receipt': receipt, 'days': days,
         'duplicate': duplicate, 'alcohol': False, 'vp_approval': False,
         'manager_approval': False, 'nights': 0, 'cabin': 'economy', 'miles': 0}
    if cat == 'meal':
        c['amount'] = rng.choice([8, 12, 18, 22, 24, 25, 26, 30, 35, 40, 48, 50, 51, 55, 65])
        c['alcohol'] = rng.random() < 0.22
    elif cat == 'team_meal':
        c['amount'] = rng.choice([40, 80, 150, 199, 200, 201, 250, 320])
        c['vp_approval'] = rng.random() < 0.45
    elif cat == 'lodging':
        c['nights'] = rng.choice([1, 2, 3, 4, 5, 7])
        per = rng.choice([100, 140, 179, 180, 181, 210, 260])
        c['amount'] = float(per * c['nights'])
        c['manager_approval'] = rng.random() < 0.5
        receipt = rng.random() < 0.8
        c['receipt'] = receipt
    elif cat == 'flight':
        c['cabin'] = rng.choice(['economy', 'economy', 'economy', 'business'])
        c['amount'] = rng.choice([180, 400, 800, 1200, 1499, 1500, 1501, 1800, 2500, 3000, 3001])
        c['vp_approval'] = rng.random() < 0.55
        receipt = rng.random() < 0.85
        c['receipt'] = receipt
    elif cat == 'mileage':
        c['miles'] = rng.choice([0, 10, 100, 250, 400, 499, 500, 501, 600, 750])
        maxamt = round(c['miles'] * 0.65, 2)
        c['amount'] = rng.choice([0, round(maxamt * 0.8, 2), maxamt, round(maxamt + 5, 2), round(maxamt + 30, 2)])
    else:
        c['amount'] = rng.choice([25, 50, 120, 250, 299, 300, 301, 400, 650, 900])
        c['manager_approval'] = rng.random() < 0.45
        receipt = rng.random() < 0.75
        c['receipt'] = receipt
    return c


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', required=True)
    ap.add_argument('--seed', type=int, default=20270114)
    args = ap.parse_args()
    out = Path(args.out); out.mkdir(parents=True, exist_ok=True)
    rng = random.Random(args.seed)
    quotas = {'train': 500, 'valid': 60, 'sealed': 240}
    need = {'APPROVE': sum(quotas.values()) // 2, 'REJECT': sum(quotas.values()) // 2}
    seen = set(); buckets = {'APPROVE': [], 'REJECT': []}
    attempts = 0
    while any(len(v) < need[k] for k, v in buckets.items()):
        attempts += 1
        if attempts > 300000:
            raise SystemExit(f'could not generate enough unique claims: { {k: len(v) for k, v in buckets.items()} }')
        c = random_claim(rng)
        text = render_claim(c)
        if text in seen:
            continue
        seen.add(text)
        lab = evaluate_claim(c)
        if len(buckets[lab]) < need[lab]:
            buckets[lab].append((c, text, lab))
    rng.shuffle(buckets['APPROVE']); rng.shuffle(buckets['REJECT'])
    # collect equal numbers per split from each label
    split_rows = {k: [] for k in quotas}
    for lab in ('APPROVE', 'REJECT'):
        items = buckets[lab]
        # interleave labels into each split balanced
        idx = 0
        for split, n in quotas.items():
            take = items[idx:idx + n // 2]
            idx += n // 2
            for c, text, l in take:
                split_rows[split].append((c, text, l))
    all_rows = []
    for split, items in split_rows.items():
        rng.shuffle(items)
        for i, (c, text, lab) in enumerate(items):
            row = {'id': f'policy_{split}_{i:04d}', 'prompt': prompt_for(c),
                   'expected': lab, 'claim': c, 'claim_text': text}
            all_rows.append(row)
        if split in ('train', 'valid'):
            with open(out / f'{split}.jsonl', 'w') as f:
                for r in all_rows[-len(items):]:
                    f.write(json.dumps({'messages': [
                        {'role': 'user', 'content': r['prompt']},
                        {'role': 'assistant', 'content': r['expected']}]}) + '\n')
    sealed = [r for r in all_rows if r['id'].startswith('policy_sealed_')]
    (out / 'sealed.jsonl').write_text('\n'.join(json.dumps(r) for r in sealed) + '\n')
    (out / 'test.jsonl').write_text('\n'.join(json.dumps({'messages': [{'role': 'user', 'content': r['prompt']}, {'role': 'assistant', 'content': r['expected']}]}) for r in sealed[:10]) + '\n')
    meta = {'name': 'PolicyReview expense claims', 'seed': args.seed,
            'counts': {s: len(v) for s, v in split_rows.items()},
            'labels': {s: {lab: sum(1 for _, _, l in v if l == lab) for lab in ('APPROVE', 'REJECT')} for s, v in split_rows.items()},
            'sealed_sha256': hashlib.sha256((out / 'sealed.jsonl').read_bytes()).hexdigest()}
    (out / 'meta.json').write_text(json.dumps(meta, indent=1) + '\n')
    print('wrote', meta)


if __name__ == '__main__':
    main()
