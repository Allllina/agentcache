# AgentCache | Stateful serial replay
Run from the archive root. Use Python 3.12, prometheus-client, and C++17.
 
    python3 live/check.py
    python3 live/test_probe.py
    c++ -O3 -std=c++17 live/replay.cpp -o live/replay
    live/replay

The last command runs embedded small-cache tests. To regenerate results, first regenerate the eight JSONL windows as described in cross/README.md (stop after cross/data.py). Then run in bash:

    live/replay gap32/[A-D].jsonl cross/[E-H].jsonl > live/results.csv
    python3 live/check.py

## Interpretation
Each request pins either all matched slots or the contiguous prefix. Other positions allocate slots from the free queue. On completion release all slots in reverse or forward order. Newest duplicate owns the lookup entry. No scored duplicate writes occurred in the prefix replays. Second Chance marks reused slots and grants them one extra trip through the queue before eviction. This is a queue variant, separate from the previous SIEVE and RandomCompute. Input assumes the supplied one-array-per-line JSONL format and 32-bit unsigned IDs. Keys intern exact parent and ID pairs.

Each row totals modeled prefill weights over 4,000 requests after 1,000 warm-up requests. all_saved credits all resident positions, prefix_saved credits only leading hits. Divide by total for savings. hole_blocks counts resident blocks after a miss. Compare all_saved in all-lookup mode to prefix_saved in that same mode for fixed flips, or to prefix_saved from prefix lookup for live flips. Count only strict winner changes. The forward control has six fixed and two live flips. Reverse has zero of either. Across 24 repeated window-capacity pairs, reverse LRU agrees with the earlier PrefixSim weighted scores within 1e-7 percentage points. Reverse Second Chance beats LRU in 21 pairs, with small median gains. No inference of independent statistical significance.

Serial completion order excludes concurrent pins, partial blocks, last-token recomputation, decode scheduling and GPU timing. Release order follows https://docs.vllm.ai/en/latest/design/prefix_caching/ for the reverse arm. This is a simplified model.

## Optional local instrumentation
On a dedicated idle vLLM server at 127.0.0.1 port 8000 with prefix caching, a completion-capable model and sufficient context, run python3 live/probe.py. Sends one warmup and 20 synthetic serial requests. Reads https://docs.vllm.ai/en/latest/usage/metrics/ counters. Reports mean server TTFT, generation tokens per wall second, token hit fraction, and post-run KV pool usage (not peak GPU memory). No policy changes. Stock engine metrics cannot validate alternate policies alone. Only parser and delta tests were run. No GPU results.
