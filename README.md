# AgentCache

**When should an LLM scheduler let a short request skip the queue?** AgentCache tests the trade-off between time to first token (TTFT), throughput and delays to requests already waiting for KV cache space.

[Interactive benchmarks](https://allllina.github.io/agentcache/) · [NVIDIA A10 results](engine/a10.md) · [Scheduler implementation](engine/reservation.py) · [Real-weight CPU results](engine/results.md) · [Verify locally](#verify-the-snapshot) · [GPU protocol](engine/README.md#gpu-acceptance-criteria)

**GPU result · 288 measured batches.** In a long-backfill case, Count4 increased throughput by 20–22% but made the blocked request wait an extra 379–396 ms for its first token across two session medians. Quarter restored its admission step and gave up that throughput gain.

**CPU result · 144 measured batches with SmolLM2-135M.** In one pressure case, reserving KV space let the third request get its first token earlier in all 12 comparisons. The second request still started at step 8 but its median time to first token rose from 996 to 1,929 ms. The scheduling step concealed a latency regression. Inputs were synthetic. On the A10 the same case showed a much smaller penalty of 1–3 ms in paired comparisons.

[Where did the time go?](engine/results.md#where-the-delay-appears) In 96 additional CPU batches, we varied how long the promoted request kept decoding. In all 24 comparisons, extending its output from one to eight tokens increased the time penalty during steps 2–7. The end-to-end effect was less consistent.

## How the experiments fit together

```mermaid
flowchart TD
    A["FreeInference and Chutes traces"] --> B["C++17 cache and queue replay"]
    B --> C["Held-out wait times and shared blocks"]
    D["Synthetic prompts and SmolLM2-135M"] --> E["vLLM on CPU and NVIDIA A10"]
    E --> F["First-token latency and per-step timings"]
    C --> G["Offline verification with make check"]
    F --> G
```

Replay measures policy effects under fixed request durations. The CPU and GPU experiments measure elapsed time on controlled inputs. Both paths save evidence that can be checked without downloading the inputs.

## What the simulations revealed

[Research review and duration experiment](engine/duration.md) examines how long a backfill can occupy KV blocks before it delays the queue head.

[Held-out benchmark](gate/README.md) rejected a duration-based admission rule on previously unused windows. The test compares queueing under six policies and separates observed history from a future-informed diagnostic.

[Cache-state investigation](mechanism/README.md) traces a simulated 63.56-second delay to 4,478 fewer shared slots across the same active jobs. A separate vLLM pool test isolates how eviction and delayed publication interact.

## Earlier engine checks with dummy weights

[CPU integration with vLLM 0.35.0](engine/README.md) matched cached-token counts in five offline generation cases using a tiny model with dummy weights. A separate differential test found zero serial hit-count mismatches against vLLM's full-attention cache manager across 2,000 synthetic requests replayed at four capacities. The trace studies below remain simulations.

[Live CPU scheduler experiment](engine/README.md#scheduler-integration) ran four cases under three policies in vLLM. With a long backfill, reserving capacity restored the blocked request’s start from step 25 to step 8 while increasing total steps from 33 to 40. These are scheduling steps on dummy weights, not latency measurements.

[CPU timing results](engine/README.md#paired-timing-experiment) cover 288 measured batches across two processes. In the fits case the third request reached its first token earlier in all 24 paired comparisons under quarter reservation. Its median TTFT fell from 21.23 to 7.00 ms. Batch throughput did not consistently improve. The tiny dummy model is a controlled scheduling test.

## Admission scheduling

[Bounded overtaking under KV pressure](admission/README.md) compares FIFO with three capacity-aware alternatives. At 16K blocks, allowing four overtakes reduced the fraction waiting from 31.56% to 28.11%. One request still waited 71.63 seconds longer than under FIFO. The [paired results](admission/summary.csv) track individual harm alongside averages.

[Dynamic capacity reservation](adaptive/README.md) tests whether a block budget protects waiting requests. At 16K it reduced the number of requests delayed relative to FIFO at the cost of higher queueing rates versus the count-only policy. The benefit reversed at 32K on the original windows.

## Cache policy results

On eight 5,000-request windows from FreeInference and Chutes, the preferred policy between LRU and Second Chance changed in 6 of 24 settings when going from arrival-ordered serial replay to concurrent admission with immediate reuse. Delaying visibility until completion changed 5 of 24 relative to the same serial baseline. Each window was reused at three capacities.

These are simulations. The recorded durations remain fixed. The model does not predict GPU latency or reproduce the full vLLM scheduler.

## Verify the snapshot

Use Python 3.12, Make, a C++17 compiler and the pinned Python dependency. From a fresh checkout run

    python3.12 -m venv .venv
    .venv/bin/python -m pip install -r requirements.txt
    make -j2 check PYTHON=.venv/bin/python

This builds five C++ executables, runs synthetic tests, checks replay tables and recomputes the timing summaries from saved batches. It needs no model, raw traces, vLLM installation or GPU. [Rerunning inference](engine/README.md#real-weights) requires a separate environment.

## Reproduce from traces

1. [PrefixSim comparison](cross/README.md) describes upstream versions and trace preparation.
2. [Serial replay](live/README.md) compares release orders and lookup rules.
3. [Concurrent replay](parallel/README.md) adds reference counts, capacity limits and FIFO admission.

Raw traces, upstream implementations, per-request logs and compiled binaries are excluded. Obtain traces from [Harvard MaDSys](https://huggingface.co/datasets/harvardMadsys/2026_prefixcache) under the provider's terms.

## Attribution

The replay studies use [Harvard MaDSys LLM Prefix-Cache Block Traces](https://huggingface.co/datasets/harvardMadsys/2026_prefixcache), distributed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). We sampled windows, simulated admission and eviction, and aggregated the resulting metrics. See Yiyu Liu, Minlan Yu and Juncheng Yang (2026), [When Fancy Eviction Fails](https://arxiv.org/abs/2609.28870). [PrefixSim](https://github.com/cacheMon/PrefixSim) supplies the external replay baseline. The CPU experiments use [vLLM](https://github.com/vllm-project/vllm) and [SmolLM2-135M](https://huggingface.co/HuggingFaceTB/SmolLM2-135M) with synthetic token IDs.

## License

Original AgentCache code is available under the [MIT License](LICENSE). The external traces, model weights and upstream projects retain their own licenses.
