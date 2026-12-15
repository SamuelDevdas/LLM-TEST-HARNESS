#!/usr/bin/env python3
"""Build the MSRF training prompt pool (300 items) — disjoint from the sealed eval v2 set.

Sources: MATH (EleutherAI/hendrycks_math), BIG-Bench Hard (lukaemon/bbh), MMLU-Pro.
Writes a YAML in the same vars schema as eval/dataset.yaml (id, category, query, expected,
expected_type, plus style=template).
"""
import json, os, random, re, sys, time, urllib.request

sys.path.insert(0, '/tmp/pi/pylib')
import pyarrow.parquet as pq

CACHE = '/tmp/pi/msrf-build/cache'
os.makedirs(CACHE, exist_ok=True)

def dl(url, dest):
    if os.path.exists(dest) and os.path.getsize(dest) > 1000: return dest
    import subprocess
    for i in range(4):
        r = subprocess.run(['curl', '-sL', '--retry', '3', '-m', '120', '-o', dest, url])
        if r.returncode == 0 and os.path.exists(dest) and os.path.getsize(dest) > 1000:
            return dest
        time.sleep(2)
    raise RuntimeError('download failed ' + url)

def read_parquet(url, name):
    p = os.path.join(CACHE, name)
    dl(url, p)
    return pq.read_table(p).to_pylist()

HF = 'https://huggingface.co/datasets'
MATH_SUBJ = ['algebra', 'geometry', 'counting_and_probability', 'number_theory',
             'intermediate_algebra', 'precalculus', 'prealgebra']

def boxed_answer(sol):
    i = sol.rfind('\\boxed{')
    if i < 0: return None
    j = i + 7; depth = 1; k = j
    while k < len(sol) and depth:
        if sol[k] == '{': depth += 1
        elif sol[k] == '}': depth -= 1
        k += 1
    return sol[j:k-1].strip() if depth == 0 else None

def norm_text(s):
    return re.sub(r'\s+', ' ', str(s or '').lower()).strip()

