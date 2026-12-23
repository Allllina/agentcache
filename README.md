# AgentCache

How much does the choice of cache policy depend on when a serving engine can reuse KV blocks? This repository evaluates that question with C++17 trace replay and Python checks.

[Research review and duration experiment](engine/duration.md) examines how long a backfill can occupy KV blocks before it delays the queue head.

[Held-out benchmark](gate/README.md) rejected a duration-based admission rule on previously unused windows. The test compares queueing under six policies and separates observed history from a future-informed diagnostic.

[Cache-state investigation](mechanism/README.md) traces a simulated 63.56-second delay to 4,478 fewer shared slots across the same active jobs. A separate vLLM pool test isolates how eviction and delayed publication interact.

## Engine validation

[CPU integration with vLLM 0.35.0](engine/README.md) matched cached-token counts in five offline generation cases using a tiny model with dummy weights. A separate differential test found zero serial hit-count mismatches against vLLM's full-attention cache manager across 2,000 synthetic requests replayed at four capacities. The trace studies below remain simulations. No GPU performance measurements are available.

[Live CPU scheduler experiment](engine/README.md#scheduler-integration) ran four cases under three policies in vLLM. With a long backfill, reserving capacity restored the blocked request’s start from step 25 to step 8 while increasing total steps from 33 to 40. These are scheduling steps on dummy weights, not latency measurements.

[CPU timing results](engine/README.md#paired-timing-experiment) cover 288 measured batches across two processes. In the fits case the third request reached its first token earlier in all 24 paired comparisons under quarter reservation. Its median TTFT fell from 21.23 to 7.00 ms. Batch throughput did not consistently improve. The tiny dummy model is a controlled scheduling test.

## Admission scheduling

[Bounded overtaking under KV pressure](admission/README.md) compares FIFO with three capacity-aware alternatives. At 16K blocks, allowing four overtakes reduced the fraction waiting from 31.56% to 28.11%. One request still waited 71.63 seconds longer than under FIFO. The [paired results](admission/summary.csv) track individual harm alongside averages.

[Dynamic capacity reservation](adaptive/README.md) tests whether a block budget protects waiting requests. At 16K it reduced the number of requests delayed relative to FIFO at the cost of higher queueing rates versus the count-only policy. The benefit reversed at 32K on the original windows.

## Cache policy results

On eight 5,000-request windows from FreeInference and Chutes, the preferred policy between LRU and Second Chance changed in 6 of 24 settings when going from arrival-ordered serial replay to concurrent admission with immediate reuse. Delaying visibility until completion changed 5 of 24 relative to the same serial baseline. Each window was reused at three capacities.

These are simulations. The recorded durations remain fixed. The model does not predict GPU latency or reproduce the full vLLM scheduler.

## Verify the snapshot

Run from the repository root with Python 3.12, prometheus-client and a C++17 compiler.

    make check

The three C++ programs run assertion tests without arguments. Python checks compare the included aggregate tables. The probe test uses synthetic metrics.

## Reproduce from traces

1. [PrefixSim comparison](cross/README.md) describes upstream versions and trace preparation.
2. [Serial replay](live/README.md) compares release orders and lookup rules.
3. [Concurrent replay](parallel/README.md) adds reference counts, capacity limits and FIFO admission.

Raw traces, upstream implementations, per-request logs and compiled binaries are excluded. Obtain traces from [Harvard MaDSys](https://huggingface.co/datasets/harvardMadsys/2026_prefixcache) under the provider's terms.
