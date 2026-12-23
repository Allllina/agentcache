"""Independent unweighted check. Only positions and run lengths enter the two scores."""

import re, struct, csv
from pathlib import Path

root = Path("gap32")
with (root / "uniform.csv").open("w") as out:
    writer = csv.writer(out)
    writer.writerow(
        [
            "window",
            "policy",
            "block_hit_pct",
            "continuous_block_hit_pct",
            "gap_requests",
            "top10_gap_share_pct",
        ]
    )
    for w, off in zip("ABCD", [180151, 278415, 65509, 131019]):
        sizes = []
        with open(f"data/{off}.bin", "rb") as f:
            for i in range(5000):
                n = struct.unpack("<qqii", f.read(24))[-1]
                sizes.append(n)
                f.seek(n * 4, 1)
        for p in ["lru", "sieve", "random_compute", "s3fifo"]:
            path = root / w / f"holes_{w}_cache32768_{p}.txt"
            gains = []
            pref = []
            for line, n in zip(
                path.read_text().splitlines()[1000:], sizes[1000:], strict=True
            ):
                parts = list(map(int, re.findall(r"\d+", line)))[1:]
                gains.append(n - sum(parts[1::2]))
                pref.append(parts[0] if parts else n)
            total = sum(sizes[1000:])
            gaps = sorted([a - b for a, b in zip(gains, pref) if a > b], reverse=True)
            writer.writerow(
                [
                    w,
                    p,
                    round(100 * sum(gains) / total, 3),
                    round(100 * sum(pref) / total, 3),
                    len(gaps),
                    round(100 * sum(gaps[:10]) / sum(gaps), 2) if gaps else 0,
                ]
            )
