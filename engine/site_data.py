"""Build the small, offline browser dataset from the measured batches."""

import json
import sys
from pathlib import Path

from check_bundle import validate

root = Path(__file__).resolve().parents[1]
data = {}
for stem in ["a10/gpu-1", "a10/gpu-2", "smol-cpu"]:
    session = json.loads((root / "engine/evidence" / (stem + ".json")).read_text())
    cases = {}
    for entry in validate(session):
        case = entry["case"]
        policy = entry["policy"]
        runs = {
            r["rep"]: r
            for r in session["runs"]
            if r["case"] == case and r["variant"] == policy
        }
        cases.setdefault(case, {})[policy] = {
            "tps": entry["tokens_per_s"],
            "change": entry["tps_delta_pct"],
            "ms": [entry["second_ms"], entry["third_ms"]],
            "pairs": [runs[i]["ttft_ms"][1:] for i in range(12)],
            "starts": runs[0]["starts"][1:],
        }
    data[stem] = cases
output = root / "docs" / "data.js"
content = "const evidence = " + json.dumps(data, indent=2) + ";\n"
if "--check" in sys.argv:
    if output.read_text() != content:
        raise SystemExit("Rebuild with python engine/site_data.py")
else:
    output.write_text(content)
