"""Extract two chronological windows after checking chains across the entire trace."""

from collections import defaultdict
from pathlib import Path
import struct, io, zstandard

groups = defaultdict(list)
req = struct.Struct("<5q3I4i")
# Windows begin at 55% and 85% by completion index. First 1,000 requests warm up.
windows = [180151, 278415]
with (
    open("data/freeinference.lcp.zst", "rb") as f,
    zstandard.ZstdDecompressor().stream_reader(f) as z,
):
    r = io.BufferedReader(z, 2**20)
    h = r.read(8192)
    n = struct.unpack_from("<q", h, 24)[0]
    assert n == 327548
    keep = {}
    for i in range(n):
        a, e, c, p, _, s, _, b, *_ = req.unpack(r.read(68))
        groups[s].append((a, e, c, p, i))
        block = r.read(b * 16)
        if any(j <= i < j + 5000 for j in windows):
            import numpy as np

            keep[i] = np.frombuffer(block, "<u8")[::2].astype("<u4").tobytes()
edges = {}
rows = {}
for sid, seq in groups.items():
    seq.sort()
    pairs = list(zip(seq, seq[1:]))
    if sid and all(y[0] >= x[1] and x[2] == y[3] and y[3] >= 0 for x, y in pairs):
        for x, y in pairs:
            edges[y[4]] = x[4]
    for x in seq:
        if x[4] in keep:
            rows[x[4]] = x[:2]
assert len(edges) == 79922
for j in windows:
    with open(f"data/{j}.bin", "wb") as f:
        for i in range(j, j + 5000):
            a, e = rows[i]
            parent = edges.get(i, -1)
            f.write(
                struct.pack(
                    "<qqii", a, e, parent - j if parent >= j else -1, len(keep[i]) // 4
                )
            )
            f.write(keep[i])
