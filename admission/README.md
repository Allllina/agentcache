# Admission under KV pressure

When the oldest request cannot reserve enough KV blocks, how far should we let smaller requests move ahead? We hold LRU and reverse release fixed and vary admission alone.

The scheduler sees the first eight currently waiting requests. It tries them in order until one fits, accounting for pinned blocks shared with active requests. Every skipped request gets a counter. Once a request reaches its limit, nobody behind it can pass it again. Limit 0 implements FIFO. Limits 1 and 4 bound overtakes. Limit 5000 is effectively uncapped within a 5000-request window. All modes use the same eight-position scan bound. No decisions use future service times. At a timestamp we release completed jobs before admitting new work, and immediately process zero-duration jobs.

## Paired results

At 16K blocks, eight windows replayed twice under different block visibility assumptions give 80,000 request observations from 40,000 distinct trace rows.

| Overtake limit | Waited | Helped vs FIFO | Harmed vs FIFO | Worst extra wait | Most overtakes |
|---|---:|---:|---:|---:|---:|
| FIFO | 31.564% | 0 | 0 | 0 s | 0 |
| 1 | 31.101% | 22,273 | 1,076 | 67.28 s | 1 |
| 4 | 28.109% | 23,602 | 784 | 71.63 s | 4 |
| Uncapped | 12.991% | 24,828 | 327 | 304.36 s | 1,194 |

A smaller fraction harmed can coincide with a larger individual penalty. In window F at 16K with immediate visibility, limit 4 added 71.631 seconds to one request relative to its own FIFO wait. An additional cap on elapsed age would stop further overtakes but could still leave a long-running job holding the required slots. The synthetic test in run.cpp isolates this case. A useful next comparison is a reservation policy with explicit service-time prediction error.

Across all 48 paired settings, limit 4 improved mean wait in 23 and tied in 25. Three settings had worse maximum wait even though none had worse p99. This exploratory comparison reuses workloads and tuning settings. No independent validation or GPU latency claims.

## Reproduction

Run `make check` at the repository root for unit and aggregate checks. Follow [concurrent replay](../parallel/README.md) to regenerate JSONL and timing files, then run in bash from the root.

    make admission/run
    ./admission/run gap32/[A-D].jsonl cross/[E-H].jsonl > admission/results.csv
    python3 admission/check.py

FIFO must match prior waited counts and weighted prefix savings in every setting. Queue statistics include all 5,000 rows including zero waits. Percentiles use nearest ranks. Helped and harmed compare waits at identical trace indices. Span measures first arrival through final completion. Cache scores exclude the first 1,000 completion IDs. Wait times use fixed trace durations as slot holding times. They include simulated head-of-line blocking and exclude scheduling overhead. Early and late publication, capacity reuse and trace limitations follow the concurrent replay design.
