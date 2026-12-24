# Constraint-prompt playbook — recipe, formula of success, extrapolation

Living document. Updated after each screened rule; does not claim any prompt has
passed confirmation unless the proof gates below are all satisfied.

## 1. The recipe (repeatable loop)

1. **Executable oracle first.** Derive every answer key by running code/tests in an
   isolated subprocess; never hand-label traces and never use an LLM judge. Freeze
   data/prompt hashes before evaluation.
2. **Calibrate difficulty on a separate split** so the plain baseline is ~40–70%.
   Ceilings (24/24, 93%) and floors kill statistical power; our trivial dev hit 24/24,
   hardened dev 58%, RB3 sealed plain 93% (too easy).
3. **Build a failure taxonomy** from plain runs: wrong verdict vs wrong result bits,
   contradiction (verdict vs own bits), format failure, missing/vague evidence. Count
   per family/round/domain.
4. **Derive ONE short constraint rule per failure class.** Rules constrain how to
   compute/check/output — no knowledge dumps, no mandatory phases, no toolkits.
   Each rule is documented as:
   `name → target_failure → exact prompt text → metric → expected direction`.
5. **Paired multi-round dev screen.** Same packet layouts per round id; both arms on
   identical rows; ≥4 rounds; report per-round exact, bits, contradictions, false
   clearances, false alarms, format completeness. Include a **sham rule** of similar
   length to control for prompt-length/priming.
6. **Replication gate.** A gain must repeat on fresh round seeds and/or fresh families;
   otherwise it is half-sample noise (v3: +11.5 pp on r0–3, −3.1 pp on r4–7).
7. **Safety gate.** Reject if false clearances or verdict-trace contradictions rise,
   or if format completeness drops — even when exact/bit scores improve.
8. **Fresh frozen sealed confirmation** only after multi-round + replication + safety
   pass. Never reuse a spent sealed set (RB3 v1 sealed is spent). One-shot test with
   paired exact McNemar, Wilson CIs, pre-registered criterion.
9. **Generalisation battery** (see §4) before calling a rule general.
10. **Only then combine rules or train.** Prompt length is a cost: every long guide
    tested (v4.1, full dev/root/blind, v6.1, root-only) lost accuracy or safety.

## 2. Formula of success (what a provable prompt rule requires)

```
success =
   targeted_rule(real_failure_class)
 × measured_headroom(plain in 40–70%)
 × paired_replication(fresh seeds/families)
 × safety_clean(no rise in false clearances / contradictions / format loss)
 × fresh_sealed(+8pp & p<.05, n≥120)
 × cross_model_and_diverse_suites
 ÷ (prompt_length × overfitting_risk)
```

Equivalently, a rule only counts as proven when all of these hold:
- **Mechanistic match:** the rule names a failure class the model actually commits
  (e.g. state simulation errors, not missing knowledge).
- **Short & constraint-shaped:** no long prose/toolkits; prompt delta ≤ ~3 lines.
- **Signal survives replication:** positive per-round paired differences on fresh
  seeds/families, not one lucky round.
- **Safety doesn't regress:** false clearances, contradictions, format completeness
  are equal or better than plain.
- **Unseen sealed confirmation:** ≥120 hash-frozen rows, calibrated difficulty,
  pre-registered +8 pp and exact McNemar p<.05.
- **Generality:** replicates on a second model and at least two other executable
  task families (code/math) with the same rule meaning.

## 3. Rule library and current evidence (all on hardened dev unless noted)

