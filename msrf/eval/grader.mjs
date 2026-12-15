// grader.mjs — deterministic answer extraction + verification for the MSRF bench.
// Spec shared with rl/rewards.py (Python mirror) and preflight self-tests.
//
// Promptfoo JS assertion entry point: file://grader.mjs#answerMatch
//   answerMatch(output, context) -> { pass, score, reason }
// context.vars carries: expected, expected_type, query (and id/category/style).

const FINAL_RE = /final\s*answer\s*[:：]\s*(.*)$/gim;
const BOXED_RE = /\\boxed\s*\{([^{}]*)\}/g;
const ANSWER_PHRASE_RE = /(?:the\s+)?(?:final\s+)?answer\s*(?:is|:)\s*([^\n]+)/gi;
const NUMBER_RE = /-?\d[\d,]*(?:\.\d+)?/g;
const LETTER_RE = /\b([A-J])\b/g;
const OPTION_RE = /^([A-J])[.)]\s+(.*)$/gm;

function clean(v) {
  return String(v ?? '')
    .trim()
    .replace(/^[*_`"'()\[\]\s]+/, '')
    .replace(/[*_`"'()\[\]\s]+$/, '')
    .replace(/[.;:]+$/, '')
    .trim();
}

export function normaliseText(s) {
  return String(s ?? '')
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, ' ')
    .replace(/\s+/g, ' ')
    .trim();
}

/**
 * Pull the answer candidate out of a raw model response.
 * Order: FINAL ANSWER line -> \boxed{} -> "the answer is ..." -> type-specific fallback.
 */
export function extractAnswer(output, expectedType = 'text') {
  const text = String(output ?? '');
  let m;
  let last = null;

  FINAL_RE.lastIndex = 0;
  while ((m = FINAL_RE.exec(text)) !== null) last = m[1];
  if (last !== null && clean(last)) return { value: clean(last), via: 'final_answer' };

  BOXED_RE.lastIndex = 0;
  last = null;
  while ((m = BOXED_RE.exec(text)) !== null) last = m[1];
  if (last !== null && clean(last)) return { value: clean(last), via: 'boxed' };

  ANSWER_PHRASE_RE.lastIndex = 0;
  last = null;
  while ((m = ANSWER_PHRASE_RE.exec(text)) !== null) last = m[1];
  if (last !== null && clean(last)) return { value: clean(last), via: 'answer_phrase' };

  if (expectedType === 'number') {
    const nums = [...text.matchAll(NUMBER_RE)].map((x) => x[0]);
    if (nums.length) return { value: nums[nums.length - 1], via: 'fallback_last_number' };
  }
  if (expectedType === 'letter') {
    const ls = [...text.matchAll(LETTER_RE)].map((x) => x[1]);
    if (ls.length) return { value: ls[ls.length - 1], via: 'fallback_last_letter' };
  }
  const lines = text.split('\n').map((s) => s.trim()).filter(Boolean);
  if (lines.length) return { value: clean(lines[lines.length - 1]), via: 'fallback_last_line' };
  return { value: '', via: 'none' };
}

function numbersIn(s) {
  const out = [];
  const re = new RegExp(NUMBER_RE.source, 'g');
  let m;
  while ((m = re.exec(String(s ?? '')))) out.push(Number(m[0].replace(/,/g, '')));
  return out.filter(Number.isFinite);
}

function optionsFromQuery(query) {
  const opts = {};
  if (!query) return opts;
  const re = new RegExp(OPTION_RE.source, 'gm');
  let m;
  while ((m = re.exec(String(query)))) opts[m[1].toUpperCase()] = m[2].trim();
  return opts;
}

/**
 * Verify one response. Returns {pass, via, extracted, expected}.
 */
export function isCorrect(output, expected, expectedType = 'text', query = '') {
  const exp = String(expected ?? '').trim();
  const ex = extractAnswer(output, expectedType);
  const raw = String(output ?? '');

  if (expectedType === 'number') {
    const ev = Number(exp.replace(/,/g, ''));
    if (!Number.isFinite(ev)) return { pass: false, via: ex.via, extracted: ex.value, expected: exp };
    const cand = numbersIn(ex.value);
    const pass = cand.some((x) => Math.abs(x - ev) < 1e-6);
    return { pass, via: ex.via, extracted: ex.value, expected: exp };
  }

  if (expectedType === 'letter') {
    const expL = exp.toUpperCase().match(/[A-J]/)?.[0] || '';
    const candL = String(ex.value).toUpperCase().match(/\b([A-J])\b/)?.[1] || '';
    if (candL && candL === expL) return { pass: true, via: ex.via, extracted: ex.value, expected: exp };
    // fallback: the model answered with the option text instead of the letter
    const opts = optionsFromQuery(query);
    if (opts[expL]) {
      const optNorm = normaliseText(opts[expL]);
      if (optNorm && (normaliseText(ex.value).includes(optNorm) || normaliseText(raw).includes(optNorm))) {
        return { pass: true, via: ex.via + '+option_text', extracted: ex.value, expected: exp };
      }
    }
    return { pass: false, via: ex.via, extracted: ex.value, expected: exp };
  }

  // text: candidate must equal expected (normalised) or contain it as a token — no raw-output fallback
  // (which could false-pass Yes/No when the reasoning mentions both words). yes/no are canonicalised to true/false.
  const canon = (t) => t.replace(/\byes\b/g, 'true').replace(/\bno\b/g, 'false');
  const e = canon(normaliseText(exp));
  const c = canon(normaliseText(ex.value));
  const pass = c === e || ` ${c} `.includes(` ${e} `);
  return { pass, via: ex.via, extracted: ex.value, expected: exp };
}

/** Promptfoo assertion entry point. */
export function answerMatch(output, context) {
  const vars = (context && context.vars) || {};
  const res = isCorrect(output, vars.expected, vars.expected_type, vars.query);
  return {
    pass: res.pass,
    score: res.pass ? 1 : 0,
    reason: `extract=${JSON.stringify(res.extracted)} via=${res.via} expected=${JSON.stringify(res.expected)}`,
  };
}
