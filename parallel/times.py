import struct, io, zstandard
from pathlib import Path

for name, letters, starts in [
    ("freeinference", "CDAB", [65509, 131019, 180151, 278415]),
    ("chutes", "GHEF", [103163, 206326, 283699, 438444]),
]:
    with open(
        "data/" + name + ".lcp.zst", "rb"
    ) as f, zstandard.ZstdDecompressor().stream_reader(f) as stream:
        r = io.BufferedReader(stream, 2**20)
        r.read(8192)
        pos = 0
        for w, start in zip(letters, starts):
            rows = []
            while pos < start + 5000:
                a, e, _, _, _, _, _, n, *rest = struct.unpack("<5q3I4i", r.read(68))
                assert len(r.read(n * 16)) == n * 16 and e >= a
                if pos >= start:
                    rows.append((a, e, n))
                pos += 1
            assert [n for a, e, n in rows] == list(
                map(int, Path("cross/" + w + ".sizes").read_text().split())
            )
            print(
                w,
                len(set(a for a, e, n in rows)),
                sum(a == e for a, e, n in rows),
                max(e - a for a, e, n in rows),
                flush=True,
            )
            with open("parallel/" + w + ".time", "w") as o:
                for row in rows:
                    print(*row, file=o)
