from pathlib import Path
import io, hashlib, struct, zstandard, numpy as np, json

p = Path("data/chutes.lcp.zst")
with p.open("rb") as f:
    assert (
        hashlib.file_digest(f, "sha256").hexdigest()
        == "da57f89c74db817c121d24d3d6e4bc415eb7dd54aa72548c6971a991bd99970b"
    )
with p.open("rb") as f, zstandard.ZstdDecompressor().stream_reader(f) as z:
    r = io.BufferedReader(z, 2**20)
    magic, v, s, n, blocks, unique, ns, nu, mx, first, last, sz = struct.unpack_from(
        "<12q", r.read(8192)
    )
    print(n, blocks, mx, sz, flush=True)
    assert magic == 0x6C63700000000001 and v == s == 1 and n == 515817 and sz == 16
    pos = 0
    for w, percent in zip("GHEF", [20, 40, 55, 85]):
        start = n * percent // 100
        sizes = []
        with open(f"cross/{w}.jsonl", "w") as out:
            while len(sizes) < 5000:
                a, e, c, pid, nxt, sid, user, b, inp, gen, t, typ = struct.unpack(
                    "<5q3I4i", r.read(68)
                )
                raw = r.read(b * 16)
                assert len(raw) == b * 16 and a <= e
                if pos >= start and 0 < b <= 16384:
                    sizes.append(b)
                    h = np.frombuffer(raw, "<u8")[::2].tolist()
                    print(json.dumps(dict(timestamp=e / 1e6, hash_ids=h)), file=out)
                pos += 1
        print(w, start, pos - start - 5000, max(sizes), sum(sizes), flush=True)
        np.savetxt(f"cross/{w}.sizes", sizes, fmt="%d")
