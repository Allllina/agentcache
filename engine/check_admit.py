"""Check the admission contract independently of a vLLM installation."""

from pathlib import Path
import json


def verify(record):
    assert record["version"].split("+")[0] == "0.35.0"
    runs = record["runs"]
    assert len(runs) == 12
    index = {(r["case"], r["variant"]): r for r in runs}
    expected = {
        "fits": ([0, 8, 8], [0, 8, 1], [0, 8, 1]),
        "protect_head": ([0, 8, 16], [0, 25, 1], [0, 8, 16]),
        "room": ([0, 0, 0], [0, 0, 0], [0, 0, 0]),
        "over_budget": ([0, 8, 8], [0, 8, 1], [0, 8, 8]),
    }
    for case, starts in expected.items():
        native = index[case, "native"]
        for variant, want in zip(("native", "count4", "quarter"), starts, strict=True):
            r = index[case, variant]
            assert (
                r["lengths"] == native["lengths"] and r["outputs"] == native["outputs"]
            )
            assert r["starts"] == want, (case, variant, r["starts"], want)
            assert r["steps"] == max(
                a + b for a, b in zip(want, r["outputs"], strict=True)
            )


if __name__ == "__main__":
    verify(
        json.loads(
            Path(__file__).with_name("evidence").joinpath("admit.json").read_text()
        )
    )
    print("12 admission records checked")
