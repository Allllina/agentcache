import csv, statistics


def read(path):
    with open(path) as f:
        return list(csv.DictReader(f))


old = {
    (r["window"], r["k"]): r for r in read("cross/scores.csv") if r["policy"] == "lru"
}
raw = read("live/results.csv")
data = {(r["window"], r["k"], r["release"], r["policy"], r["lookup"]): r for r in raw}
assert len(data) == len(raw) == 192 and len(old) == 24
for (w, k), r in old.items():
    a = data[w, k, "reverse", "lru", "prefix"]
    assert (
        abs(float(r["prefix_pct"]) - 100 * int(a["prefix_saved"]) / int(a["total"]))
        < 1e-7
    ), (w, k, r, a)
print("Verified 24 reverse LRU scores")
for release in ["reverse", "forward"]:
    for p in ["lru", "second_chance"]:
        holes = changes = dup = 0
        for w, k in old:
            a, b = [data[w, k, release, p, m] for m in ("all", "prefix")]
            holes += int(a["hole_blocks"]) > 0
            dup += int(b["duplicate_writes"]) > 0
            changes += a["prefix_saved"] != b["prefix_saved"]
        print(release, p, "holes, changed scores, duplicates", holes, changes, dup)
    for subset in ["ABCD", "EFGH"]:
        differences = []
        fixed = live = 0
        for w, k in old:
            if w not in subset:
                continue

            def diff(mode, column):
                a, b = [data[w, k, release, p, mode] for p in ["lru", "second_chance"]]
                assert a["total"] == b["total"]
                return 100 * (int(b[column]) - int(a[column])) / int(a["total"])

            x = diff("all", "all_saved")
            y = diff("all", "prefix_saved")
            z = diff("prefix", "prefix_saved")
            fixed += x * y < 0
            live += x * z < 0
            differences.append(z)
        print(
            subset,
            "fixed flips, live flips, second-chance wins, median gain pp",
            fixed,
            live,
            sum(d > 0 for d in differences),
            round(statistics.median(differences), 4),
        )
