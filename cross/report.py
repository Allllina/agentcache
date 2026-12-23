"""Descriptive paired contrasts only. Capacities repeat the same requests."""

import csv, statistics
from pathlib import Path

rows = list(csv.DictReader(Path("cross/summary.csv").open()))
assert len(rows) == 24
for name in ["FreeInference", "Chutes"]:
    for cap in ["16", "32", "64", "all", "clean"]:
        sub = [
            r
            for r in rows
            if r["trace"] == name
            and (cap == "all" or cap == r["k"] or (cap == "clean" and not r["flagged"]))
        ]
        flips = [r for r in sub if r["all_winner"] != r["prefix_winner"]]
        print(
            name,
            cap,
            "n",
            len(sub),
            "flips",
            len(flips),
            "block flips",
            sum(r["block_all"] != r["block_prefix"] for r in sub),
            "median loss pp",
            round(statistics.median(float(r["loss_pp"]) for r in sub), 3),
        )
        for b in ["all", "lru"]:
            delta = [
                int(r["test_" + b + "_cost"]) - int(r["test_prefix_cost"]) for r in sub
            ]
            print(
                " vs",
                b,
                "win/tie/loss",
                sum(d > 0 for d in delta),
                delta.count(0),
                sum(d < 0 for d in delta),
                "pooled reduction %",
                round(
                    100 * sum(delta) / sum(int(r["test_" + b + "_cost"]) for r in sub),
                    3,
                ),
            )
