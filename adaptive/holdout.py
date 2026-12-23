"""Extract two additional windows at 10% of each trace by completion index."""

from pathlib import Path
import io, json, struct, hashlib, zstandard

Path("adaptive").mkdir(exist_ok=True)
Path("parallel").mkdir(exist_ok=True)
for window, name, digest in [
    (
        "I",
        "freeinference",
        "39f75bbba1ce912546517802719ef7742d0db7fa53dcbc66681bba090aa5d1f7",
    ),
    ("J", "chutes", "da57f89c74db817c121d24d3d6e4bc415eb7dd54aa72548c6971a991bd99970b"),
]:
    p = Path("data", name + ".lcp.zst")
    with p.open("rb") as f:
        assert hashlib.file_digest(f, "sha256").hexdigest() == digest
    with p.open("rb") as f, zstandard.ZstdDecompressor().stream_reader(f) as z, open(
        f"parallel/{window}.time", "x"
    ) as times, open(f"adaptive/{window}.jsonl", "x") as out:
        r = io.BufferedReader(z, 2**20)
        start = struct.unpack_from("<q", r.read(8192), 24)[0] // 10
        for pos in range(start + 5000):
            a, e, _, _, _, _, _, n, *_ = struct.unpack("<5q3I4i", r.read(68))
            raw = r.read(n * 16)
            assert len(raw) == n * 16
            if pos < start:
                continue
            ids = [x for x, _ in struct.iter_unpack("<QQ", raw)]
            assert 0 < n <= 16384 and a <= e and max(ids) < 2**32
            print(a, e, n, file=times)
            print(json.dumps(dict(timestamp=e / 1e6, hash_ids=ids)), file=out)
        print(window, start, flush=True)
