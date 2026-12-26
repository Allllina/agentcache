"""Verify archived A10 evidence and print median paired TTFT changes and counts of slower requests."""

from pathlib import Path
import csv, json
from statistics import median
from datetime import datetime

from check_model import REVISION
from check_pair import compare
from check_bundle import validate

if not __debug__:
    raise RuntimeError("Assertions required")
p = Path(__file__).resolve().parent / "evidence" / "a10"
records = []
summary = json.loads((p / "summary.json").read_text())
assert summary["revision"] == REVISION
samples = summary["samples"]
assert len(samples) == 4
assert all(s["name"] == "NVIDIA A10" for s in samples)
assert all(
    len({s[k] for s in samples}) == 1
    for k in ("driver_version", "memory.total", "name")
)
ts = [datetime.fromisoformat(s["utc"]) for s in samples]
assert ts == sorted(ts)
for i in [1, 2]:
    d = json.loads((p / f"gpu-{i}.json").read_text())
    records.append(d)
    assert d["gpu"] == samples[0]["name"]
    assert d["order_seed"] == 61
    assert [(r["rep"], r["case"], r["variant"]) for r in d["runs"]] == [
        (r["rep"], r["case"], r["variant"]) for r in records[0]["runs"]
    ]
    with (p / f"gpu-{i}.csv").open() as f:
        assert list(csv.DictReader(f)) == [
            {k: str(v) for k, v in row.items()} for row in validate(d)
        ]
    print(i, d["gpu"], d["dtype"], d["engine"], d["torch"])
    for case in ("fits", "protect_head", "room", "over_budget"):

        def series(pol):
            return [r for r in d["runs"] if r["case"] == case and r["variant"] == pol]

        for policy in ("count4", "quarter"):
            x = series(policy)
            y = series("native")
            deltas = [
                [a["ttft_ms"][j] - b["ttft_ms"][j] for a, b in zip(x, y, strict=True)]
                for j in (1, 2)
            ]
            print(
                case,
                policy,
                [(round(median(z), 3), sum(t > 0 for t in z)) for z in deltas],
            )
assert summary["throughput_reversals"] == [list(change) for change in compare(*records)]
