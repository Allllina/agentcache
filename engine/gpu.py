"""Single-GPU, offline vLLM cold versus warm repeated-prefix benchmark."""

import os, json, sys, time
from pathlib import Path


def main():
    os.environ.update(HF_HUB_OFFLINE="1", VLLM_NO_USAGE_STATS="1", DO_NOT_TRACK="1")
    import torch

    if not torch.cuda.is_available() or torch.version.cuda is None:
        raise SystemExit("SKIP: no CUDA GPU visible")
    if len(sys.argv) != 2 or not Path(sys.argv[1]).is_dir():
        raise SystemExit("Pass a local model directory")
    import vllm
    from vllm.platforms import current_platform

    if not current_platform.is_cuda():
        raise SystemExit("SKIP: not a CUDA vLLM backend")
    model = vllm.LLM(
        model=str(Path(sys.argv[1]).resolve()),
        tensor_parallel_size=1,
        skip_tokenizer_init=True,
        enable_prefix_caching=True,
        max_model_len=2048,
        block_size=16,
        max_num_seqs=8,
        disable_log_stats=False,
        seed=7,
    )
    rows = []
    for batch in [1, 8]:
        prompts = [dict(prompt_token_ids=[100 + i] + [99] * 1024) for i in range(batch)]
        for tokens in [1, 64]:
            params = vllm.SamplingParams(
                temperature=0, max_tokens=tokens, ignore_eos=True, detokenize=False
            )

            def run():
                return model.generate(prompts, params, use_tqdm=False)

            run()
            for rep in range(6):
                for warm in [False, True] if rep % 2 == 0 else [True, False]:
                    if not model.reset_prefix_cache():
                        raise RuntimeError("reset failed")
                    if warm:
                        run()
                    start = time.perf_counter()
                    results = run()
                    elapsed = time.perf_counter() - start
                    hits = [r.num_cached_tokens for r in results]
                    if hits != [1024 if warm else 0] * batch:
                        raise RuntimeError(f"unexpected cache counts {hits}")
                    if not all(
                        r.finished and len(r.outputs[0].token_ids) == tokens
                        for r in results
                    ):
                        raise RuntimeError("incomplete generation")
                    rows.append(
                        dict(
                            batch=batch,
                            tokens=tokens,
                            rep=rep,
                            warm=warm,
                            cache_hits=hits,
                            wall_ms=elapsed * 1000,
                            output_tokens_per_second=batch * tokens / elapsed,
                        )
                    )
    print(
        json.dumps(
            dict(
                vllm=vllm.__version__,
                torch=torch.__version__,
                model=Path(sys.argv[1]).name,
                gpu=torch.cuda.get_device_name(0),
                cuda=torch.version.cuda,
                rows=rows,
            ),
            allow_nan=False,
        )
    )


if __name__ == "__main__":
    main()
