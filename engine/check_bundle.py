"""Validate checked-in measurements without loading an inference engine."""

from pathlib import Path
import csv
import json
import math
from summarize_timing import summarize

EVIDENCE = Path(__file__).parent / "evidence"
CASES = {
    "fits": ([321, 289, 65], [8, 8, 8]),
    "protect_head": ([321, 449, 65], [8, 8, 24]),
    "room": ([129, 97, 65], [8, 8, 8]),
    "over_budget": ([321, 289, 129], [8, 8, 8]),
}


def validate(data):
    if not __debug__:
        raise RuntimeError("Validation requires assertions enabled")
    if data["device"] == "cuda":
        assert data.get("gpu") and data.get("weights") == "safetensors"
    else:
        assert data["device"] == "cpu" and data["gpu"] is None
    observed = [(r["rep"], r["case"], r["variant"]) for r in data["runs"]]
    expected = {
        (i, c, p)
        for i in range(12)
        for c in CASES
        for p in ("native", "count4", "quarter")
    }
    assert (
        len(observed) == len(expected) and set(observed) == expected
    ), "missing or duplicate batch"
    for r in data["runs"]:
        assert (r["lengths"], r["outputs"]) == CASES[r["case"]]
        assert len(r["ttft_ms"]) == 3
        assert all(
            math.isfinite(t) and t > 0
            for t in [*r["ttft_ms"], r["wall_ms"], r["output_tps"]]
        )
    return list(summarize(data))


def read(name):
    return json.loads((EVIDENCE / name).read_text())


def check_snapshot(stem):
    data = read(stem + ".json")
    assert data["device"] == "cpu"
    if stem.startswith("smol-"):
        assert data["model"] == "SmolLM2-135M" and data["weights"] == "safetensors"
        assert data["dtype"] == "torch.float32"
        assert (data["block_size"], data["pool_slots"]) == (32, 17)
    else:
        assert data["model"] == "dummy-llama-2-layer"
    expected = [{k: str(v) for k, v in r.items()} for r in validate(data)]
    with (EVIDENCE / (stem + ".csv")).open() as f:
        assert list(csv.DictReader(f)) == expected, stem
    print(stem, len(data["runs"]), "timed batches validated")


def main():
    if not __debug__:
        raise RuntimeError("Validation requires assertions enabled")
    check_snapshot("timing-cpu")
    check_snapshot("timing-cpu2")
    check_snapshot("smol-cpu")
    compare = read("compare.json")["runs"]
    assert [r["capacity_blocks"] for r in compare] == [16, 32, 64, 128]
    assert all(
        r["mismatches"] == 0 and r["requests"] == 2000 and r["hit_blocks"] > 0
        for r in compare
    )
    smoke = read("smoke.json")
    assert smoke["observed"] == smoke["expected"] == [0, 128, 64, 0, 0]
    pool = read("pool.json")
    assert all(
        pool[k] is True
        for k in ["shared_pin", "tail_evicted", "group_isolation", "reset"]
    )
    print("Cache differential and smoke evidence verified")


if __name__ == "__main__":
    main()
