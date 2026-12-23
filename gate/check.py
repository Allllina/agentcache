"""Evaluate the frozen decision rule. The future control is diagnostic only."""

import csv
from pathlib import Path
from statistics import median

policies = ["fifo", "count4", "quarter", "age", "history", "future"]
with Path("gate/results.csv").open() as f:
    rows = list(csv.DictReader(f))
index = {}
for r in rows:
    key = tuple(r.pop(k) for k in ["window", "k", "visibility", "policy"])
    v = {k: int(x) for k, x in r.items()}
    assert 0 <= v["p95_us"] <= v["p99_us"] <= v["max_us"] <= v["span_us"]
    assert 0 <= v["p99_extra_us"] <= v["worst_extra_us"] <= v["max_us"]
    assert 0 <= v["queued"] <= 5000 and 0 <= v["helped"] <= 5000 - v["harmed"] <= 5000
    assert bool(v["harmed"]) == bool(v["worst_extra_us"])
    assert 0 <= v["passes"] <= 20000
    if key[-1] == "fifo":
        assert not (v["passes"] or v["helped"] or v["harmed"])
    index[key] = v
assert len(index) == len(rows) == 96
for mode in ["late", "early"]:
    keys = [(w, k, mode) for w in "KLMN" for k in ["16", "32"]]
    for key in keys:
        assert all(key + (p,) in index for p in policies)
    active = [key for key in keys if index[key + ("fifo",)]["queued"] >= 50]
    print(mode, "active", [(w, k) for w, k, _ in active])
    summary = {}
    for p in policies:
        pairs = [(index[key + ("fifo",)], index[key + (p,)]) for key in active]
        if not pairs:
            continue
        gains = [100 * (1 - r["sum_us"] / b["sum_us"]) for b, r in pairs]
        harms = sum(r["harmed"] for b, r in pairs)
        worst = max(r["worst_extra_us"] for b, r in pairs)
        longer = sum(r["span_us"] > b["span_us"] for b, r in pairs)
        summary[p] = (min(gains) > 0 and worst <= 1000000 and not longer, harms)
        print(
            p,
            "median gain %",
            round(median(gains), 3),
            "wins",
            sum(g > 0 for g in gains),
            "harmed",
            harms,
            "worst s",
            worst / 1e6,
            "longer",
            longer,
        )
    if mode == "late":
        decision = (
            bool(active)
            and summary["history"][0]
            and summary["history"][1] < summary["count4"][1]
        )
        print("advance" if decision else "do not advance")