| Rule / arm | Text summary | Result | Decision |
|---|---|---|---|
| long skill guides (`dev/root/blind`) | multi-paragraph habits | RB1 ThinkingCap 55→50; Nemo 60→59; RB3 sealed root 112→57/120 + format collapse | rejected |
| auto-discovery (`skills advertised + read`) | model chooses to load | 0/4 reads; ≈plain | rejected mechanism |
| `consistency` | verdict must match own bits | alone/with others no robust exact gain; improves format sometimes | keep as component only |
| `format` | exact line, 3 non-empty fields, no prose | improved completeness (4/4 vs 3/4) | keep as component |
| `witness` | cite printed violating probe / control | alone in thinking-off collapsed format; with cfw no exact gain | untested clean alone |
| `consistency+format` (cf) | — | 4 rounds: 73/96 tie plain; contra 9 vs 6, fc 2 vs 0 | rejected as-is |
| `cf+witness` (cfw) | — | 74/96 vs 73; bits 552 vs 539; contra 9 vs 6, fc 2 vs 0 | rejected as-is |
| `cfw+state` (v3) | literal simulation, final state, boundaries | r0–3 84 vs 73; r4–7 76 vs 79; 8-round +4.1 pp but fc 8 vs 3 | rejected (no replication, safety) |
| T=0 + thinking off | config | 1–9/96 exact across arms; format collapse | rejected (thinking required) |
| `cfw+state+literal` (v4) | adds explicit return-expression evaluation | dev-hard 8 rounds: **175/192 vs plain 152/192 (+12.0 pp, McNemar p=0.00007)**; **fresh unseen families 42/48 (87.5%) vs plain 44/48 (91.7%) — did not generalize**, contra 2 vs 0, fc 1 vs 0 | reject as general rule; dev-fit only |

## 4. Generalisation battery (to prove a rule, not just fit 8 dev families)

All executable-truth, version-pinned, hidden-test where applicable, calibrated to
40–70% plain on a separate split:

| Suite | Task | Oracle | Notes |
|---|---|---|---|
| RB3 engine fresh sealed v2 | multi-domain synthetic review | execute candidate variants on probes | new mechanisms; hash-frozen; ≥120 rows |
| **CRUXEval** | predict code output / input | execute reference function | directly tests state/literal simulation |
| **QuixBugs** / EvalPlus (HumanEval+/MBPP+) | bug fix / function synthesis | hidden pytest | real code, edge cases |
| **LiveCodeBench** versioned | algorithmic coding | hidden tests | contamination-controlled releases |
| **SWE-bench Lite/Verified** subset | repo issue repair | repo tests | for NemoChonk/DeepSeek tier; likely too hard for small Qwen |
| **Spider 2.0 / BIRD-CRITIC** | SQL write/debug | execute on DB | schema/reasoning diversity |
| MSRF holdout sources (MATH/BBH/MMLU-Pro) or **GSM-Symbolic** | math/logic | exact answer | non-code transfer |
| Optional ARC-AGI / ZebraLogic | abstract reasoning | exact grid/answer | difficulty check first |

Controls: sham rule of equal length; second model (NemoChonk); fresh families not used
in prompt development; never train on sealed items; isolate model-generated code.

## 5. Extrapolation procedure (how to generate next rules)

For each new failure signature from the taxonomy, fill:

> `If [observed failure signature], then [short procedural constraint], measured by [metric].`

Rule families with examples/status:
- **Consistency / strict-AND:** verdict follows evidence; PASS only if all bits match.
- **Witness / witness-must-differ:** cite the exact violating probe/value; never a
  matching probe. Metric: RB2 E2/E4.
- **Format / schema lock:** exact rows, non-empty fields, no prose; repeat contract at
  end or give one compact example. Metric: complete rounds.
- **State / literal:** simulate in printed order; track variables/maps/flags; final
  state; ignore names/comments/intent. Metric: bit errors on position 5–6/edge probes.
- **Boundary:** inclusive/exclusive limits, caps, equality/ties, empty/None, last item.
- **Recompute:** independent second simulation; if it disagrees use the second.
  Metric: bit errors vs token cost.
- **Case-quality audit first:** if a row fails in ~all arms/rounds (e.g.
  `persistence_manifest_crash:1`, wrong probe in 7/8 plain rounds; `crash_recovery_txn_wal:2`
  5/8), check the item/policy/oracle for ambiguity before adding prompt rules.

## 5a. External CRUXEval result (positive)

Full 800-item plain scan: 723/800 (90.4%) → 77 hard items. On hard slice, 3 paired
rounds (231 rows): plain 125/231 (54.1%) vs adapted v4 148/231 (64.1%), +9.96 pp,
v4 wins 50 / plain 27, McNemar p=0.0117; per-round plain [39,43,43] vs v4 [48,52,48].
This is the first external unseen-suite gain; still needs sham control, second model,
and fresh sealed split-half confirmation before a general claim.

