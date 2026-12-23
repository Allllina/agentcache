# How much capacity should backfills use?

A count limit treats a tiny request and a near-capacity request equally. This experiment adds a size check to the four-overtake rule. The default replay remains unchanged.

## Rule

Scan up to eight waiting requests. A backfill must fit now under the usual physical pin checks. Let C be cache capacity, B the full block count of running backfills, S the largest request skipped in this scan, and N the candidate's size. Accept a backfill only when

    B + N <= min(floor(C / divisor), C - S)

Charge even shared blocks at full size until the backfill completes. Ordinary queue-head admissions remain unrestricted by this budget. The rule uses no future durations. It checks whether each skipped request individually fits alongside active backfills once ordinary jobs drain. It offers no wait-time guarantee. Test divisors 1, 4 and 16. Divisor 0 means FIFO. The separate count4 baseline has no size check.

## 16K results

Each observation pairs one request with FIFO under the same visibility assumption. Harm counts observations with a longer wait. The two modes repeat each request. Eight original windows have 80,000 observations. Two additional windows have 20,000.

| Windows | Rule | Waited | Harm | Worst extra seconds |
|---|---|---:|---:|---:|
| A–H | Count only | 28.11% | 784 | 71.63 |
| A–H | Quarter budget | 30.85% | 599 | 67.28 |
| I–J | Count only | 5.50% | 229 | 40.31 |
| I–J | Quarter budget | 5.92% | 39 | 40.31 |

The quarter budget traded more queueing for fewer harmed observations at 16K. It failed to improve worst extra wait on the additional windows. At 32K on A–H it increased harm from 51 to 92 and worst extra wait from 16.55 to 18.44 seconds. I–J had no queueing at 32K or 64K. Keep the policy experimental. See [all settings](summary.csv) for cache savings, mean and tail regressions, and elapsed span.

I and J start at completion indices 32,754 and 51,581, respectively, 10% into the two source traces. They were added after initial implementation. All variants are reported. This is exploratory reuse of two services with fixed holding times. No measured GPU or engine latency.

## Reproduce

Run make check for aggregate comparisons. For full replay, first prepare the original traces and timing files as described in [parallel replay](../parallel/README.md). Use Python 3.12 with zstandard and the original compressed files in data/. Extraction uses exclusive creation for I and J. Run from the repository root in bash.

    make admission/run
    python3 adaptive/holdout.py
    ./admission/run --adaptive gap32/[A-D].jsonl cross/[E-H].jsonl > adaptive/results.csv
    ./admission/run adaptive/[IJ].jsonl > adaptive/holdout_baseline.csv
    ./admission/run --adaptive adaptive/[IJ].jsonl > adaptive/holdout.csv
    python3 adaptive/check.py

The checker matches the full FIFO record for every paired setting. Ordinary admission results for A–H come from the prior [count study](../admission/README.md). Tests cover a backfill blocking a large head request, a smaller compatible request and a zero-sized budget.
