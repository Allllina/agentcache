"""Run upstream vLLM BlockPool with synthetic, prefix-specific block labels."""

import json
from types import SimpleNamespace
import vllm
from vllm.v1.core.block_pool import BlockPool


def check():
    pool = BlockPool(num_gpu_blocks=5, enable_caching=True, hash_block_size=32)
    initial = pool.get_num_free_blocks()
    assert initial == 4  # one null slot
    keys = [bytes([i]) * 32 for i in range(1, 5)]
    req = SimpleNamespace(block_hashes=keys)
    blocks = pool.get_new_blocks(4)
    pool.cache_full_blocks(req, blocks, 0, 4, 32, 0)
    shared = pool.get_cached_block(keys[0], [0])
    assert shared and shared[0] is blocks[0]
    pool.touch(shared)
    assert shared[0].ref_cnt == 2
    pool.free_blocks(reversed(blocks))
    assert pool.get_num_free_blocks() == 3 and shared[0].ref_cnt == 1
    new = pool.get_new_blocks(1)
    assert new[0] is blocks[-1]
    assert pool.get_cached_block(keys[-1], [0]) is None
    assert pool.get_cached_block(keys[0], [0])[0] is shared[0]
    assert pool.get_cached_block(keys[0], [1]) is None
    pool.free_blocks(new)
    pool.free_blocks(shared)
    assert pool.get_num_free_blocks() == initial
    assert pool.reset_prefix_cache()
    assert pool.get_cached_block(keys[0], [0]) is None
    print(
        json.dumps(
            dict(
                vllm=vllm.__version__,
                component="BlockPool",
                free_slots=initial,
                shared_pin=True,
                reverse_order_supplied=True,
                tail_evicted=True,
                group_isolation=True,
                reset=True,
            )
        )
    )


if __name__ == "__main__":
    check()
