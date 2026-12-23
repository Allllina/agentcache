"""Verify the minimal local checkpoint used for the SmolLM2 experiment."""

import hashlib
from pathlib import Path
import sys

REVISION = "93efa2f097d58c2a74874c7e644dbc9b0cee75a2"
FILES = {
    "config.json": "1d556eab73b69c7f11f64c557a2f9c6f440bd4c6b89bb2584a6b498c92603843",
    "generation_config.json": "2056c988e990b0d13670f63f2f3b87b3b6d07edaf7a3416998ba27dab2d8a059",
    "model.safetensors": "80521b40281d6ce74e35c9282c22539e75aa0ac8578892b2a59955ef78d55da1",
}


def check(directory):
    if {p.name for p in directory.iterdir()} != set(FILES):
        raise ValueError("Expected only " + ", ".join(FILES))
    for name, digest in FILES.items():
        with (directory / name).open("rb") as f:
            if hashlib.file_digest(f, "sha256").hexdigest() != digest:
                raise ValueError(f"Checkpoint mismatch for {name}")


if __name__ == "__main__":
    check(Path(sys.argv[1]))
    print("Verified HuggingFaceTB/SmolLM2-135M", REVISION)
