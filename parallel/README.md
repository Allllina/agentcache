# Concurrent prefix replay

Run python3 parallel/check.py from archive root to verify all 192 rows against the 48 prior serial results and reproduce summary.csv. Use live/README.md to regenerate JSONL and download the original traces. Then run in bash with C++17 and Python 3.12 plus zstandard.

    python3 parallel/times.py
    c++ -O3 -std=c++17 -Wall parallel/run.cpp -o parallel/run
    parallel/run
    parallel/run gap32/[A-D].jsonl cross/[E-H].jsonl > parallel/results.csv
    python3 parallel/check.py

The no-argument binary tests reference counts, shared pins, blocked admission, delayed publication and the serial unit cases. Keep assertions enabled. Timing files are regenerated from source, with per-request lengths checked against prior windows.

Each workload uses 4 windows by completion index, 5,000 requests each. Score the same final 4,000 completion IDs regardless of start order. The 1,000 excluded IDs can overlap scored ones. Exclude outside-window traffic. Requests with equal starts use completion index as tie breaker. Keep 157 zero-duration records. The two serial modes differ only in ordering. For concurrent modes, use recorded start as offered arrival and recorded duration as a fixed holding time shifted by any simulated wait. Reserve all traced blocks together. A pinned hit shares one slot across requests. A miss requires a free slot. Block FIFO admissions until enough capacity returns. Finish before simultaneous arrivals and release slots in reverse order when reference counts reach zero.

Early exposes computed keys at admission. Late exposes them at completion. Actual block readiness is unknown. Most recently published duplicate owns the index and earlier copies are not rediscovered on eviction. This simplification can create gaps in late mode. Neither mode represents a calibrated engine or a latency bound. Ignore decode growth, batching, preemption, omitted boundary traffic and service-time feedback. No vLLM or GPU execution.

Summary wins count Second Chance over LRU in weighted prefix savings. median_pp is the paired difference in percentage points. Flips compare strict winners to serial arrival order. Hole cases count settings where either policy sees any resident block beyond a gap. The waited count includes all 5,000 requests per window, including head-of-line blocking. Reported waiting fractions are simulated, not observed. Peak jobs and waits apply only to concurrent modes. A-D are FreeInference, E-H Chutes. Capacities repeat requests. No independence assumed.
