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

## Next experiment

Record elapsed time per scheduler step and separate prefill from decode before attributing the delay to a particular operation. Repeat in independent processes on a dedicated GPU. Track harm to the blocked request alongside any improvement to the promoted one. GPU results and production workload effects remain unknown.

[All four cases](evidence/smol-cpu.csv) · [Raw measurements](evidence/smol-cpu.json) · [Reproduction](README.md#real-weights)
