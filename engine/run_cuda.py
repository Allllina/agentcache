"""Run two fresh vLLM processes on one dedicated NVIDIA GPU."""

import argparse
import csv
from datetime import datetime, timezone
import json
from pathlib import Path
import subprocess
import sys

from check_bundle import validate
from check_model import check, REVISION
from check_pair import compare

HERE = Path(__file__).resolve().parent


def snapshot():
    fields = [
        "name",
        "driver_version",
        "utilization.gpu",
        "memory.used",
        "memory.total",
    ]
    try:
        raw = subprocess.check_output(
            [
                "nvidia-smi",
                "--query-gpu=" + ",".join(fields),
                "--format=csv,noheader,nounits",
            ],
            text=True,
        )
    except (FileNotFoundError, subprocess.CalledProcessError) as exc:
        raise RuntimeError("NVIDIA device query unavailable") from exc
    rows = list(csv.reader(raw.splitlines(), skipinitialspace=True))
    if len(rows) != 1:
        raise RuntimeError("Expose exactly one dedicated GPU to nvidia-smi")
    record = dict(zip(fields, rows[0], strict=True))
    record["utc"] = datetime.now(timezone.utc).isoformat()
    return record


def execute(model, out):
    if not __debug__:
        raise RuntimeError("Assertions must be enabled")
    if model.name != "SmolLM2-135M":
        raise ValueError("Expected the pinned SmolLM2-135M directory")
    check(model)
    if out.exists():
        raise FileExistsError(out)
    sessions = []
    samples = []
    for i in (1, 2):
        before = snapshot()
        if i == 1:
            out.mkdir()
        path = out / f"gpu-{i}.json"
        subprocess.run(
            [
                sys.executable,
                str(HERE / "timed.py"),
                "--device",
                "cuda",
                "--model",
                str(model),
                "--output",
                str(path),
            ],
            check=True,
        )
        samples.extend([before, snapshot()])
        data = json.loads(path.read_text())
        rows = validate(data)
        if data["device"] != "cuda" or data["model"] != model.name:
            raise ValueError("Unexpected device or model")
        with path.with_suffix(".csv").open("x", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
        sessions.append(data)
    for key in ("name", "driver_version", "memory.total"):
        if len({s[key] for s in samples}) != 1:
            raise ValueError("Device metadata changed: " + key)
    changes = list(compare(*sessions))
    check(model)
    with (out / "summary.json").open("x") as f:
        json.dump(
            dict(revision=REVISION, samples=samples, throughput_reversals=changes),
            f,
            indent=2,
            allow_nan=False,
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", type=Path)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    try:
        execute(args.model, args.out)
        print(
            "Validated 2 x 144 CUDA batches. Review both CSVs and device samples.",
            args.out,
        )
    except (RuntimeError, ValueError, OSError, subprocess.CalledProcessError) as exc:
        sys.exit(f"CUDA experiment incomplete: {exc}")