def main():
    eval_items = json.load(open('/tmp/pi/msrf-build/eval_dataset.json'))
    eval_q = set()
    for it in eval_items:
        q = it['query']
        for pre in ["Quick question: ", "I'd love your take on this: ", "Help me out with this one: "]:
            if q.startswith(pre): q = q[len(pre):]
        eval_q.add(norm_text(q))

    rng = random.Random(7)
    out = []

    # 1) MATH L4-5 numeric (84)
    math_pool = []
    for subj in MATH_SUBJ:
        for split in ('train', 'test'):
            rows = read_parquet(f'{HF}/EleutherAI/hendrycks_math/resolve/main/{subj}/{split}-00000-of-00001.parquet',
                                f'math_{subj}_{split}.parquet')
            for r in rows:
                if r.get('level') not in ('Level 4', 'Level 5'): continue
                b = boxed_answer(r.get('solution', ''))
                if not b or not re.fullmatch(r'-?\d+(?:\.\d+)?', b): continue
                q = r['problem'].strip().replace('\n', ' ')
                if norm_text(q) in eval_q: continue
                math_pool.append((q, b, subj))
    rng.shuffle(math_pool)
    # spread across subjects: round-robin
    by_subj = {}
    for q, b, s in math_pool: by_subj.setdefault(s, []).append((q, b))
    mi = 0; mi_name = 0
    picked = 0
    while picked < 84:
        progressed = False
        for s in MATH_SUBJ:
            if picked >= 84: break
            if mi_name < len(by_subj.get(s, [])):
                q, b = by_subj[s][mi_name]
                out.append(dict(category='math_competition', query=q, expected=b, expected_type='number'))
                picked += 1; progressed = True
        mi_name += 1
        if not progressed: break

    # 2) BBH
    BBH = {
        'logical_deduction_three_objects': 4, 'logical_deduction_five_objects': 4, 'logical_deduction_seven_objects': 4,
        'tracking_shuffled_objects_three_objects': 4, 'tracking_shuffled_objects_five_objects': 4,
        'tracking_shuffled_objects_seven_objects': 4,
        'date_understanding': 4, 'navigate': 4, 'penguins_in_a_table': 4, 'temporal_sequences': 4,
        'causal_judgement': 6, 'web_of_lies': 6, 'boolean_expressions': 6,
        'object_counting': 20,
        'formal_fallacies': 6, 'disambiguation_qa': 6, 'geometric_shapes': 6, 'ruin_names': 6,
        'word_sorting': 6, 'multistep_arithmetic_two': 6, 'reasoning_about_colored_objects': 6,
        'snarks': 6, 'sports_understanding': 6, 'movie_recommendation': 6, 'dyck_languages': 6,
        'hyperbaton': 6, 'salient_translation_error_detection': 6,
    }
    LOGIC = {'logical_deduction_three_objects', 'logical_deduction_five_objects', 'logical_deduction_seven_objects',
             'tracking_shuffled_objects_three_objects', 'tracking_shuffled_objects_five_objects',
             'tracking_shuffled_objects_seven_objects', 'date_understanding', 'navigate',
             'penguins_in_a_table', 'temporal_sequences'}
    ABD = {'causal_judgement', 'web_of_lies', 'boolean_expressions'}

    for cfg, n in BBH.items():
        rows = read_parquet(f'{HF}/lukaemon/bbh/resolve/main/{cfg}/test-00000-of-00001.parquet',
                            f'bbh_{cfg}.parquet')
        pool = []
        for r in rows:
            q = str(r['input']).strip()
            if norm_text(q) in eval_q: continue
            t = str(r['target']).strip()
            m = re.fullmatch(r'\(([A-J])\)', t)
            if m: exp, typ = m.group(1), 'letter'
            elif re.fullmatch(r'-?\d+', t): exp, typ = t, 'number'
            else: exp, typ = t, 'text'
            if typ == 'letter' and 'Answer with the letter' not in q:
                q += '\n\nAnswer with the letter of the correct option.'
            pool.append((q, exp, typ))
        rng.shuffle(pool)
        cat = 'logic_deduction' if cfg in LOGIC else ('abductive_causal' if cfg in ABD else
              ('counting' if cfg == 'object_counting' else 'bbh_misc'))
        for q, exp, typ in pool[:n]:
            out.append(dict(category=cat, query=q, expected=exp, expected_type=typ))

    # 3) MMLU-Pro 60 (exclude eval queries)
    rows = pq.read_table('/tmp/pi/mmlu_pro_test.parquet').to_pylist()
    letters = 'ABCDEFGHIJ'
    pool = []
    for r in rows:
        q = f"{r['question'].strip()}\n\n" + '\n'.join(f'{letters[i]}. {c}' for i, c in enumerate(r['options'])) + \
            '\n\nAnswer with the letter of the correct option.'
        if norm_text(r['question'].strip()) in eval_q or norm_text(q) in eval_q: continue
        pool.append((q, str(r['answer']), 'letter'))
    rng.shuffle(pool)
    for q, exp, typ in pool[:60]:
        out.append(dict(category='knowledge_mmlu_pro', query=q, expected=exp, expected_type=typ))

    # zero out ids per category
    from collections import defaultdict
    cnt = defaultdict(int)
    for it in out:
        cnt[it['category']] += 1
        it['id'] = f"train_{it['category']}_{cnt[it['category']]:03d}"
        it['style'] = 'template'

    # write YAML
    def yq(s): return json.dumps(s)
    lines = ['# MSRF training prompt pool - disjoint from eval/dataset.yaml (generated)']
    for it in out:
        lines.append('- vars:')
        lines.append(f"    id: {yq(it['id'])}")
        lines.append(f"    category: {yq(it['category'])}")
        lines.append(f"    style: {yq(it['style'])}")
        lines.append('    query: |-\n' + '\n'.join('      ' + x for x in it['query'].splitlines()))
        lines.append(f"    expected: {yq(str(it['expected']))}")
        lines.append(f"    expected_type: {yq(it['expected_type'])}")
    open('/tmp/pi/msrf-build/train_prompts.yaml', 'w').write('\n'.join(lines) + '\n')
    json.dump(out, open('/tmp/pi/msrf-build/train_prompts.json', 'w'))
    print('train pool:', len(out), dict(cnt))
    # verify disjointness
    overlap = sum(1 for it in out if norm_text(it['query']) in eval_q)
    print('overlap with eval:', overlap)

if __name__ == '__main__':
    main()
