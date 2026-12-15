#!/usr/bin/env node
// msrf/eval/preflight.mjs — no API calls. Validates the dataset, the JS grader, its Python mirror,
// the prompt files and the promptfoo configs before any tokens are spent.
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { spawnSync } from 'node:child_process';
import * as yaml from 'js-yaml';
import { isCorrect } from './grader.mjs';

const here = path.dirname(fileURLToPath(import.meta.url));
const repoRoot = path.resolve(here, '..', '..');
let fails = 0;
const ok = (m) => console.log('  ✓', m);
const bad = (m) => { fails++; console.log('  ✗', m); };
const check = (cond, good, badMsg) => (cond ? ok(good) : bad(badMsg || good));

console.log('== dataset');
const ds = yaml.load(fs.readFileSync(path.join(here, 'dataset.yaml'), 'utf8'));
const items = (Array.isArray(ds) ? ds : []).map((t) => (t && t.vars) || t || {});
check(items.length === 48, '48 items', `expected 48 items, got ${items.length}`);
const cats = {}; const styles = {};
const ids = new Set(); const qs = new Set();
let malformed = 0;
for (const it of items) {
  for (const k of ['id', 'category', 'style', 'query', 'expected', 'expected_type']) {
    if (it[k] === undefined || it[k] === '') { malformed++; bad(`missing ${k} in item ${JSON.stringify(it.id)}`); }
  }
  if (!['number', 'letter', 'text'].includes(it.expected_type)) { malformed++; bad(`bad expected_type ${it.expected_type} (${it.id})`); }
  if (/\{\{/.test(String(it.query))) { malformed++; bad(`template leak in query (${it.id})`); }
  if (ids.has(it.id)) bad(`duplicate id ${it.id}`);
  ids.add(it.id);
  if (qs.has(it.query)) bad(`duplicate query (${it.id})`);
  qs.add(it.query);
  cats[it.category] = (cats[it.category] || 0) + 1;
  styles[it.style] = (styles[it.style] || 0) + 1;
}
check(malformed === 0, 'all items have required fields');
check(cats.math_competition === 12 && cats.logic_deduction === 14 && cats.abductive_causal === 6 && cats.counting === 4 && cats.knowledge_mmlu_pro === 12,
  `category counts ok (${JSON.stringify(cats)})`, `category counts wrong: ${JSON.stringify(cats)}`);
check(styles.natural > 0 && styles.template > 0, `styles mix ok (${JSON.stringify(styles)})`, 'styles missing');
check(ids.size === items.length && qs.size === items.length, 'ids + queries unique');

console.log('== grader self-tests (grader.mjs + rl/rewards.py)');
const cases = JSON.parse(fs.readFileSync(path.join(here, 'grader-cases.json'), 'utf8'));
let gpass = 0;
for (const c of cases) {
  const r = isCorrect(c.output, c.expected, c.expected_type, c.query || '');
  if (Boolean(r.pass) === Boolean(c.pass)) gpass++;
  else bad(`grader.mjs: got ${r.pass} want ${c.pass} for ${JSON.stringify(c.output).slice(0, 80)}`);
}
check(gpass === cases.length, `grader.mjs ${gpass}/${cases.length}`, `grader.mjs ${gpass}/${cases.length}`);
const pyPath = path.join(here, '..', 'rl', 'rewards.py');
const py = spawnSync('python3', [pyPath, path.join(here, 'grader-cases.json')], { encoding: 'utf8' });
check(py.status === 0, `rl/rewards.py self-test ok (${(py.stdout || '').trim()})`, `rl/rewards.py failed: ${(py.stderr || py.stdout || '').slice(-300)}`);

console.log('== prompt files');
const A = fs.readFileSync(path.join(here, 'prompts', 'A_baseline.txt'), 'utf8');
const B = fs.readFileSync(path.join(here, 'prompts', 'B_cot.txt'), 'utf8');
const C = JSON.parse(fs.readFileSync(path.join(here, 'prompts', 'C_msrf_chat.json'), 'utf8'));
check(A.includes('{{query}}') && /FINAL ANSWER:/i.test(A) && !/step by step/i.test(A), 'A baseline: query + answer-format line only');
check(B.includes('{{query}}') && /step by step/i.test(B) && /FINAL ANSWER:/i.test(B), 'B CoT: step-by-step + {{query}} + answer-format line');
check(Array.isArray(C) && C.length === 2 && C[0].role === 'system' && C[1].role === 'user', 'C is [system, user] chat prompt');
const sys = C[0].content;
for (const tag of ['[UNDERSTAND]', '[PLAN]', '[SOLVE]', '[VERIFY]', '[ANSWER]', 'FINAL ANSWER:']) {
  check(sys.includes(tag), `C system has ${tag}`, `C system missing ${tag}`);
}
check(!sys.includes('{{query}}') && C[1].content.includes('{{query}}'), 'C system has no {{query}}; user does');
check(/QUERY:\s*\{\{query\}\}/.test(A) === false, 'A has no QUERY prefix');

console.log('== promptfoo config validation (no API)');
const pf = path.join(repoRoot, 'node_modules', '.bin', 'promptfoo');
for (const cfg of ['promptfooconfig.pilot.yaml', 'promptfooconfig.ceiling.yaml']) {
  const res = spawnSync(pf, ['validate', 'config', '-c', path.join(here, cfg)], {
    cwd: repoRoot, encoding: 'utf8',
    env: { ...process.env, PROMPTFOO_CONFIG_DIR: process.env.PROMPTFOO_CONFIG_DIR || '/tmp/pi/promptfoo',
      PROMPTFOO_DISABLE_TELEMETRY: '1', PROMPTFOO_DISABLE_UPDATE: '1', PROMPTFOO_DISABLE_SHARING: '1' },
  });
  check(res.status === 0, `config ${cfg} valid`, `config ${cfg} invalid: ${(res.stderr || res.stdout || '').slice(-300)}`);
}
console.log('== decontamination');
const normQ = (s) => String(s || '').toLowerCase().replace(/\s+/g, ' ').trim()
  .replace(/^(quick question: |i'd love your take on this: |help me out with this one: )/, '');
const evalIds = new Set(items.map((it) => it.id));
const evalQNorm = new Set(items.map((it) => normQ(it.query)));
for (const p of [path.join(here, '..', 'datagen', 'train_prompts.yaml'), path.join(here, '..', 'rl', 'rl_prompts.yaml')]) {
  if (fs.existsSync(p)) {
    const parsed = yaml.load(fs.readFileSync(p, 'utf8')) || [];
    const tv = parsed.map((t) => (t && t.vars) || t || {});
    const leaked = tv.filter((t) => evalIds.has(t.id) || evalQNorm.has(normQ(t.query)));
    check(leaked.length === 0, `${path.basename(p)}: no eval leakage (${tv.length} items checked)`,
      `${path.basename(p)}: ${leaked.length} eval items leaked: ${leaked.slice(0, 5).map((x) => x.id).join(', ')}`);
  } else {
    console.log(`  - ${path.basename(p)} not built yet (skipped)`);
  }
}

console.log(fails ? `\nPREFLIGHT FAILED (${fails})` : '\nPREFLIGHT OK');
process.exit(fails ? 1 : 0);
