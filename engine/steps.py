"""Time the fits case and a one-token backfill control on CPU."""

import json
from pathlib import Path
import random
import sys
import tempfile
from time import perf_counter_ns as clock

import admit
from check_model import check, REVISION
import torch


class Traced(admit.Reservation):
    trace = []

    def schedule(self, throttle_prefills=False):
        start = clock()
        out = super().schedule(throttle_prefills)
        end = clock()
        self.trace.append(
            dict(
                start=start,
                scheduled=end,
                tokens=sorted(out.num_scheduled_tokens.values()),
            )
        )
        return out

    def update_from_output(self, scheduler_output, model_runner_output):
        self.trace[-1]["ready"] = clock()
        return super().update_from_output(scheduler_output, model_runner_output)


def run(model):
    prompts = [
        dict(prompt_token_ids=[30 + i] * n) for i, n in enumerate([321, 289, 65])
    ]
    refs = {}

    def batch(tail, policy, rep):
        sizes = [8, 8, tail]
        params = [
            admit.vllm.SamplingParams(
                max_tokens=n, temperature=0, ignore_eos=True, detokenize=False
            )
            for n in sizes
        ]
        assert model.reset_prefix_cache()
        Traced.variant = policy
        Traced.steps.clear()
        Traced.trace.clear()
        start = clock()
        results = model.generate(prompts, params, use_tqdm=False)
        wall = clock() - start
        ids = [list(r.outputs[0].token_ids) for r in results]
        assert list(map(len, ids)) == sizes and ids == refs.setdefault(tail, ids)
        assert all(r.finished and r.num_cached_tokens == 0 for r in results)
        assert len(Traced.trace) == len(Traced.steps) == 16
        assert [
            next(i for i, s in enumerate(Traced.steps) if n in s)
            for n in (321, 289, 65)
        ] == [0, 8, 8 if policy == "native" else 1]
        steps = [
            [
                s["start"] - start,
                s["scheduled"] - start,
                s["ready"] - start,
                s["tokens"],
            ]
            for s in Traced.trace
        ]
        return dict(
            rep=rep,
            tail=tail,
            policy=policy,
            wall_ns=wall,
            ttft_ms=[r.metrics.first_token_latency * 1000 for r in results],
            steps=steps,
        )

    policies = ["native", "quarter"]
    for tail in (1, 8):
        for policy in policies:
            batch(tail, policy, -1)
    rng = random.Random(61)
    orders = [policies, policies[::-1]] * 6
    rng.shuffle(orders)
    rows = []
    for rep, order in enumerate(orders):
        for tail in rng.sample([1, 8], 2):
            for policy in order:
                rows.append(batch(tail, policy, rep))
        print("pair", rep, flush=True)
    return rows


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Assertions required")
    _, folder, dest = sys.argv
    path = Path(folder)
    check(path)
    assert not Path(dest).exists()
    assert admit.current_platform.device_type == "cpu"
    assert admit.vllm.__version__.split("+")[0] == "0.35.0"
    with tempfile.TemporaryDirectory() as d:
        model = admit.build(d, path, Traced)
        data = dict(
            engine=admit.vllm.__version__,
            device="cpu",
            torch=torch.__version__,
            threads=torch.get_num_threads(),
            revision=REVISION,
            dtype=str(model.llm_engine.model_config.dtype),
            runs=run(model),
        )
        with open(dest, "x") as f:
            json.dump(data, f, allow_nan=False)
