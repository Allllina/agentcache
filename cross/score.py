import csv, re, struct, sys
from pathlib import Path
import numpy as np

root = Path("cross")
policies = ["lru", "sieve", "random_compute"]
rows = []
summary = []


def cost(n):
    return n * (864 + n)


for w, off in zip("ABCDEFGH", [180151, 278415, 65509, 131019] + [None] * 4):
    sizefile = root / f"{w}.sizes"
    if not sizefile.exists():
        sizes = []
        with open(f"data/{off}.bin", "rb") as f:
            for _ in range(5000):
                n = struct.unpack("<qqii", f.read(24))[-1]
                sizes.append(n)
                f.seek(n * 4, 1)
        np.savetxt(sizefile, sizes, fmt="%d")
    sizes = list(map(int, sizefile.read_text().split()))
    assert len(sizes) == 5000
    for k in (16, 32, 64):
        old = off and k == 32
        d = Path("gap32") / w if old else root / f"{w}_{k}"
        log = d.with_suffix(".log") if old else d / "out.log"
        records = [
            dict(x.split("=", 1) for x in line.split()[1:])
            for line in (log.read_text() if log.exists() else "").splitlines()
            if line.startswith("RESULT ")
        ]
        if len(records) < 3 and "partial" in sys.argv:
            continue
        info = dict(trace="FreeInference" if off else "Chutes", window=w, k=k)
        values = {}
        histories = {}
        warnings = []
        for rec in records:
            name = rec["algo"]
            if name not in policies:
                continue
            assert (
                int(rec["n_req_skipped"]) == 0
                and int(rec["n_req"]) == 5000
                and int(rec["n_blocks"]) == sum(sizes)
                and int(rec["cache_size"]) == k * 1024
            )
            per = []
            for i, (line, n) in enumerate(
                zip(
                    (d / f"holes_{w}_cache{k*1024}_{name}.txt")
                    .read_text()
                    .splitlines(),
                    sizes,
                    strict=True,
                )
            ):
                assert line.startswith(f"Request {i}:")
                holes = [
                    (int(a), int(b))
                    for a, b in re.findall(r"idx: (\d+), len: (\d+)", line)
                ]
                assert all(x + y <= n and y > 0 for x, y in holes)
                assert all(x + y <= z for (x, y), (z, _) in zip(holes, holes[1:]))
                m = sum(cost(x + y) - cost(x) for x, y in holes)
                hit = holes[0][0] if holes else n
                p = cost(n) - cost(hit)
                assert 0 <= m <= p <= cost(n)
                per.append(
                    [cost(n), m, p, n, sum(y for x, y in holes), n - hit, int(p > m)]
                )
            a = np.array(per)
            t = a.sum(0)
            for j, key in [(0, "compute_saving_ratio"), (3, "block_hit_ratio")]:
                assert abs(1 - t[j + 1] / t[j] - float(rec[key])) <= 5.1e-7
            v = a[1000:].sum(0)
            values[name] = v
            histories[name] = a[1000:]
            if int(rec["n_self_eviction"]):
                warnings.append(name)
            rows.append(
                dict(
                    **info,
                    policy=name,
                    all_pct=100 * (1 - v[1] / v[0]),
                    prefix_pct=100 * (1 - v[2] / v[0]),
                    block_all_pct=100 * (1 - v[4] / v[3]),
                    block_prefix_pct=100 * (1 - v[5] / v[3]),
                    gap_requests=v[6],
                    self_evictions=int(rec["n_self_eviction"]),
                )
            )
        assert set(values) == set(policies)

        def best(j):
            return min(policies, key=lambda p: values[p][j])

        x, y = best(1), best(2)
        delta = values[x][2] - values[y][2]

        def select(j):
            return min(policies, key=lambda policy: histories[policy][:2000, j].sum())

        def test(policy):
            return histories[policy][2000:, 2].sum()

        train_all, train_prefix = select(1), select(2)
        r = dict(
            flagged="|".join(warnings),
            train_all=train_all,
            train_prefix=train_prefix,
            test_all_cost=test(train_all),
            test_prefix_cost=test(train_prefix),
            test_lru_cost=test("lru"),
            test_uncached=histories["lru"][2000:, 0].sum(),
            chunks_favoring_prefix=int(
                (
                    (histories[x][:, 2] - histories[y][:, 2]).reshape(8, 500).sum(1) > 0
                ).sum()
            ),
            **info,
            all_winner=x,
            prefix_winner=y,
            extra_pct=100 * delta / values[y][2],
            loss_pp=100 * delta / values[y][0],
            block_all=best(4),
            block_prefix=best(5),
        )
        summary.append(r)
        print(
            w,
            k,
            x,
            y,
            round(r["extra_pct"], 2),
            round(r["loss_pp"], 3),
            best(4) != best(5),
        )
if "partial" not in sys.argv:
    assert len(rows) == 72 and len(summary) == 24
    for file, data in [("scores", rows), ("summary", summary)]:
        with (root / (file + ".csv")).open("w") as f:
            writer = csv.DictWriter(f, fieldnames=data[0].keys())
            writer.writeheader()
            writer.writerows(data)
