"""Offline prefix-cache integration check. No external weights or tokenizer."""

import json, os, tempfile
from pathlib import Path


def main():
    os.environ.update(HF_HUB_OFFLINE="1", VLLM_NO_USAGE_STATS="1", DO_NOT_TRACK="1")
    import torch, vllm
    from vllm import LLM, SamplingParams
    from vllm.platforms import current_platform

    with tempfile.TemporaryDirectory() as d:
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
        model = LLM(
            model=d,
            load_format="dummy",
            skip_tokenizer_init=True,
            dtype="float32",
            max_model_len=512,
            block_size=32,
            enable_prefix_caching=True,
            kv_cache_memory_bytes=32 * 1024**2,
            max_num_seqs=4,
            enforce_eager=True,
            disable_log_stats=False,
            seed=7,
        )
        params = SamplingParams(
            max_tokens=1, temperature=0, detokenize=False, ignore_eos=True
        )

        def generate(tokens):
            result = model.generate(
                [{"prompt_token_ids": tokens}], params, use_tqdm=False
            )[0]
            assert result.finished and len(result.outputs[0].token_ids) == 1
            return result.num_cached_tokens

        a = list(range(10, 139))
        b = a[:64] + [200] * 65
        c = [300] + a[1:]
        observed = [generate(t) for t in [a, a, b, c]]
        model.reset_prefix_cache()
        observed.append(generate(a))
        record = dict(
            engine=vllm.__version__,
            torch=torch.__version__,
            device=current_platform.device_type,
            weights="dummy",
            block_size=32,
            tests=["cold", "repeat", "branch", "different_root", "reset"],
            expected=[0, 128, 64, 0, 0],
            observed=observed,
        )
        print(json.dumps(record))
        if observed != record["expected"]:
            raise RuntimeError("unexpected cached token counts")


if __name__ == "__main__":
    main()
