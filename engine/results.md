# A queue position can hide a latency regression

**Keep native ordering as the default.** In the fits case, the second request entered at step 8 under all three policies. With Quarter it waited longer for its first token in all 12 pairs, even though the third request benefited in all 12. A guarantee about admission steps alone would miss the cost to the waiting request.

## Design

We ran one CPU session with SmolLM2-135M, float32, two PyTorch threads and vLLM 0.35.0. Each batch began with an empty prefix cache and three synthetic prompts. Native preserves order. Count4 lets a smaller request pass a blocked request up to four times per blocked request. Quarter also limits promoted prompt blocks to a quarter of capacity and reserves room for the largest skipped prompt. The pool held 16 usable blocks.

We discarded 12 warm-ups and measured 144 batches, balancing all six policy orders twice per case. Greedy token IDs matched across variants within each case. These are repeated measurements of four constructed workloads on one host.

## Results

TTFT columns show median milliseconds for the second and third requests. Throughput shows the median paired percentage change in output tokens per second relative to native.

| Case | Policy | Second TTFT | Third TTFT | Throughput change |
|---|---|---:|---:|---:|
| Fits | Native | 996 | 995 | — |
| Fits | Count4 | 1,679 | 590 | −3.54% |
| Fits | Quarter | 1,929 | 535 | −5.40% |
| Protect head | Native | 1,090 | 1,494 | — |
| Protect head | Count4 | 2,196 | 533 | −0.96% |
| Protect head | Quarter | 1,195 | 1,656 | −10.49% |

In fits, the median paired change under Quarter was **+897 ms** for the second request and **−402 ms** for the third. Taking paired differences before computing the median gives different values from subtracting table entries.

In protect head, Count4 moved the second request from step 8 to 25. Quarter restored step 8 and reduced its median TTFT relative to Count4. Native still had the lowest observed median for that request.

Two controls limit interpretation. In room all policies admitted all requests at step zero, yet Quarter showed a +15.33% paired throughput change. Host variability or implementation overhead can affect comparisons even with identical schedules. In over_budget, Quarter declined a five-block promotion that Count4 accepted. Count4 improved third-request TTFT in 11 of 12 pairs while slowing the second in 10 of 12.

## Where the delay appears

We reran fits in two fresh CPU processes. Each process used four warm-up batches followed by 48 measured batches. Each repetition compares native and Quarter with the third request generating either eight tokens or just one. Both policies run first six times per output length. Both processes reuse the same randomized order. Output IDs match across policies within each length.

At step 1 Quarter admits the third prompt while the first request decodes. With eight output tokens, steps 2–7 then decode two requests under Quarter and one under native. With one output token, both policies decode only the first request during those six steps. In both conditions the second request enters at step 8.

Each cell is the median of 12 paired differences (Quarter minus native) in milliseconds. Positive values mean more elapsed time under Quarter.

| Session | Third output | Second TTFT | Steps 2–7 | Scheduler calls through step 8 | Second slower |
|---|---:|---:|---:|---:|---:|
| 1 | 8 | +595.2 | +481.9 | +0.010 | 12/12 |
| 1 | 1 | +42.1 | +1.4 | +0.123 | 8/12 |
| 2 | 8 | +597.0 | +431.6 | +0.279 | 9/12 |
| 2 | 1 | −133.0 | −94.6 | −0.504 | 4/12 |

**The extra time concentrates in shared decoding.** Within each repetition, subtract the one-token policy gap from the eight-token gap. For steps 2–7 this contrast was positive in all 24 comparisons, with session medians of +463 and +573 ms. For second-request TTFT it was positive in 20 of 24. Each contrast is computed before taking the median.

Each step spans scheduling through the moment the engine begins processing results. It includes execution, sampling and host overhead. Scheduler calls form a subset of this time. The one-token control changed sign between sessions despite equal decode widths, so host variability matters. These measurements locate the delay within the CPU pipeline. They cannot identify a specific kernel or predict GPU performance.

[Trace 1](evidence/steps.json) · [Trace 2](evidence/steps2.json) · [Reproduce](README.md#cpu-step-tracing) · [All four original cases](evidence/smol-cpu.csv) · [Original measurements](evidence/smol-cpu.json)
