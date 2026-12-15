#!/usr/bin/env node
// rw_grade.mjs — objective grading for the real-work eval tasks.
// Usage: node rw_grade.mjs <rw_tasks.json> <responses.json> [out.json]
// Exports gradeTask(task, output) -> {pass, reason}
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { execFileSync } from 'node:child_process';
import { isCorrect } from '../grader.mjs';

const T1_CASES = [
  [[], 0], [[{ start: 0, end: 43200 }], 50], [[{ start: 0, end: 86400 }], 100],
  [[{ start: 0, end: 100 }], 0.1], [[{ start: 0, end: 100 }, { start: 100, end: 200 }], 0.2],
  [[{ start: 0, end: 200 }, { start: 100, end: 300 }], 0.3],
  [[{ start: 100, end: 500 }, { start: 300, end: 700 }, { start: 64000, end: 64400 }], 1.2],
  [[{ start: 0, end: 86400 }, { start: 100, end: 200 }], 100],
  [[{ start: 500, end: 100 }], 0],
  [[null, { start: 'x', end: 5 }, { start: Number.NaN, end: 100 }], 0],
  [[{ start: 100, end: 100 }], 0], [[{ start: -500, end: 864 }], 1],
  [[{ start: 1000, end: 2000 }, { start: 1500, end: 2600 }, { start: 3000, end: 3100 }], 2],
  [[{ start: -100, end: 100 }], 0.1],
];

const REF = `export function occupancyPercentOf(windows) {
  if (!Array.isArray(windows)) return 0;
  const spans = [];
  for (const w of windows) {
    if (!w || typeof w !== 'object') continue;
    const start = w.start, end = w.end;
    if (!Number.isFinite(start) || !Number.isFinite(end)) continue;
    const a = Math.max(0, Math.min(86400, start));
    const b = Math.max(0, Math.min(86400, end));
    if (b <= a) continue;
    spans.push([a, b]);
  }
  if (!spans.length) return 0;
  spans.sort((x, y) => x[0] - y[0]);
  let total = 0, curStart = spans[0][0], curEnd = spans[0][1];
  for (let i = 1; i < spans.length; i++) {
    const [a, b] = spans[i];
    if (a > curEnd) { total += curEnd - curStart; curStart = a; curEnd = b; }
    else if (b > curEnd) curEnd = b;
  }
  total += curEnd - curStart;
  return Math.round((total / 86400) * 1000) / 10;
}
`;

function mutants() {
  const m = {};
  m.noclip = REF.replace('const a = Math.max(0, Math.min(86400, start));', 'const a = start;')
    .replace('const b = Math.max(0, Math.min(86400, end));', 'const b = end;');
  m.noround = REF.replace('return Math.round((total / 86400) * 1000) / 10;', 'return (total / 86400) * 100;');
  m.nomerge = REF.replace(
    '  let total = 0, curStart = spans[0][0], curEnd = spans[0][1];\n' +
    '  for (let i = 1; i < spans.length; i++) {\n' +
    '    const [a, b] = spans[i];\n' +
    '    if (a > curEnd) { total += curEnd - curStart; curStart = a; curEnd = b; }\n' +
    '    else if (b > curEnd) curEnd = b;\n' +
    '  }\n' +
    '  total += curEnd - curStart;',
    '  let total = 0;\n  for (const [a, b] of spans) total += b - a;');
  m.swaprev = REF.replace('if (b <= a) continue;\n    spans.push([a, b]);',
    'if (b === a) continue;\n    spans.push([Math.min(a, b), Math.max(a, b)]);');
  return m;
}

const codeBlock = (text) => {
  const m = String(text || '').match(/```(?:js|javascript|mjs)?\s*\n([\s\S]*?)```/);
  return m ? m[1].trim() : null;
};

function runNode(dir, file) {
  try {
    const out = execFileSync(process.execPath, [file], { cwd: dir, timeout: 120000, encoding: 'utf8' });
    return { ok: true, out };
  } catch (e) {
    return { ok: false, out: String((e.stdout || '') + (e.stderr || '')).slice(-300) };
  }
}

