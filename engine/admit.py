"""Test actual native scheduling steps under deliberate KV pressure."""

import os, tempfile, json
from pathlib import Path

os.environ.update(
    VLLM_ENABLE_V1_MULTIPROCESSING="0",
    VLLM_NO_USAGE_STATS="1",
    DO_NOT_TRACK="1",
    HF_HUB_OFFLINE="1",
)
from reservation import Reservation
from check_admit import verify
import vllm
from vllm.platforms import current_platform


CASES = [
    ("fits", [321, 289, 65], 8),
    ("protect_head", [321, 449, 65], 24),
    ("room", [129, 97, 65], 8),
    ("over_budget", [321, 289, 129], 8),
]


def build(d, local=None, scheduler=Reservation):
    config = dict(
        architectures=["LlamaForCausalLM"],
        model_type="llama",
        num_hidden_layers=2,
        num_attention_heads=2,
        num_key_value_heads=2,
        hidden_size=128,
        intermediate_size=256,
        max_position_embeddings=512,
        vocab_size=1024,
        bos_token_id=1,
        eos_token_id=2,
        rms_norm_eps=1e-5,
        hidden_act="silu",
        tie_word_embeddings=False,
    )
    Path(d, "config.json").write_text(json.dumps(config))
    return vllm.LLM(
        model=str(local.resolve()) if local else d,
        load_format="safetensors" if local else "dummy",
        skip_tokenizer_init=True,
        dtype="auto" if local and current_platform.is_cuda() else "float32",
        max_model_len=512,
        block_size=32,
        enable_prefix_caching=True,
        kv_cache_memory_bytes=None if local and current_platform.is_cuda() else 32 * 1024**2,
        num_gpu_blocks_override=17,
        max_num_seqs=4,
        max_num_batched_tokens=1024,
        enforce_eager=True,
        scheduler_cls=scheduler,
        async_scheduling=False,
        scheduler_reserve_full_isl=True,
        disable_log_stats=False,
        seed=7,
    )


def main():
    with tempfile.TemporaryDirectory() as d:
        model = build(d)
        records = []
        for case, lengths, tail in CASES:
            sizes = [8, 8, tail]
            for variant in ["native", "count4", "quarter"]:
                params = [
                    vllm.SamplingParams(
                        max_tokens=n, temperature=0, ignore_eos=True, detokenize=False
                    )
                    for n in sizes
                ]
                if not model.reset_prefix_cache():
                    raise RuntimeError("failed to clear cache")
                Reservation.variant = variant
                Reservation.steps.clear()
                prompts = [
                    dict(prompt_token_ids=[30 + i] * n) for i, n in enumerate(lengths)
                ]
                result = model.generate(prompts, params, use_tqdm=False)
                assert len(result) == 3 and all(
                    r.finished and len(r.outputs[0].token_ids) == n
                    for r, n in zip(result, sizes, strict=True)
                )
                outputs = [r.outputs[0].token_ids for r in result]
                if variant == "native":
                    baseline = outputs
                elif outputs != baseline:
                    raise RuntimeError("output changed")
                starts = [
                    next(i for i, step in enumerate(Reservation.steps) if n in step)
                    for n in lengths
                ]
                assert sum(map(len, Reservation.steps)) == 3
                records.append(
                    dict(
                        case=case,
                        lengths=lengths,
                        outputs=sizes,
                        variant=variant,
                        starts=starts,
                        steps=len(Reservation.steps),
                    )
                )
        record = dict(
            version=vllm.__version__, device=current_platform.device_type, runs=records
        )
        verify(record)
        print(json.dumps(record))


if __name__ == "__main__":
    main()