## 5a-bis. Second-model check (NemoChonk)

On a 32-item subset of the CRUXEval hard slice, NemoChonk plain scored 47/48 parsed
(97.9%) with one 300 s timeout; v4's first packet also timed out (300 s). Nemo is at
ceiling here (no headroom) and ~200–300 s per 16-item packet, so this check is
uninformative for rule efficacy. A mid-capability second model (e.g. Muse-Glimmer) and
smaller packets (4–8 items) are needed.

## 5b. Fresh-family results (ceiling problem)

- 4 new mechanisms (`families_fresh.py`): plain 44/48 (91.7%) vs v4 42/48 (87.5%) —
  no gain, v4 worse safety (2 contra, 1 fc vs 0/0).
- 4 new harder mechanisms (`families_fresh_hard.py`: RW-lock, LWW KV tombstone,
  prefix+checksum WAL, generation buffer): plain 12/12 at round 0 — still ceiling.

Conclusion: hand-authored synthetic families are either near ceiling for ThinkingCap
(plain 92–100%) or span ambiguous multi-step code where prompt rules cannot be shown
to generalise. Proving a rule now requires **calibrated external executable suites**
(CRUXEval output prediction, QuixBugs/EvalPlus hidden tests, LiveCodeBench), not more
hand-written families, plus a real fresh sealed set calibrated 40–70% plain.

## 5c. Extrapolation roadmap (candidate rules derived from v4 evidence)

All to be tested one-at-a-time on the 77-item CRUXEval hard slice vs v4 (and plain),
2–3 paired rounds, checking exact/flips/tokens/time/format:

1. **Recompute** (consistency+witness): after first simulation, recompute from
   scratch; if results differ, re-check and use the corrected literal. Targets
   residual literal/order slips; watch token/time cost.
2. **Mutation/aliasing** (state+literal): track in-place mutation, shared references,
   copies/slices, iteration over mutating collections. **Tested: v4+mutation 94/154 vs
   v4 100/154 (−3.9 pp, p=.48) → rejected.** Residual v4 misses (54 over 2 rounds) are
   mostly character-level string/list transformation slips; only 1/54 exception-related.
3. **Exception awareness** (literal): if an operation is undefined for the concrete
   values, the result is that exception — don't invent a value; don't claim an
   exception unless one is actually raised.
4. **Falsification before final**: try one concrete contradictory check; revise if it
   succeeds. Universal across code/math; needs stop rule.
5. **Exact built-in semantics checklist**: sort order/stability, dict insertion order,
   `==` vs `is`, bool/int, range bounds, division/modulo, truthiness. Risk: becomes a
   knowledge list; test carefully.
6. **Stop/verify rule** (MSRF v5 transfer): stop once checked; never repeat steps.
   Targets long packets/cost/caps.
7. **Cross-domain v4 test**: apply adapted v4 to MSRF math holdout / GSM-Symbolic and
   a pytest build task; tests transfer beyond code output prediction.

## 6. Current status and next steps

Done: v4 screen (dev 8 rounds + CRUXEval hard slice + sham control); mutation extension
rejected; prompt stacking plateaued; 4B QLoRA prompt-free transfer proved on held-out
CRUXEval (3 seeds, +7.5 pp, p<.05, sham 1.25% — see `FINETUNE-4B-E2E.md`).

Next:
1. Fresh non-public executable task family (sealed, calibrated 40–70%, new mechanisms) to
   test generalisation of both v4 prompt and the 4B QLoRA recipe beyond CRUXEval.
2. Second-model check on a difficulty-matched slice (Qwen3.8-27B / Muse with their own
   failure-selected split; NemoChonk/ThinkingCap hard slice is at ceiling for strong models).
3. If pursuing prompt rules: freeze RB3-v2 sealed and run one pre-registered v4 vs plain
   confirmation (RB3 v1 is spent); otherwise freeze v4 and keep training/distillation as
   the main lever.
4. Scale QLoRA only after fresh-family validation: more diverse oracle train data, seed
   repeats, then RLVR; 27B QLoRA post-4B.
