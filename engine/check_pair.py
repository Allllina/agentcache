"""Check two CUDA session files before interpreting their performance."""

from pathlib import Path
import json
import sys

from check_bundle import validate


def compare(first, second):
    reports = [validate(d) for d in (first, second)]
    for d in (first, second):
        assert d["device"] == "cuda" and d["model"] == "SmolLM2-135M"
        assert (d["pool_slots"], d["block_size"]) == (17, 32)
    for key in ("gpu", "dtype", "engine", "torch", "order_seed", "threads"):
        assert first[key] == second[key] and first[key] is not None, key
    assert first["runs"] != second["runs"], "duplicate session"
    for a, b in zip(*reports, strict=True):
        if a["policy"] == "native":
            continue
        if a["tps_delta_pct"] * b["tps_delta_pct"] < 0:
            yield a["case"], a["policy"], "tps_delta_pct"


if __name__ == "__main__":
    _, left, right = sys.argv
    for change in compare(*(json.loads(Path(p).read_text()) for p in (left, right))):
        print("Direction changed", *change)
    print("Two CUDA records passed structural checks")