function gradeImpl(output) {
  const code = codeBlock(output);
  if (!code) return { pass: false, reason: 'no code block' };
  let body = code;
  if (!/\bexport\b/.test(body)) body += '\nexport { occupancyPercentOf };';
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'rw-impl-'));
  fs.writeFileSync(path.join(dir, 'occ.mjs'), body);
  fs.writeFileSync(path.join(dir, 'run.mjs'),
    `import { occupancyPercentOf as f } from './occ.mjs';\nconst CASES = ${JSON.stringify(T1_CASES)};\n` +
    `let pass=0; for (const [w,exp] of CASES) { try { const v=f(w); if (typeof v==='number' && Math.abs(v-exp)<1e-9) pass++; } catch(e){} }\n` +
    `console.log(JSON.stringify({pass,total:CASES.length}));\n`);
  const r = runNode(dir, 'run.mjs');
  if (!r.ok) return { pass: false, reason: 'node failed: ' + r.out };
  try {
    const j = JSON.parse(r.out.trim().split('\n').pop());
    return { pass: j.pass === j.total, reason: `${j.pass}/${j.total} hidden tests` };
  } catch (e) { return { pass: false, reason: 'bad output' }; }
}

function runTestFile(testsSrc, implSrc) {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'rw-tests-'));
  fs.writeFileSync(path.join(dir, 'occ.mjs'), implSrc);
  fs.writeFileSync(path.join(dir, 'tests.mjs'), testsSrc);
  try {
    execFileSync(process.execPath, ['--test', 'tests.mjs'], { cwd: dir, timeout: 180000, encoding: 'utf8' });
    return true;
  } catch { return false; }
}

function gradeTests(output) {
  const code = codeBlock(output);
  if (!code) return { pass: false, reason: 'no code block' };
  if (!/\.\/occ\.mjs/.test(code)) return { pass: false, reason: 'does not import ./occ.mjs' };
  if (!runTestFile(code, REF)) return { pass: false, reason: 'tests fail on reference implementation' };
  let caught = 0; const miss = [];
  for (const [name, src] of Object.entries(mutants())) {
    if (!runTestFile(code, src)) caught++; else miss.push(name);
  }
  return { pass: caught >= 3, reason: `caught ${caught}/4 mutants${miss.length ? ' (miss ' + miss.join(',') + ')' : ''}` };
}

export function gradeTask(task, output) {
  const out = String(output ?? '');
  switch (task.kind) {
    case 'text': { const r = isCorrect(out, task.expected, 'text'); return { pass: r.pass, reason: `extract=${JSON.stringify(r.extracted)}` }; }
    case 'number': { const r = isCorrect(out, task.expected, 'number'); return { pass: r.pass, reason: `extract=${JSON.stringify(r.extracted)}` }; }
    case 'number_tol': {
      const m = out.match(/FINAL\s*ANSWER\s*[:：]\s*(.+)/i);
      const cand = m ? m[1] : out;
      const nums = (String(cand).match(/-?\d+(?:\.\d+)?/g) || []).map(Number);
      const ok = nums.some((x) => Math.abs(x - Number(task.expected)) <= task.tol);
      return { pass: ok, reason: `extract=${JSON.stringify(cand.slice(0, 40))}` };
    }
    case 'contains_all': {
      const low = out.toLowerCase();
      const miss = task.expected.filter((k) => !low.includes(String(k).toLowerCase()));
      return { pass: miss.length === 0, reason: miss.length ? 'missing: ' + miss.join(', ') : 'all keywords present' };
    }
    case 'impl_occupancy': return gradeImpl(out);
    case 'tests_occupancy': return gradeTests(out);
    default: return { pass: false, reason: 'unknown kind ' + task.kind };
  }
}

if (import.meta.url === `file://${process.argv[1]}`) {
  const tasks = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
  const responses = JSON.parse(fs.readFileSync(process.argv[3], 'utf8'));
  let nPass = 0; const out = {};
  for (const t of tasks) {
    const r = gradeTask(t, responses[t.id] ?? '');
    out[t.id] = r;
    nPass += r.pass ? 1 : 0;
    console.log(`${t.id.padEnd(3)} ${r.pass ? 'PASS' : 'FAIL'}  ${r.reason}`);
  }
  console.log(`\nTOTAL ${nPass}/${tasks.length}`);
  if (process.argv[4]) fs.writeFileSync(process.argv[4], JSON.stringify({ total: nPass, n: tasks.length, results: out }, null, 1));
}
