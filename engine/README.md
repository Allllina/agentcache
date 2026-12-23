# vLLM integration checks

Use an isolated Python 3.12 environment with vLLM 0.35.0 and a C++17 compiler. These tests use internal APIs pinned to that release. Run from the repository root with the environment activated.

## Cache data structures

    make engine-check

The first test passes synthetic block labels to the actual BlockPool implementation. It verifies reference counts, pinning, eviction, cache-group separation and reset. The harness supplies the reverse release order. The second test invokes FullAttentionManager.find_longest_cache_hit and BlockPool on the same generated full-block requests as the C++ serial scheduler. Labels are exact prefix bytes. Each capacity starts empty. The pool receives one extra slot to account for its null block.

Four capacities reuse one sequence of 2,000 requests. Results measure agreement under a specified block order. These tests do not validate tokenization, concurrent scheduling, partial blocks, kernel performance or preemption.

## Offline generation

    make engine-smoke

A tiny two-layer Llama configuration uses dummy weights and token IDs only. Each 129-token prompt leaves one token beyond four complete 32-token blocks. The expected cached counts are 0, 128, 64, 0 and 0, covering a cold run, exact repeat, two shared blocks, a different first token and a cache reset. No language quality or speed inference is meaningful.

## Optional CUDA performance run

    CUDA_VISIBLE_DEVICES=0 python engine/gpu.py /path/to/local/model

Use a dedicated GPU with a compatible full-attention model, vocabulary above 107 and at least 2,048 positions. Six alternating cold/warm pairs per configuration use batches 1 and 8 and output lengths 1 and 64. Reset before each case, and prime warm cases outside the timer. The benchmark checks cached-token counts and generated lengths. It times blocking calls, including host overhead. One-token wall time measures whole-batch completion, not server-side TTFT. This tests stock vLLM with controlled cache state. AgentCache's experimental admission policy has not been installed in the engine.

## Recorded environment

The macOS arm64 run used Python 3.12, PyTorch 2.14.0 and the vLLM 0.35.0 CPU source build. The restricted host denied the sysctl NEON feature probe. After confirming the Clang target defines __ARM_NEON, the local build set ASIMD_FOUND to ON in the Apple Silicon branch. No cache code was changed. The optional tokenizer was skipped. Inputs are token IDs and output length is fixed.

    export VLLM_ENABLE_V1_MULTIPROCESSING=0 VLLM_CPU_OMP_THREADS_BIND=nobind
    export OMP_NUM_THREADS=2 HF_HUB_OFFLINE=1 VLLM_NO_USAGE_STATS=1
    export VLLM_CACHE_ROOT="$(mktemp -d)"
    make engine-check engine-smoke

The [pool checks](evidence/pool.json), [per-capacity results](evidence/compare.json) and [generation counts](evidence/smoke.json) contain only aggregate test outputs. The GPU benchmark stopped at the hardware preflight because no CUDA GPU was visible.
