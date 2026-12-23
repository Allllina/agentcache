"""Recompute paired per-step differences in milliseconds from CPU traces."""

from pathlib import Path
from statistics import median
import json
import math
from check_model import REVISION


def metrics(r):
    steps = r["steps"]
    assert len(steps) == 16
    q = r["policy"] == "quarter"
    lengths = (321, 289, 65)
    starts = (0, 8, 1 if q else 8)
    sizes = (8, 8, r["tail"])
    last = 0
    for i, (start, end, ready, tokens) in enumerate(steps):
        assert last <= start < end < ready <= r["wall_ns"]
        last = ready
        assert tokens == sorted(
            n if i == a else 1
            for n, a, k in zip(lengths, starts, sizes)
            if a <= i < a + k
        )
    assert len(r["ttft_ms"]) == 3
    assert all(math.isfinite(t) and 0 < t <= r["wall_ns"] / 1e6 for t in r["ttft_ms"])
    durations = [(s[2] - s[0]) / 1e6 for s in steps]
    ttft = r["ttft_ms"][1]
    return dict(
        ttft=ttft,
        initial=durations[0],
        promotion=durations[1],
        decode=sum(durations[2:8]),
        admission=durations[8],
        residual=ttft - sum(durations[:9]),
        scheduler=sum(s[1] - s[0] for s in steps[:9]) / 1e6,
    )


def report(data):
    if not __debug__:
        raise RuntimeError("Assertions required")
    assert data["revision"] == REVISION and data["device"] == "cpu"
    assert data["engine"].split("+")[0] == "0.35.0" and data["dtype"] == "torch.float32"
    rows = data["runs"]
    assert len(rows) == 48
    deltas = {}
    for tail in [8, 1]:
        pairs = []
        for i in range(12):
            group = [r for r in rows if r["rep"] == i and r["tail"] == tail]
            assert len(group) == 2 and {r["policy"] for r in group} == {
                "native",
                "quarter",
            }
            rec = {r["policy"]: metrics(r) for r in group}
            pairs.append({k: rec["quarter"][k] - v for k, v in rec["native"].items()})
        deltas[tail] = pairs
        ordered = [r for r in rows if r["tail"] == tail]
        assert [r["rep"] for r in ordered] == [i // 2 for i in range(24)]
        assert sum(r["policy"] == "native" for r in ordered[::2]) == 6
        print("output", tail, "positive TTFT deltas", sum(p["ttft"] > 0 for p in pairs))
        for k in pairs[0]:
            print(k, round(median(p[k] for p in pairs), 3))

    for key in ("ttft", "decode"):
        effect = [a[key] - b[key] for a, b in zip(deltas[8], deltas[1], strict=True)]
        print(
            "8 vs 1",
            key,
            round(median(effect), 3),
            "positive",
            sum(x > 0 for x in effect),
        )


if __name__ == "__main__":
    evidence = Path(__file__).with_name("evidence")
    first, second = [
        json.loads((evidence / name).read_text())
        for name in ("steps.json", "steps2.json")
    ]
    if first["runs"] == second["runs"]:
        raise ValueError("Duplicate traces")
    for i, data in enumerate([first, second], 1):
        print("Step session", i)
        report(data)
