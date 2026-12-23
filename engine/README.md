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

Use a dedicated GPU with a compatible full-attention model, vocabulary above 107 and at least 2,048 positions. Six alternating cold/warm pairs per configuration use batches 1 and 8 and output lengths 1 and 64. Reset before each case, and prime warm cases outside the timer. The benchmark checks cached-token counts and generated lengths. It times blocking calls, including host overhead. One-token wall time measures whole-batch completion, not server-side TTFT. This tests stock vLLM with controlled cache state. The separate scheduler experiment below runs through a custom scheduler class.

## Recorded environment

The macOS arm64 run used Python 3.12, PyTorch 2.14.0 and the vLLM 0.35.0 CPU source build. The restricted host denied the sysctl NEON feature probe. After confirming the Clang target defines __ARM_NEON, the local build set ASIMD_FOUND to ON in the Apple Silicon branch. No cache code was changed. The optional tokenizer was skipped. Inputs are token IDs and output length is fixed.

    export VLLM_ENABLE_V1_MULTIPROCESSING=0 VLLM_CPU_OMP_THREADS_BIND=nobind
    export OMP_NUM_THREADS=2 HF_HUB_OFFLINE=1 VLLM_NO_USAGE_STATS=1
    export VLLM_CACHE_ROOT="$(mktemp -d)"
    make engine-check engine-smoke

The [pool checks](evidence/pool.json), [per-capacity results](evidence/compare.json) and [generation counts](evidence/smoke.json) contain only aggregate test outputs. The GPU benchmark stopped at the hardware preflight because no CUDA GPU was visible.

## Scheduler integration

Run `make engine-admit` in the CPU environment above. The harness installs a synchronous Scheduler subclass through the scheduler_cls constructor argument for this process only. Native passes the queue unchanged to vLLM. Count4 allows up to four overtakes. Quarter adds the capacity check from the [reservation experiment](../adaptive/README.md). All modes call the same native allocator, scheduler and model runner. The switch and event collector are process-wide for this isolated test. Never share this harness across servers.

The pool uses 17 slots including one null slot, with 32 tokens per block. Each batch contains three distinct synthetic prompts. The first request runs while the next two compete for space in the pressure cases. Step indices start at zero. Each cell lists admission steps for the second and third requests, followed by total steps in parentheses.

| Prompt lengths | Native | Count4 | Quarter |
|---|---|---|---|
| 321, 289, 65 | 8, 8 (16) | 8, 1 (16) | 8, 1 (16) |
| 321, 449, 65 | 8, 16 (40) | 25, 1 (33) | 8, 16 (40) |
| 129, 97, 65 | 0, 0 (8) | 0, 0 (8) | 0, 0 (8) |
| 321, 289, 129 | 8, 8 (16) | 8, 1 (16) | 8, 8 (16) |

The third request in the second case generates 24 tokens. All others generate eight. The harness clears the cache between batches, verifies completion and identical output token IDs across policies, and checks [the admission records](evidence/admit.json). The final case illustrates unnecessary conservatism when a five-block backfill exceeds the four-block budget.

This is a mechanism test on vLLM 0.35.0 with synthetic token IDs and dummy weights. It considers at most one promotion per scheduling step among the first eight waiting requests, estimates prompt blocks before decode growth, and falls back to native order for a blocked request with cached tokens. The harness tests a single full-attention group, synchronous FCFS, no preemption and no external KV transfers. It does not establish throughput, TTFT, starvation bounds or general workload improvements.
