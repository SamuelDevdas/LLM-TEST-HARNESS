# RB1 — Swift-Qwen4-35B-A3B-MLX-4bit (speed contrast)

Run: SD `output/review-bench/rb1-swift-20261222/` (fresh 4 rounds, both arms, timeout
300 s, oMLX 0.8.8 / Splash 1.9.1, same frozen protocol and server settings as
ThinkingCap: T=1.0, top_p=0.95, top_k=20, enable_thinking=true, dflash on,
Pi `maxTokens=32768`).

## Result: 7/8 calls incomplete (cap/instruction failure)

| Round | Arm | Exit | Seconds | Completion tokens | Outcome |
|---|---|---:|---:|---:|---|
| 0 | plain | 65 | 153.9 | 32,768 | capped (Pi stopReason != stop) |
| 0 | guided | 65 | 154.9 | 32,768 | capped |
| 1 | guided | 65 | 142.9 | 32,768 | capped |
| 1 | plain | 65 | 163.8 | 32,768 | capped |
| 2 | plain | 0 | 11.1 | 1,951 | refused/malformed (extra lines, 0 rows) |
| 2 | guided | 65 | 137.9 | 32,768 | capped |
| 3 | guided | 65 | 139.9 | 32,768 | capped |
| 3 | plain | 65 | 156.9 | 32,768 | capped |

Exact reviews: 0/60 plain, 0/60 guided (all rounds incomplete; evaluator reports
INCOMPLETE). Throughput ~154–181 tok/s server-side; loaded-model memory from metrics.

## What happened

- 7/8 replies generated exactly 32,768 completion tokens = Pi's `maxTokens` ceiling;
  gold: oMLX `max_tokens` is unset and Pi stops with `stopReason=length`, so Pi's runner
  rejects the reply (`exit 65`) and no text is kept.
- The one call that stopped within budget (round 2 plain, 11 s) **refused the task**:
  "I can't produce the requested review as specified: the prompt defines policies and
  probes but provides no candidate implementations to evaluate, and the output format is
  internally inconsistent...". It emitted prose instead of the required 15 rows.
- Configs for Swift and ThinkingCap are identical (same engine, dflash, sampler,
  thinking flag, Pi maxTokens); the failure is model behaviour, not runner config.
- No retries were done; the frozen protocol forbids silent retries and this would not
  change the length-stop cause.

## Interpretation

Under the frozen Review Bench protocol, Swift-4bit is not usable as a reviewer:
it either loops to the 32k cap or refuses the task. This is a **capability /
instruction-following failure**, not a guide-content effect (both arms failed). Any
future Swift evaluation needs a pre-registered protocol change (e.g., lower temperature
or explicit output-budget contract) and must be reported as a new configuration, not
compared directly to RB1.
