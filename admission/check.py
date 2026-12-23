"""Verify matched FIFO runs and summarize paired changes. No external packages."""

import csv
from pathlib import Path
from statistics import median


def read(file):
    with Path(file).open() as f:
        return list(csv.DictReader(f))


def key(row):
    return row["window"], int(row["k"]), row["mode"]


base = {
    key(r): r
    for r in read("parallel/results.csv")
    if r["policy"] == "lru" and r["mode"] in ("early", "late")
}
rows = read("admission/results.csv")
runs = {(key(r), int(r["limit"])): r for r in rows}
assert len(runs) == len(rows) == 192 and len(base) == 48
for (pair, limit), r in runs.items():
    prior = base[pair]
    assert 0 <= int(r["max_passed"]) <= limit
    assert int(r["total"]) == int(prior["total"]) >= int(r["prefix"]) >= 0
    assert 0 <= int(r["p95_us"]) <= int(r["p99_us"]) <= int(r["max_us"])
    assert 0 <= float(r["mean_us"]) <= int(r["max_us"])
    assert (int(r["waited"]) == 0) == (int(r["max_us"]) == 0)
    assert 0 <= int(r["helped"]) <= 5000 - int(r["harmed"]) <= 5000
    assert (int(r["harmed"]) > 0) == (int(r["worst_extra_us"]) > 0)
    if limit == 0:
        assert int(r["helped"]) == int(r["harmed"]) == 0
        assert all(r[c] == prior[c] for c in ["waited", "prefix", "total"]), pair
print("48/48 FIFO checks passed")
summary = []
for k in [16, 32, 64]:
    for limit in [0, 1, 4, 5000]:
        pairs = [(runs[pair, 0], runs[pair, limit]) for pair in base if pair[1] == k]
        assert len(pairs) == 16

        def count_changes(metric, sign):
            return sum(
                sign * (float(r[metric]) - float(b[metric])) > 0 for b, r in pairs
            )

        record = dict(
            k=k,
            limit=limit,
            wait_pct=round(sum(int(r["waited"]) for b, r in pairs) / 800, 3),
            mean_wins=count_changes("mean_us", -1),
            mean_losses=count_changes("mean_us", 1),
            p99_worse=count_changes("p99_us", 1),
            max_worse=count_changes("max_us", 1),
            span_worse=count_changes("span_us", 1),
            most_passed=max(int(r["max_passed"]) for b, r in pairs),
            helped=sum(int(r["helped"]) for b, r in pairs),
            harmed=sum(int(r["harmed"]) for b, r in pairs),
            worst_extra_seconds=max(int(r["worst_extra_us"]) for b, r in pairs) / 1e6,
            median_cache_delta_pp=round(
                median(
                    100 * (int(r["prefix"]) - int(b["prefix"])) / int(r["total"])
                    for b, r in pairs
                ),
                4,
            ),
        )
        summary.append(record)
        print(*record.values())
with open("admission/summary.csv", "w") as f:
    writer = csv.DictWriter(f, fieldnames=summary[0].keys())
    writer.writeheader()
    writer.writerows(summary)
