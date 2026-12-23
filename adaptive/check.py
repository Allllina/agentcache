"""Compare count-only and reserved backfills on identical observations."""

import csv
from statistics import median
from pathlib import Path


def read(path, field):
    with Path(path).open() as f:
        rows = list(csv.DictReader(f))
    result = {}
    for r in rows:
        key = (r.pop("window"), int(r.pop("k")), r.pop("mode"), int(r.pop(field)))
        assert key not in result
        result[key] = {k: float(v) if k == "mean_us" else int(v) for k, v in r.items()}
    return result


summary = []
for split, letters, source, target in [
    ("original", "ABCDEFGH", "admission/results", "adaptive/results"),
    ("additional", "IJ", "adaptive/holdout_baseline", "adaptive/holdout"),
]:
    old = read(source + ".csv", "limit")
    new = read(target + ".csv", "divisor")
    assert len(old) == len(new) == len(letters) * 24
    for k in [16, 32, 64]:
        keys = [(w, k, m) for w in letters for m in ["early", "late"]]
        fifo = [old[key + (0,)] for key in keys]
        assert fifo == [new[key + (0,)] for key in keys]
        for policy, table, setting in [
            ("FIFO", old, 0),
            ("count4", old, 4),
            ("reserve", new, 1),
            ("quarter", new, 4),
            ("sixteenth", new, 16),
        ]:
            rows = [table[key + (setting,)] for key in keys]
            for f, r in zip(fifo, rows):
                assert 0 <= r["max_passed"] <= 4
                assert 0 <= r["helped"] <= 5000 - r["harmed"] <= 5000
                assert 0 <= r["prefix"] <= r["total"] == f["total"]
                assert 0 <= r["p95_us"] <= r["p99_us"] <= r["max_us"]
                assert (r["harmed"] > 0) == (r["worst_extra_us"] > 0)

            def total(field):
                return sum(r[field] for r in rows)

            def worse(field):
                return sum(r[field] > f[field] for f, r in zip(fifo, rows))

            summary.append(
                dict(
                    split=split,
                    k=k,
                    policy=policy,
                    observations=len(rows) * 5000,
                    wait_pct=round(total("waited") / (50 * len(rows)), 4),
                    helped=total("helped"),
                    harmed=total("harmed"),
                    worst_extra_s=max(r["worst_extra_us"] for r in rows) / 1e6,
                    mean_worse=worse("mean_us"),
                    p99_worse=worse("p99_us"),
                    span_worse=worse("span_us"),
                    median_cache_gain_pp=round(
                        median(
                            100 * (r["prefix"] - f["prefix"]) / r["total"]
                            for f, r in zip(fifo, rows)
                        ),
                        5,
                    ),
                )
            )
    print(split, len(letters) * 6, "matched FIFO controls")
with open("adaptive/summary.csv", "w") as f:
    writer = csv.DictWriter(f, fieldnames=summary[0].keys(), lineterminator="\n")
    writer.writeheader()
    writer.writerows(summary)
