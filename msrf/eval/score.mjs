#!/usr/bin/env node
// msrf/eval/score.mjs — deterministic metrics from promptfoo results JSON.
// Usage: node msrf/eval/score.mjs <pilot-results.json> [--ceiling <ceiling-results.json>] [--out <summary.json>]
import fs from 'node:fs';
import path from 'node:path';

const args = process.argv.slice(2);
function opt(name) { const i = args.indexOf(name); return i >= 0 ? args[i + 1] : null; }
const pilotPath = args.find((a) => !a.startsWith('--') && args[args.indexOf(a) - 1] !== '--ceiling' && args[args.indexOf(a) - 1] !== '--out');
const ceilingPath = opt('--ceiling');
const outPath = opt('--out');

const COND = { A: 'A_baseline', B: 'B_cot', C: 'C_msrf' };
function conditionOf(prompt) {
  const s = JSON.stringify(prompt || '');
  for (const [k, v] of Object.entries(COND)) if (s.includes(v)) return k;
  return s.includes('A_baseline') ? 'A' : '?';
}
const TAGS = ['[UNDERSTAND]', '[PLAN]', '[SOLVE]', '[VERIFY]', '[ANSWER]'];

function loadResults(p) {
  const d = JSON.parse(fs.readFileSync(p, 'utf8'));
  const rr = d.results?.results || d.results || [];
  return rr.map((r) => {
    const out = String(r.response?.output ?? '');
    return {
      provider: r.provider?.label || r.provider?.id || '?',
      condition: conditionOf(r.prompt),
      id: r.vars?.id ?? (r.testCase?.vars?.id),
      category: r.vars?.category ?? (r.testCase?.vars?.category),
      style: r.vars?.style ?? (r.testCase?.vars?.style),
      pass: r.success === true ? 1 : 0,
      error: r.error ? 1 : 0,
      output: out,
      compliance: TAGS.every((t) => out.includes(t)) && /final\s*answer\s*:/i.test(out) ? 1 : 0,
      empty: out.trim() === '' ? 1 : 0,
      completionTokens: r.tokenUsage?.completionTokens ?? null,
      latencyMs: r.latencyMs ?? null,
    };
  });
}

function agg(rows) {
  const n = rows.length;
  const sum = (k) => rows.reduce((a, r) => a + r[k], 0);
  const p = n ? sum('pass') / n : 0;
  const se = n ? Math.sqrt(Math.max(p * (1 - p), 0.0001) / n) : 0;
  return {
    n, pass: sum('pass'), acc: +p.toFixed(4),
    ci95: +(1.96 * se).toFixed(4),
    compliance: n ? +(sum('compliance') / n).toFixed(3) : null,
    empty: sum('empty'),
    err: sum('error'),
  };
}

const pilot = loadResults(pilotPath);
const providers = [...new Set(pilot.map((r) => r.provider))].sort();
const conds = ['A', 'B', 'C'];
const cats = [...new Set(pilot.map((r) => r.category))].sort();

console.log('== accuracy by condition x provider (n per cell)');
const table = {};
for (const prov of providers) {
  table[prov] = {};
  for (const c of conds) {
    const cell = agg(pilot.filter((r) => r.provider === prov && r.condition === c));
    table[prov][c] = cell;
  }
}
for (const prov of providers) {
  const row = conds.map((c) => `${c}: ${(100 * table[prov][c].acc).toFixed(1)}% (n${table[prov][c].n})`).join(' | ');
  console.log(`  ${prov.padEnd(18)} ${row}`);
  const dca = 100 * (table[prov].C.acc - table[prov].A.acc);
  const dcb = 100 * (table[prov].C.acc - table[prov].B.acc);
  console.log(`  ${''.padEnd(18)} Δ(C−A)=${dca.toFixed(1)}pp  Δ(C−B)=${dcb.toFixed(1)}pp  compliance(C)=${table[prov].C.compliance}`);
}
const pooled = {};
for (const c of conds) pooled[c] = agg(pilot.filter((r) => r.condition === c));
console.log('== pooled over providers');
for (const c of conds) console.log(`  ${c}: acc=${(100 * pooled[c].acc).toFixed(1)}% ±${(100 * pooled[c].ci95).toFixed(1)} (n=${pooled[c].n}) compliance=${pooled[c].compliance} empty=${pooled[c].empty}`);
const dCA = 100 * (pooled.C.acc - pooled.A.acc);
const dCB = 100 * (pooled.C.acc - pooled.B.acc);
console.log(`  Δ(C−A)=${dCA.toFixed(1)}pp  Δ(C−B)=${dCB.toFixed(1)}pp`);

console.log('== by category (pooled, C vs A)');
const byCat = {};
for (const cat of cats) {
  const a = agg(pilot.filter((r) => r.condition === 'A' && r.category === cat));
  const c = agg(pilot.filter((r) => r.condition === 'C' && r.category === cat));
  byCat[cat] = { A: a.acc, C: c.acc, n: a.n };
  console.log(`  ${cat.padEnd(18)} A=${(100 * a.acc).toFixed(1)}%  C=${(100 * c.acc).toFixed(1)}%  Δ=${(100 * (c.acc - a.acc)).toFixed(1)}pp`);
}

let ceiling = null;
if (ceilingPath) {
  const cr = loadResults(ceilingPath);
  const e = agg(cr);
  ceiling = e;
  console.log('== ceiling (E)');
  console.log(`  ${e.n} items  acc=${(100 * e.acc).toFixed(1)}%`);
  const gap = e.acc - pooled.A.acc;
  const closed = gap !== 0 ? (pooled.C.acc - pooled.A.acc) / gap : null;
  console.log(`  gap A->E = ${(100 * gap).toFixed(1)}pp   gap closed by C = ${closed === null ? 'n/a' : (100 * closed).toFixed(0) + '%'}`);
}

// pre-registered decision rule
const criteria = {
  'Δ(C−A) >= +10pp': dCA >= 10,
  'C > B by >= +3pp': dCB >= 3,
  'compliance(C) >= 90%': (pooled.C.compliance ?? 0) >= 0.9,
};
let verdict = Object.values(criteria).every(Boolean) ? 'PILOT PASS — scale up' : 'PILOT FAIL — do not scale';
if (ceiling) {
  const gap = ceiling.acc - pooled.A.acc;
  const closed = gap > 0 ? (pooled.C.acc - pooled.A.acc) / gap : 0;
  criteria['gap closed >= 50%'] = closed >= 0.5;
  verdict = Object.values(criteria).every(Boolean) ? 'PILOT PASS — scale up' : 'PILOT FAIL — do not scale';
}
console.log('== decision rule');
for (const [k, v] of Object.entries(criteria)) console.log(`  ${v ? '✓' : '✗'} ${k}`);
console.log('  VERDICT:', verdict);

const summary = { pilotPath, ceilingPath, providers, table, pooled, byCat, ceiling, criteria, verdict,
  deltas: { C_minus_A_pp: +dCA.toFixed(2), C_minus_B_pp: +dCB.toFixed(2) } };
const dest = outPath || path.join(path.dirname(pilotPath), 'summary.json');
fs.writeFileSync(dest, JSON.stringify(summary, null, 1));
console.log('wrote', dest);
