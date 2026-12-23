from pathlib import Path
import re, csv, sys, struct
import numpy as np

base = Path("gap32")


def cost(n):
    return n * (864 + n)


rows = []
for w, offset in zip("ABCD", [180151, 278415, 65509, 131019]):
    if len(sys.argv) > 1 and w not in sys.argv[1]:
        continue
    sizes = []
    with open("data/%d.bin" % offset, "rb") as f:
        for i in range(5000):
            n = struct.unpack("<qqii", f.read(24))[-1]
            sizes.append(n)
            f.seek(n * 4, 1)
    log = base / (w + ".log")
    print(w, sum(sizes), max(sizes))
    results = [
        dict(x.split("=", 1) for x in line.split()[1:])
        for line in log.read_text().splitlines()
        if line.startswith("RESULT ")
    ]
    assert len(results) == 4
    values = {}
    for record in results:
        name = record["algo"]
        assert int(record["n_req_skipped"]) == 0 and int(record["n_blocks"]) == sum(
            sizes
        )
        path = base / w / f"holes_{w}_cache32768_{name}.txt"
        misses = 0
        per = []
        for i, (line, n) in enumerate(
            zip(path.read_text().splitlines(), sizes, strict=True)
        ):
            assert line.startswith(f"Request {i}:")
            holes = [
                (int(a), int(b)) for a, b in re.findall(r"idx: (\d+), len: (\d+)", line)
            ]
            assert all(x + l <= n for x, l in holes)
            misses += sum(l for _, l in holes)
            m = sum(cost(x + l) - cost(x) for x, l in holes)
            prefix = cost(n) - cost(holes[0][0]) if holes else 0
            assert 0 <= m <= prefix <= cost(n)
            per.append((cost(n), m, prefix, int(m < prefix)))
        a = np.array(per)
        assert (
            abs(1 - misses / sum(sizes) - float(record["block_hit_ratio"]))
            <= 0.00000051
        )
        assert (
            abs(
                1
                - a[:, 1].sum() / a[:, 0].sum()
                - float(record["compute_saving_ratio"])
            )
            <= 0.00000051
        )
        v = a[1000:]
        values[name] = v
        total, m, p, gap = v.sum(axis=0)
        row = dict(
            window=w,
            policy=name,
            all_resident_pct=round(100 * (1 - m / total), 4),
            contiguous_pct=round(100 * (1 - p / total), 4),
            gap_requests=gap,
            full_self_eviction=record["n_self_eviction"],
        )
        rows.append(row)
        print(*row.values())
    for eligible in [list(values), [k for k in values if k != "s3fifo"]]:

        def best(j):
            return min(eligible, key=lambda k: values[k][:, j].sum())

        x, y = best(1), best(2)
        print(
            "winner",
            len(eligible),
            x,
            y,
            100 * (values[x][:, 2].sum() / values[y][:, 2].sum() - 1),
        )
        if x != y:
            z = values[x][:, 2] - values[y][:, 2]
            print("positive chunks out of 8", sum(z.reshape(8, -1).sum(1) > 0))
if len(rows) == 16:
    with open(base / "scores.csv", "w") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)
