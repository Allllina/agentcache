"""Balanced offline vLLM admission experiment on CPU or one CUDA device."""

import argparse, itertools, json, random, tempfile, time
from pathlib import Path
import admit
from admit import Reservation, current_platform, vllm
import torch
from check_admit import verify


def main():
    if not __debug__:
        raise RuntimeError("Timing requires assertions enabled")
    parser = argparse.ArgumentParser()
    parser.add_argument("--device", choices=["cpu", "cuda"], required=True)
    parser.add_argument("--model", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    cuda = args.device == "cuda"
    if cuda and not (torch.cuda.is_available() and torch.version.cuda):
        raise SystemExit("SKIP: no CUDA GPU visible")
    if current_platform.device_type != args.device:
        raise RuntimeError("backend mismatch")
    if cuda and not (args.model and args.model.is_dir()):
        parser.error("CUDA requires a local full-attention model")
    if args.model and not args.model.is_dir():
        parser.error("model directory does not exist")
    if args.output.exists():
        parser.error("choose a new output file")
    if vllm.__version__.split("+")[0] != "0.35.0":
        raise RuntimeError("unsupported vLLM")
    with tempfile.TemporaryDirectory() as d:
        model = admit.build(d, args.model)
        cases = admit.CASES
        variants = ["native", "count4", "quarter"]
        rows = []
        reference = {}

        def batch(case, variant, rep):
            name, lengths, tail = case
            sizes = [8, 8, tail]
            params = [
                vllm.SamplingParams(
                    max_tokens=n, temperature=0, ignore_eos=True, detokenize=False
                )
                for n in sizes
            ]
            prompts = [
                dict(prompt_token_ids=[30 + i] * n) for i, n in enumerate(lengths)
            ]
            if not model.reset_prefix_cache():
                raise RuntimeError("cache reset failed")
            Reservation.variant = variant
            Reservation.steps.clear()
            if cuda:
                torch.cuda.synchronize()
            start = time.perf_counter_ns()
            results = model.generate(prompts, params, use_tqdm=False)
            if cuda:
                torch.cuda.synchronize()
            wall = (time.perf_counter_ns() - start) / 1e6
            outputs = [list(r.outputs[0].token_ids) for r in results]
            if list(map(len, outputs)) != sizes or not all(
                r.finished and r.num_cached_tokens == 0 for r in results
            ):
                raise RuntimeError("generation length or cold-cache check failed")
            if reference.setdefault(name, outputs) != outputs:
                raise RuntimeError("token mismatch")
            ttft = [r.metrics.first_token_latency * 1000 for r in results]
            if not all(0 < t <= wall for t in ttft):
                raise RuntimeError(f"invalid TTFT {ttft} / {wall}")
            steps = Reservation.steps
            starts = [next(i for i, s in enumerate(steps) if n in s) for n in lengths]
            return dict(
                case=name,
                variant=variant,
                rep=rep,
                lengths=lengths,
                outputs=sizes,
                starts=starts,
                steps=len(steps),
                ttft_ms=ttft,
                wall_ms=wall,
                output_tps=1000 * sum(sizes) / wall,
            )

        for case in cases:
            for policy in variants:
                batch(case, policy, -1)
        rng = random.Random(61)
        orders = list(itertools.permutations(variants)) * 2
        rng.shuffle(orders)
        for rep, order in enumerate(orders):
            shuffled = cases.copy()
            rng.shuffle(shuffled)
            group = [batch(c, v, rep) for c in shuffled for v in order]
            verify(dict(version=vllm.__version__, runs=group))
            rows.extend(group)
        record = dict(
            engine=vllm.__version__,
            torch=torch.__version__,
            device=args.device,
            model=args.model.name if args.model else "dummy-llama-2-layer",
            weights="safetensors" if args.model else "dummy",
            dtype=str(model.llm_engine.model_config.dtype),
            threads=torch.get_num_threads(),
            order_seed=61,
            block_size=32,
            pool_slots=17,
            gpu=torch.cuda.get_device_name(0) if cuda else None,
            runs=rows,
        )
        with args.output.open("x") as f:
            json.dump(record, f, allow_nan=False)
        print("validated batches", len(rows))


if __name__ == "__main__":
    main()
