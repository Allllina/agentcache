# Held-out test of conservative backfilling

**Decision: stop the history rule.** The [plan](plan.md) was committed before extracting these windows. The conservative predictor reduced mean queue wait in only two of four active primary settings. The largest wait penalty exceeded the predeclared one-second budget. No parameters were adjusted after evaluation.

| Rule | Median reduction in mean queue wait | Observations delayed vs FIFO | Largest additional wait |
|---|---:|---:|---:|
| Count4 | 34.29% | 200 | 63.56 s |
| Quarter | 21.65% | 288 | 67.72 s |
| Age | 1.41% | 644 | 8.97 s |
| History | 0.33% | 269 | 8.17 s |
| Future, diagnostic only | 12.96% | 357 | 63.56 s |

Each row summarizes the same four settings with at least 1% queueing under FIFO. Each setting contributes one relative change to the median. The 20,000 active observations reuse window L at two capacities. They cover 15,000 distinct sampled requests. All four windows together cover 20,000 distinct requests. No assumption of independent replication or inference about end-user latency.

## Why timing alone is insufficient here

At 32K in L, the future control admitted only candidates that would finish by the next scheduled completion. With publication at completion, 251 requests still incurred extra queue time, up to 63.56 seconds. With immediate publication the control delayed zero in this setting. The full L replay reproduced byte for byte.

The control has future information only for this local decision. It cannot preserve future cache state or guarantee that other pending requests will share the same slots. The model selects the latest published duplicate, without rediscovering older copies on eviction. Test that implementation choice and track individual pins before attributing the difference to engine behavior. Immediate and completion publication each use their own matched FIFO. The comparison changes the entire scheduling path.

## Reproduction

Use the two compressed files from [Harvard MaDSys](https://huggingface.co/datasets/harvardMadsys/2026_prefixcache) under data/ as described in cross/README.md. Run once from a clean working tree using Python 3.12 with zstandard and a C++17 compiler.

    python3 gate/extract.py
    make gate/run
    ./gate/run gate/[K-N].jsonl > gate/results.csv
    python3 gate/check.py

The trace lists prompt blocks and relative timestamps. K/L start at 98264/229283 and M/N at 154745/361071 by completion index. The simulator uses a seeded tie permutation before sorting by arrival. The model reserves the whole prompt throughout a fixed holding time and excludes boundary traffic, decode growth, preemption and engine overhead. Absolute waits can be extreme in saturated settings. Analysis includes all 5,000 requests per setting, with a cold start. All duration columns ending in _us use microseconds. sum_us divided by 5,000 is mean wait. passes counts pairwise overtakes. Added wait is clipped to zero per observation before taking percentiles. This measures individual delay, not fairness across users.

History uses nearest-rank quantiles from a rolling window of completed jobs. When fewer than 16 durations or four surviving durations are available it declines to backfill. Only the future diagnostic reads a candidate's realized duration before admission. Age limits overtakes once any skipped request has waited one second. It does not bound the duration of earlier admissions.
