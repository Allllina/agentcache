"""Validate the paired experiment and print a reproducible CSV."""

from collections import Counter
from itertools import permutations
import csv, json, math, sys
from pathlib import Path
from statistics import median
from check_admit import verify


def summarize(data):
    if not __debug__:
        raise RuntimeError("Timing validation requires assertions enabled")
    runs = data["runs"]
    assert len(runs) == 144 and data["device"] in {"cpu", "cuda"}
    policies = ("native", "count4", "quarter")
    cases = ("fits", "protect_head", "room", "over_budget")
    for i in range(12):
        group = [r for r in runs if r["rep"] == i]
        verify(dict(version=data["engine"], runs=group))
    for r in runs:
        assert len(r["ttft_ms"]) == 3 and all(
            0 < t <= r["wall_ms"] for t in r["ttft_ms"]
        )
        assert math.isclose(r["output_tps"] * r["wall_ms"], 1000 * sum(r["outputs"]))
    for case in cases:
        rows = [r for r in runs if r["case"] == case]
        orders = Counter(
            tuple(r["variant"] for r in rows if r["rep"] == i) for i in range(12)
        )
        assert orders == Counter({p: 2 for p in permutations(policies)})
        index = {(r["rep"], r["variant"]): r for r in rows}
        for policy in policies:
            x = [index[i, policy] for i in range(12)]
            baseline = [index[i, "native"] for i in range(12)]
            yield dict(
                case=case,
                policy=policy,
                second_ms=round(median(r["ttft_ms"][1] for r in x), 3),
                third_ms=round(median(r["ttft_ms"][2] for r in x), 3),
                wall_ms=round(median(r["wall_ms"] for r in x), 3),
                tokens_per_s=round(median(r["output_tps"] for r in x), 2),
                third_faster=sum(
                    a["ttft_ms"][2] < b["ttft_ms"][2] for a, b in zip(x, baseline)
                ),
                tps_delta_pct=round(
                    median(
                        100 * (a["output_tps"] / b["output_tps"] - 1)
                        for a, b in zip(x, baseline)
                    ),
                    2,
                ),
            )


if __name__ == "__main__":
    rows = list(summarize(json.loads(Path(sys.argv[1]).read_text())))
    out = csv.DictWriter(sys.stdout, fieldnames=rows[0], lineterminator="\n")
    out.writeheader()
    out.writerows(rows)
