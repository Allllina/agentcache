"""In-process, synchronous vLLM 0.35.0 experiment for one full-attention group."""

from itertools import islice
from vllm.v1.core.sched.scheduler import Scheduler
from vllm.v1.request import RequestStatus


class Reservation(Scheduler):
    variant = "native"
    steps = []

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.passed = {}
        self.charges = {}

    def pick(self):
        if (
            self.variant == "native"
            or not self.running
            or len(self.waiting) < 2
            or self.connector
            or self.lora_config
            or self.kv_holding_waiting
            or self.async_kv_waiting
            or self.cache_aware_window
            or self.policy.value != "fcfs"
            or not self.scheduler_reserve_full_isl
            or len(self.kv_cache_manager.kv_cache_config.kv_cache_groups) != 1
        ):
            return None
        pool = self.kv_cache_manager.block_pool
        capacity = pool.num_gpu_blocks - 1
        free = pool.get_num_free_blocks()
        prior = sum(self.charges.values())
        skipped = []
        largest = 0
        for req in islice(self.waiting, 8):
            if (
                req.status != RequestStatus.WAITING
                or req.mm_features
                or req.num_computed_tokens
            ):
                return None
            size = (req.num_tokens + self.block_size - 1) // self.block_size
            if size <= free:
                if not skipped:
                    return None
                if self.variant == "count4" or prior + size <= min(
                    capacity // 4, capacity - largest
                ):
                    return req, skipped, size
            elif self.kv_cache_manager.get_num_cached_tokens(req):
                return None
            if self.passed.get(req.request_id, 0) >= 4:
                return None
            largest = max(largest, size)
            skipped.append(req)
        return None

    def schedule(self, throttle_prefills=False):
        self.charges = {i: n for i, n in self.charges.items() if i in self.requests}
        self.passed = {i: n for i, n in self.passed.items() if i in self.requests}
        choice = None if throttle_prefills else self.pick()
        if choice:
            req, skipped, size = choice
            self.waiting.remove_request(req)
            self.waiting.prepend_request(req)
        out = super().schedule(throttle_prefills)
        admitted = out.scheduled_new_reqs
        if choice:
            if any(r.req_id == req.request_id for r in admitted):
                self.charges[req.request_id] = size
                for other in skipped:
                    i = other.request_id
                    self.passed[i] = self.passed.get(i, 0) + 1
                    assert self.passed[i] <= 4
            elif self.waiting and self.waiting.peek_request() is req:
                self.waiting.pop_request()
                # Use queue methods so vLLM's optional workload tally stays correct.
                prefix = [self.waiting.pop_request() for _ in skipped]
                assert prefix == skipped
                self.waiting.prepend_request(req)
                for item in reversed(prefix):
                    self.waiting.prepend_request(item)
        self.steps.append([len(r.prompt_token_ids) for r in admitted])
        return out
