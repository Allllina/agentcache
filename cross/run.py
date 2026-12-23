from pathlib import Path
import subprocess, sys, concurrent.futures as cf


def single(pair):
    w, k = pair
    name = f"{w}_{k}"
    d = Path("cross") / name
    d.mkdir(exist_ok=True)
    source = Path("gap32" if w in "ABCD" else "cross") / f"{w}.jsonl"
    with open(d / "out.log", "w") as f:
        subprocess.run(
            [
                "tools/build/bin/prefixsim",
                "--trace",
                str(source),
                "--cache-size",
                str(k) + "k",
                "--algo",
                "lru,sieve,random_compute",
                "--cost-model",
                "qwen3coder30b_blksz_16",
                "--dump-holes",
                str(d),
            ],
            stdout=f,
            stderr=subprocess.STDOUT,
            check=True,
        )
    print(name, flush=True)


if __name__ == "__main__":
    with cf.ThreadPoolExecutor(max_workers=2) as pool:
        list(
            pool.map(
                single,
                [
                    (w, k)
                    for w in sys.argv[1]
                    for k in (16, 64, 32)
                    if k != 32 or w not in "ABCD"
                ],
            )
        )
