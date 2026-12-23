import csv
from statistics import median


def read(path):
    with open(path) as f:
        return list(csv.DictReader(f))


old = {
    (r["window"], r["k"], r["policy"]): r
    for r in read("live/results.csv")
    if r["lookup"] == "prefix" and r["release"] == "reverse"
}
raw = read("parallel/results.csv")
data = {(r["window"], r["k"], r["policy"], r["mode"]): r for r in raw}
assert len(data) == len(raw) == 192 and len(old) == 48
for (w, k, p, m), r in data.items():
    assert int(r["total"]) == int(old[w, k, p]["total"]) >= int(r["prefix"]) >= 0
    assert int(r["peak_pinned"]) <= int(k) * 1024
    if m == "completion":
        assert r["prefix"] == old[w, k, p]["prefix_saved"]
print("48/48 matched prior completion-ordered serial scores")


def score(r):
    return 100 * int(r["prefix"]) / int(r["total"])


def gap(w, k, m):
    return score(data[w, k, "second_chance", m]) - score(data[w, k, "lru", m])


out = []
for subset in ["ABCD", "EFGH", "ABCDEFGH"]:
    for mode in ["completion", "arrival", "early", "late"]:
        pairs = [(w, k) for w in subset for k in ("16", "32", "64")]
        diffs = [gap(w, k, mode) for w, k in pairs]
        changes = sum(gap(w, k, "arrival") * gap(w, k, mode) < 0 for w, k in pairs)
        holes = sum(
            any(
                int(data[w, k, p, mode]["hole_blocks"]) > 0
                for p in ("lru", "second_chance")
            )
            for w, k in pairs
        )
        wait = sum(int(data[w, k, "lru", mode]["waited"]) for w, k in pairs)
        row = dict(
            windows=subset,
            mode=mode,
            n=len(diffs),
            wins=sum(x > 0 for x in diffs),
            ties=diffs.count(0),
            median_pp=round(median(diffs), 5),
            flips_vs_arrival=changes,
            hole_cases=holes,
            lru_wait_pct=round(wait / (50 * len(pairs)), 3),
        )
        print(*row.values())
        out.append(row)
with open("parallel/summary.csv", "w") as f:
    writer = csv.DictWriter(f, fieldnames=out[0].keys())
    writer.writeheader()
    writer.writerows(out)
for k in ["16", "32", "64"]:
    for m in ["early", "late"]:
        print(
            k,
            m,
            "lru delay %",
            sum(int(data[w, k, "lru", m]["waited"]) for w in "ABCDEFGH") / 400,
            "median change vs arrival pp",
            round(
                median(
                    score(data[w, k, "lru", m]) - score(data[w, k, "lru", "arrival"])
                    for w in "ABCDEFGH"
                ),
                3,
            ),
        )
