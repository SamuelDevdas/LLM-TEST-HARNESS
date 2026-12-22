# RB1 — NemoChonk-Nano-95B-A7B-Preview-oQ3h-mtp (larger model)

Run: SD `output/review-bench/rb1-nemochonk-20261222/` (fresh 4 rounds, both arms,
timeout 300 s, oMLX 0.8.8 / Splash 1.9.1, native vlm + own MTP, T=1.0, top_p=0.95,
top_k=20, enable_thinking=true, Pi `maxTokens=32768`). Identical protocol to the
ThinkCap and Swift runs.

## Scores (merged 4 rounds; plain round 3 from documented repeat)

| Arm | Exact reviews | Exact old bugs | Exact partial fixes | False alarms | Verdicts | Probes | Contradictions | Per-round exact | Median s |
|---|---:|---:|---:|---:|---:|---:|---:|---|---:|
| plain | **60/60 (100%)** | 20/20 | 20/20 | 0/20 | 60/60 | 360/360 | 0/60 | [15, 15, 15, 15*] | 229.2 |
| guided | **59/60 (98.3%)** | 19/20 | 20/20 | 0/20 | 59/60 | 360/360 | 1/60 | [14, 15, 15, 15] | 242.4 |

\* Plain round 3 first attempt hit the frozen 300 s timeout (exit 124, no reply kept).
The pre-registered one documented repeat (`rb1-nemochonk-r3plain-repeat-20261222/`,
275.8 s, 22,618 completion tokens) returned **15/15 exact, 90/90 probes, 0
contradictions**. Both attempts are preserved; the merged evidence dir uses the
completed repeat for round 3.

Plain first-attempt (rounds 0–2 complete) was 45/45 exact; the repeat confirms plain
is **perfect on all 60 rows** in this sample.
- Guided: all 6 probe bits correct in every row (360/360), but one **contradiction /
  false clearance**: round 0 `U0` (lax input parser, expected FAIL) was marked PASS
  while its own bits implied FAIL. This is the C569-style failure class.
- Guided therefore shows no benefit over plain on completed rounds: plain 45/45 exact
  (100%) vs guided 44/45 (97.8%) on rounds 0–2; guided had 1 contradiction vs 0.

## Cost (oMLX server deltas per call; metrics-*.json)

| Arm | Prompt tok | Completion tok | Cached tok | Completion tok / wall s | Loaded model GiB |
|---|---:|---:|---:|---:|---:|
| plain (4 completed) | ~1407 | ~18,021 mean (15,029–22,618) | 0 | ~75 | 45.54 |
| guided | ~1550 | ~18,842 mean (14,759–21,304) | 0 | ~81 | 45.54 |

Server-side generation ~141–173 tok/s; wall time 179–263 s per completed call.
Prompt tokens include the growing chat context; completion tokens include hidden
reasoning at `enable_thinking=true`.

## Interpretation

- NemoChonk is by far the strongest local reviewer on this frozen v1 bench: **60/60
exact plain (100%)** and 59/60 guided (98.3%); 0 false alarms in both arms.
- The guide did not help; it added one false clearance (contradiction) and ~4.6% more
  completion tokens. Same direction as ThinkingCap (guide neutral/negative on fresh
  rounds), opposite to the single saved smoke pair.
- Plain round 3 first attempt timed out at 300 s (inference-budget/latency failure, not
  content). The documented repeat was complete and perfect; both attempts are preserved.
