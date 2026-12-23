"""Isolate the effect of backfill decode length with a fixed KV footprint."""

import json
import tempfile
from admit import build, vllm, Reservation, current_platform


def main():
    with tempfile.TemporaryDirectory() as d:
        model = build(d)
        rows = []
        lengths = [321, 449, 65]
        prompts = [dict(prompt_token_ids=[30 + i] * n) for i, n in enumerate(lengths)]
        for tail in [1, 4, 7, 8, 12, 16, 24, 32]:
            sizes = [8, 8, tail]
            for variant in ["native", "count4", "quarter"]:
                if not model.reset_prefix_cache():
                    raise RuntimeError("reset failed")
                Reservation.variant = variant
                Reservation.steps.clear()
                params = [
                    vllm.SamplingParams(
                        max_tokens=n, temperature=0, ignore_eos=True, detokenize=False
                    )
                    for n in sizes
                ]
                results = model.generate(prompts, params, use_tqdm=False)
                outputs = [list(r.outputs[0].token_ids) for r in results]
                if list(map(len, outputs)) != sizes or not all(
                    r.finished and r.num_cached_tokens == 0 for r in results
                ):
                    raise RuntimeError("unexpected generation")
                if variant == "native":
                    baseline = outputs
                if outputs != baseline:
                    raise RuntimeError("token mismatch")
                steps = Reservation.steps
                assert sum(map(len, steps)) == 3
                starts = [
                    next(i for i, s in enumerate(steps) if n in s) for n in lengths
                ]
                rows.append(
                    dict(tail=tail, policy=variant, starts=starts, steps=len(steps))
                )
        print(
            json.dumps(
                dict(
                    device=current_platform.device_type,
                    version=vllm.__version__,
                    weights="dummy",
                    prompts=lengths,
                    rows=rows,
                )
            )
        )


if __name__ == "__main__":
    main()
