"""Validate time and capacity accounting for the selected case."""

import csv, json
from pathlib import Path


def records(path):
    with open(path) as f:
        return list(csv.DictReader(f))


prior = {
    (r["window"], r["k"], r["visibility"], r["policy"]): r
    for r in records("gate/results.csv")
}
rows = records("mechanism/results.csv")
assert len(rows) == 147
checked = 0
for r in rows:
    if r["copies"] == "legacy" and r["policy"] != "freeze":
        old = prior[r["window"], r["k"], r["visibility"], r["policy"]]
        for a, b in [
            ("queued", "queued"),
            ("sum_us", "sum_us"),
            ("harmed", "delayed"),
            ("worst_extra_us", "max_extra_us"),
            ("span_us", "span_us"),
        ]:
            assert old[a] == r[b]
        checked += 1
assert checked == 48
with open("mechanism/events.csv") as f:
    events = list(csv.reader(f))


def select(kind, mode, policy):
    return [list(map(int, r[4:])) for r in events if r[:4] == [kind, mode, policy, "0"]]


for mode in ["legacy", "newest", "oldest"]:
    base = select("pin", mode, "fifo")
    for policy in ["fifo", "future", "freeze", "count4"]:
        pins = select("pin", mode, policy)
        assert len(base) == len(pins) == 4
        assert [p[:2] + p[3:] for p in pins] == [p[:2] + p[3:] for p in base]
        shared = sum(n - exclusive for _, n, exclusive, _, _ in pins) // 2
        heads = select("head", mode, policy)
        assert shared == (4478 if policy == "fifo" else 0)
        assert sum(p[1] for p in pins) - shared + heads[0][1] == 32768
        assert heads[0][0] == 0 and heads[-1][4] == 1
        assert heads[-1][0] == (0 if policy == "fifo" else 63557677)
        for at, free, hits, active, accepted, distinct_at_arrival in heads:
            assert accepted == int(free + active >= 10083)
            assert 0 <= active <= hits and distinct_at_arrival == 15396

pool = json.loads(Path("mechanism/pool.json").read_text())
assert len(pool["runs"]) == 4
for r in pool["runs"]:
    want = 0 if r["evict"] and not r["immediate"] else 2
    assert r["shared"] == r["free"] == want
print("48 prior results, 12 case paths and 4 recorded vLLM pool trials checked")
