"""Regression for one fixed synthetic scheduling fixture, not a general bound."""

import json
from pathlib import Path


def verify_duration(data):
    assert data["prompts"] == [321, 449, 65]
    rows = data["rows"]
    index = {(r["tail"], r["policy"]): r for r in rows}
    assert len(rows) == len(index) == 24
    for n in [1, 4, 7, 8, 12, 16, 24, 32]:
        for policy in ["native", "quarter", "count4"]:
            row = index[n, policy]
            starts = [0, max(8, 1 + n), 1] if policy == "count4" else [0, 8, 16]
            assert row["starts"] == starts
            assert row["steps"] == max(starts[1] + 8, starts[2] + n)


if __name__ == "__main__":
    verify_duration(
        json.loads(
            Path(__file__).with_name("evidence").joinpath("duration.json").read_text()
        )
    )
    print("24 duration cases verified")
