"""Differential test for serial reverse-release LRU on full blocks."""

import json, random, subprocess
from pathlib import Path
from types import SimpleNamespace
import vllm
from vllm.v1.core.block_pool import BlockPool
from vllm.v1.core.single_type_kv_cache_manager import FullAttentionManager


def workload():
    rng = random.Random(23)
    history = []
    for i in range(2000):
        n = rng.randint(1, 16)
        parent = rng.choice(history[-32:]) if history else []
        shared = parent[: rng.randint(0, n)]
        history.append(shared + [rng.randrange(8) for _ in range(n - len(shared))])
    return history


def upstream(trace, cap):
    pool = BlockPool(num_gpu_blocks=cap + 1, enable_caching=True, hash_block_size=32)
    for row in trace:
        labels = [bytes(row[: i + 1]) for i in range(len(row))]
        (blocks,), hit_tokens = FullAttentionManager.find_longest_cache_hit(
            block_hashes=labels,
            max_length=len(row) * 32,
            kv_cache_group_ids=[0],
            block_pool=pool,
            block_size=32,
            manager_config=FullAttentionManager.config(),
            alignment_tokens=32,
        )
        assert hit_tokens == len(blocks) * 32
        n = len(blocks)
        pool.touch(blocks)
        blocks.extend(pool.get_new_blocks(len(row) - n))
        pool.cache_full_blocks(
            SimpleNamespace(block_hashes=labels), blocks, n, len(row), 32, 0
        )
        pool.free_blocks(reversed(blocks))
        assert pool.get_num_free_blocks() == cap
        yield n


def main():
    report = []
    trace = workload()
    for cap in (16, 32, 64, 128):
        result = subprocess.run(
            [str(Path(__file__).resolve().with_name("reference")), str(cap)],
            input="".join(json.dumps(row) + "\n" for row in trace),
            text=True,
            capture_output=True,
            check=True,
        )
        cpp = list(map(int, result.stdout.splitlines()))
        hits = list(upstream(trace, cap))
        diff = [i for i, (x, y) in enumerate(zip(cpp, hits, strict=True)) if x != y]
        report.append(
            dict(
                capacity_blocks=cap,
                requests=len(trace),
                hit_blocks=sum(hits),
                mismatches=len(diff),
                first=diff[:3],
            )
        )
    print(json.dumps(dict(vllm=vllm.__version__, seed=23, runs=report)))
    if any(r["mismatches"] for r in report):
        raise RuntimeError("divergence")


if __name__ == "__main__":
    main()
