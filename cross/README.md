# AgentCache | When a cache hit changes the policy choice

Run python3 cross/report.py from the repository root for the included aggregates. Regenerate the missing-run logs and lengths below before using cross/score.py.

## Design

Use four non-overlapping completion-ordered windows per workload at 20%, 40%, 55%, 85% of request count (rounded down). FreeInference C/D/A/B start at 65509/131019/180151/278415. Chutes G/H/E/F start at 103163/206326/283699/438444. All 5,000 requests per window were retained. The first 1,000 warm the empty cache. Capacities of 16,384, 32,768 and 65,536 blocks (16 tokens per block) reuse those windows. There are 40,000 sampled requests, 32,000 scored. The 24 settings are correlated. The FreeInference 32K observations are reused from the discovery run, including its extra S3FIFO diagnostic which is excluded from this comparison due to self-evictions.

For each LRU, SIEVE and RandomCompute history, count either every resident position or only the consecutive hits before the first gap. Modeled prefill weight at zero-based position j is 865+2j. C(n)=n(864+n). All-resident missed cost sums C(end)-C(start) over missing intervals. Prefix missed cost is C(n)-C(first missing index), zero on a complete hit. The script checks full replay request and block counts, intervals and both simulator metrics before scoring tails. Uniform block scores are a sensitivity test. Ties use policy order LRU, SIEVE, RandomCompute.

- scores.csv gives percent savings, requests where the two rules diverge, and self-evictions over all 5,000 requests.
- summary.csv compares the two winners on each 4,000-request tail. loss_pp divides the excess prefix cost of the all-resident winner by uncached cost and multiplies by 100. extra_pct instead divides by the lowest prefix cost. chunks_favoring_prefix counts 500-request chunks where the prefix winner beats the all-resident winner under prefix scoring. flagged lists policies with self-evictions. The clean subset removes the whole setting if any of the three was flagged.
- Exploratory temporal check added after initial comparisons. Select each winner on requests 1001–3000, evaluate both choices and fixed LRU under prefix scoring on 3001–5000. Each policy keeps its own warmed state. No live switches. Report sums baseline cost minus selected cost divided by summed baseline cost. Larger workloads get larger weight. This split is retrospective, with no untouched external test.
- One simulation per policy and setting. Fixed histories omit feedback on future eviction, batch scheduling, pinning, latency and engine-specific reuse. No real GPU or vLLM measurements. No claim of a new eviction algorithm.

## Regenerate simulations

Install numpy and zstandard, CMake, Ninja and upstream build dependencies. Sources are from [Harvard MaDSys](https://huggingface.co/datasets/harvardMadsys/2026_prefixcache). Compressed file SHA-256 checks are embedded in audit.py and cross/data.py. Use a separate copy for regeneration.

```bash
mkdir -p tools data
for trace in freeinference chutes; do
  curl -fL "https://huggingface.co/datasets/harvardMadsys/2026_prefixcache/resolve/main/$trace.lcp.zst" -o "data/$trace.lcp.zst"
done
python3 audit.py
git clone https://github.com/cacheMon/PrefixSim.git tools/PrefixSim
git -C tools/PrefixSim checkout c8a7205bb8dcd49d3cbed4dd34b1a11edcdb855f
git -C tools/PrefixSim submodule update --init --recursive
cmake -S tools/PrefixSim -B tools/build -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_POLICY_VERSION_MINIMUM=3.5
cmake --build tools/build --target prefixsim -j 4
bash gap32/prepare.sh
python3 cross/data.py
python3 cross/run.py ABCDEFGH
rm -f cross/{A,B,C,D}.sizes
python3 cross/score.py
python3 cross/report.py
```
