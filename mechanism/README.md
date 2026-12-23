# How prior cache state can delay a later request

Post hoc investigation of the worst delay under the future-informed diagnostic in [the held-out evaluation](../gate/README.md). The target is zero-based completion index 1036 in window L, 32,768 slots, completion-time publication. This is one selected failure case. Its frequency and wall-clock impact in deployed engines remain unknown.

## Matched inventory at arrival

Four running requests (1032, 1033, 1045, 1051) have identical start and end offsets in both paths. Requests 1045 and 1051 hold 12,852 and 10,832 slots respectively. Under FIFO they share 4,478 slots. Under the future-informed rule they share none. The same logical content can occupy several physical slots.

| Policy | Physical pins | Available | Target demand | Slack after admission | Target wait |
|---|---:|---:|---:|---:|---:|
| FIFO | 21,723 | 11,045 | 10,083 | +962 | 0 |
| Future | 26,201 | 6,567 | 10,083 | −3,516 | 63.557677 s |
| Future until arrival, then FIFO | 26,201 | 6,567 | 10,083 | −3,516 | 63.557677 s |

The target shared zero active pins. In the frozen path, even after the two smaller jobs finished, only 9,084 slots were available. Request 1045 released 12,852 slots at +63.557677 seconds. The target then started with 21,936 available. Stopping further overtakes at arrival was too late. Immediate publication removed the delay for this target. These interventions change the replay path, and do not identify exactly which earlier eviction initiated the divergence.

## Alternative duplicate handling

Legacy keeps the latest publication with no fallback. Newest and oldest track all published copies in per-key circular lists. Oldest follows the insertion order of vLLM 0.35.0 BlockHashToBlockMap. The target waited the same time under all three variants. Across the full L/32K completion window the number delayed vs matched FIFO changed from 251 to 350 to 505. The choice matters for aggregate estimates. Retain legacy for reproducing the prior benchmark.

## Separate pool test

In vLLM 0.35.0 with nine usable slots, two synthetic allocations of five and four blocks share two prefix keys. Cross eviction of the seed prefix with publication before or after the second allocation. Only eviction plus delayed publication leaves zero free slots. The other three cases leave two. The harness controls ordering and calls the real BlockPool and FullAttentionManager. It does not run a serving scheduler or measure GPU latency.

## Reproduction

Prepare [the same four windows](../gate/README.md). From the repository root run:

    make mechanism/run
    ./mechanism/run gate/[K-N].jsonl > mechanism/results.csv 2> mechanism/events.csv
    python3 mechanism/check.py

With the CPU environment in [engine](../engine/README.md), run python3 mechanism/pool.py to repeat the pool test. The default checks read the saved pool.json. Of 147 replay rows, 144 cross four windows, two capacities, two visibility rules, three duplicate policies and three schedulers. Three additional rows stop overtaking at target arrival. Each matched baseline uses the same copy policy. The future policy uses actual durations for diagnostic purposes only.

Event records start with kind, copy policy, scheduler and immediate-publication flag. Head records then give relative microseconds, free slots, prefix hits, shared active hits, admission flag and the distinct pinned key count at first inspection. Pin records give window-local holder index, total slots, exclusive slots and start/end offsets in microseconds at that inspection. No prompt content is included.
