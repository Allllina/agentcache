"""Controlled vLLM pool experiment. The harness controls publication time."""

import json
from types import SimpleNamespace
import vllm
from vllm.v1.core.block_pool import BlockPool
from vllm.v1.core.single_type_kv_cache_manager import FullAttentionManager


def trial(evict, immediate):
    pool = BlockPool(num_gpu_blocks=10, enable_caching=True, hash_block_size=32)

    def start(row):
        labels = [bytes(row[: i + 1]) for i in range(len(row))]
        (blocks,), tokens = FullAttentionManager.find_longest_cache_hit(
            block_hashes=labels,
            max_length=32 * len(row),
            kv_cache_group_ids=[0],
            block_pool=pool,
            block_size=32,
            manager_config=FullAttentionManager.config(),
            alignment_tokens=32,
        )
        n = len(blocks)
        assert tokens == n * 32
        pool.touch(blocks)
        blocks.extend(pool.get_new_blocks(len(row) - n))

        def publish():
            pool.cache_full_blocks(
                SimpleNamespace(block_hashes=labels), blocks, n, len(row), 32, 0
            )

        return blocks, publish

    prefix, publish = start([1, 2])
    publish()
    pool.free_blocks(reversed(prefix))
    if evict:
        other, done = start(list(range(30, 39)))
        done()
        pool.free_blocks(reversed(other))
    a, finish_a = start([1, 2, 3, 4, 5])
    if immediate:
        finish_a()
    b, finish_b = start([1, 2, 6, 7])
    free = pool.get_num_free_blocks()
    shared = sum(x is y for x, y in zip(a, b))
    assert (shared, free) == ((0, 0) if evict and not immediate else (2, 2))
    if free >= 2:
        test = pool.get_new_blocks(2)
        pool.free_blocks(reversed(test))
    if not immediate:
        finish_a()
    finish_b()
    pool.free_blocks(reversed(a))
    pool.free_blocks(reversed(b))
    assert pool.get_num_free_blocks() == 9
    return dict(evict=evict, immediate=immediate, shared=shared, free=free)


print(
    json.dumps(
        dict(
            version=vllm.__version__,
            runs=[trial(e, i) for e in [False, True] for i in [False, True]],
        )
    )
)
