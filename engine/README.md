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

## Paired timing experiment

Use the same environment variables as the CPU integration checks and a fresh output path.

    python engine/timed.py --device cpu --output /tmp/agentcache-run.json
    python engine/summarize_timing.py /tmp/agentcache-run.json

For a separate GPU experiment install the CUDA build of vLLM 0.35.0 on a dedicated GPU with a compatible local full-attention checkpoint in safetensors format. Use a single model replica, a vocabulary above 32 and at least 512 positions.

    CUDA_VISIBLE_DEVICES=0 python engine/timed.py --device cuda --model /path/to/model --output /tmp/agentcache-gpu.json

The CUDA path checks hardware availability and synchronizes the device around the timed call. [Two sessions on NVIDIA A10](a10.md) completed the protocol. Both paths require identical output token IDs across variants and the same admission steps as the original mechanism test. A different kernel or checkpoint may fail those checks. Investigate before comparing results.

Each session warms up each case and policy once, then runs all six policy orders twice per case. The four cases are shuffled within repetitions using a fixed seed. Cold prefix caches are verified for every batch. TTFT comes from vLLM request metrics, measured from request arrival to first token. Batch throughput divides completed output tokens by elapsed time around the blocking generation call, excluding the cache reset. The CSV reports medians per policy. The final column is the median of paired percentage changes, which can differ from a ratio of medians. The two sessions start fresh processes and use the same order. Timing samples are sensitive to host load, especially for small batches. They are repeated measurements of four synthetic cases.

### Recorded CPU runs

[Session 1](evidence/timing-cpu.csv) and [session 2](evidence/timing-cpu2.csv) contain 144 measured batches each. The table pools 24 measurements per cell and reports the median request TTFT in milliseconds.

| Scenario and request | Native | Count4 | Quarter |
|---|---:|---:|---:|
| Fits, third | 21.23 | 7.05 | 7.00 |
| Fits, second | 21.40 | 21.97 | 22.08 |
| Protect head, second | 19.58 | 46.95 | 19.61 |
| Protect head, third | 30.69 | 7.75 | 29.76 |

Quarter improved the third request in every paired fits batch. Its median paired throughput change was −3.36% and −0.57% across sessions. In protect head, Count4 improved throughput by about 10% in both sessions while substantially increasing the second request's wait. Quarter restored that wait close to native and gave up the third request's early start. No policy won on every objective.

## Real weights

The timing harness accepts a local safetensors model on CPU or CUDA. To reproduce the checkpoint, use a fresh directory and check all three files before loading. No tokenizer is needed.

    set -e
    rev=93efa2f097d58c2a74874c7e644dbc9b0cee75a2
    model="$(mktemp -d)/SmolLM2-135M"
    mkdir "$model"
    for file in config.json generation_config.json model.safetensors
    do
        curl -fLsS "https://huggingface.co/HuggingFaceTB/SmolLM2-135M/resolve/$rev/$file" -o "$model/$file"
    done
    python engine/check_model.py "$model"

In the CPU vLLM environment described above, use a new process and an unused output path.

    export OMP_NUM_THREADS=2 VLLM_CPU_OMP_THREADS_BIND=nobind
    out="$(mktemp -d)"
    python engine/timed.py --device cpu --model "$model" --output "$out/cpu.json"
    python engine/summarize_timing.py "$out/cpu.json" > "$out/cpu.csv"

The CPU path uses float32. The test forces 17 slots including the null slot to create contention. Each prompt repeats a distinct token ID (30, 31 or 32). Fixed output lengths and greedy generation allow a direct cross-policy token check. The harness rejects mismatches before saving timings. The saved JSON includes lengths, scheduling steps and timing data. It omits generated IDs, so verifying token equality again requires rerunning inference.

### GPU acceptance criteria

Use a dedicated single-GPU host or container with one device visible to both CUDA and nvidia-smi. Install the CUDA build of vLLM 0.35.0 with Python 3.12 and prepare the checkpoint above. Run from the repository root.

    out="$(mktemp -d)/pair"
    python engine/run_cuda.py "$model" "$out"

The runner checks checkpoint hashes before and after, launches two independent processes, and saves raw JSON and CSV summaries. It samples driver version, GPU utilization (%) and memory (MiB) before and after each process. These four snapshots cannot establish continuous isolation. The final summary.json appears only after pair validation. Discard incomplete directories from comparisons and keep their records for troubleshooting. Review throughput reversals alongside both TTFT columns. To check the raw pair offline run

    python engine/check_pair.py "$out/gpu-1.json" "$out/gpu-2.json"

Require 144 valid measured batches per process, a matching GPU, dtype and software stack, cold caches, identical generated IDs across policies within each case, and the admission steps above. Report both sessions separately with second- and third-request TTFT and paired throughput changes. Retain negative results and flag sign reversals. CUDA uses automatic dtype selection. Compare policies within each device. Cross-device timings also reflect precision and kernel differences.

### CPU step tracing

After verifying the local checkpoint above, run the following in the CPU environment with the same thread settings and a fresh output directory.

    out="$(mktemp -d)"
    python engine/steps.py "$model" "$out/steps.json"
    python engine/steps.py "$model" "$out/steps2.json"
    PYTHONPATH=engine python -c 'import json,sys,check_steps as c; c.report(json.load(open(sys.argv[1])))' "$out/steps.json"
    PYTHONPATH=engine python -c 'import json,sys,check_steps as c; c.report(json.load(open(sys.argv[1])))' "$out/steps2.json"

Run `python engine/check_steps.py` to verify both archived traces offline. Each step records the scheduler entry, scheduler return and entry into output processing as nanoseconds relative to the generation call, followed by the sorted scheduled token counts. No prompt text or generated token IDs are saved. The offline checker verifies nonoverlapping timestamps, expected prefill and decode widths, pairing, order balance and distinct traces.
