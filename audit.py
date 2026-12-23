"""Audit FreeInference LCP v1, without expanding 10 GB to disk."""

import hashlib, struct, json
from pathlib import Path
import zstandard
from collections import defaultdict, Counter

p = Path("data/freeinference.lcp.zst")
assert (
    hashlib.sha256(p.read_bytes()).hexdigest()
    == "39f75bbba1ce912546517802719ef7742d0db7fa53dcbc66681bba090aa5d1f7"
)
groups = defaultdict(list)
req = struct.Struct("<5q3I4i")
with p.open("rb") as f, zstandard.ZstdDecompressor().stream_reader(f) as z:
    import io

    r = io.BufferedReader(z, buffer_size=2**20)
    h = r.read(8192)
    (
        magic,
        version,
        stat,
        n,
        blocks,
        unique,
        sessions,
        users,
        mx,
        first,
        last,
        size,
        types,
    ) = struct.unpack_from("<13q", h)
    assert (
        magic == 0x6C63700000000001
        and version == stat == 1
        and struct.unpack_from("<q", h, 8184)[0] == magic
    )
    total = 0
    prev = first
    for i in range(n):
        start, end, chat, parent, nxt, sid, user, b, inp, out, turn, typ = req.unpack(
            r.read(req.size)
        )
        assert (
            start <= end and end >= prev and b <= mx and len(r.read(b * 16)) == b * 16
        )
        prev = end
        total += b
        groups[sid].append((start, end, chat, parent, turn))
    assert prev == last and not r.read(1) and total == blocks
a = Counter(
    requests=n,
    blocks=blocks,
    unique_blocks_header=unique,
    session_count=len(groups),
    header_sessions=sessions,
    block_tokens=size,
)
for sid, rows in groups.items():
    rows.sort()
    a["missing_session"] += len(rows) if not sid else 0
    a["parent_populated"] += sum(x[3] != -1 for x in rows)
    a["chat_populated"] += sum(x[2] != -1 for x in rows)
    a["missing_turn"] += sum(x[4] < 0 for x in rows)
    if len(rows) < 2:
        a["singletons"] += 1
        continue
    peak = rows[0][1]
    bad = False
    for x, y in zip(rows, rows[1:]):
        a["adjacent"] += 1
        if y[0] < peak:
            bad = True
            a["overlap"] += 1
        if y[4] == x[4] and y[4] >= 0 and y[0] >= peak:
            a["same_turn_nonoverlap"] += 1
        if y[3] >= 0 and y[3] == x[2]:
            a["prev_parent_match"] += 1
        peak = max(peak, y[1])
    if (
        not bad
        and sid
        and all(y[3] >= 0 and y[3] == x[2] for x, y in zip(rows, rows[1:]))
    ):
        a["strict_sessions"] += 1
        a["strict_requests"] += len(rows)
        a["strict_edges"] += len(rows) - 1
        a["strict_long_gap"] += sum(
            y[0] - x[1] > 60000000 for x, y in zip(rows, rows[1:])
        )
        a["strict_turn_changes"] += sum(y[4] != x[4] for x, y in zip(rows, rows[1:]))
    if not bad and sid:
        a["serial_sessions"] += 1
        a["serial_requests"] += len(rows)
print(json.dumps(a, indent=2))
