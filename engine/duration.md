# When does admitting a later request delay the queue head?

Research decision, 2026-12-22. Keep the existing policies as baselines. Test whether a scheduler can estimate the additional delay imposed on a blocked request by one specific admission. This is a candidate research question. No priority or novelty claim is established.

## Closest work

- [SGLang proposal 38478](https://github.com/sgl-project/sglang/issues/38478) describes bounded scanning after insufficient KV capacity, protection of the head's matched prefix, aging and a capacity gate. This closed proposal overlaps with our approach. It does not establish a shipped feature.
- [Fairway](https://arxiv.org/html/2611.02082v1), sections 3–4, combines cache reuse and fair allocation using relative waiting time and uncached work. Admission counts alone ignore how much work each bypass adds.
- [JITServe, NSDI 2026](https://www.usenix.org/conference/nsdi26/presentation/zhang-wei) refines uncertain request information as generation proceeds to improve SLO goodput. Using output length uncertainty alone is an insufficient novelty claim.
- [P-PAS](https://arxiv.org/abs/2608.15171) adjusts a scheduling token budget under prefill and decode pressure. This is a different decision from promoting one waiting request.
- [vLLM issue 53277](https://github.com/vllm-project/vllm/issues/53277) explicitly discusses cache residence time and output duration. In the installed v0.35.0 source, Scheduler._reorder_waiting_by_cached_prefix orders eligible peers by cached tokens under a usage threshold and window configuration. Include this existing option in subsequent warm-cache comparisons.

## Mechanism experiment

Run `make engine-duration` in the environment described in [the integration notes](README.md). The [recorded results](evidence/duration.json) use the vLLM CPU engine with dummy weights. Run `python engine/check_duration.py` to check the record. The prompts contain 321, 449 and 65 tokens, with cold distinct prefixes. The first two generate eight tokens each. The third has a forced output length of 1, 4, 7, 8, 12, 16, 24 or 32 tokens. Changing max_tokens also changes a visible upper bound. No prediction was tested.

With 16 usable 32-token blocks, the first request holds 11, the second needs 15 and the third needs three. None crosses another block boundary in this sweep. Count4 admits the third at step 1. It delays the second beyond its native start at step 8 when the third is still active at that point. Quarter always declines the promotion because 15 + 3 exceeds 16. Its schedule matches native here.

| Third output tokens | Second start, native / quarter | Second start, Count4 | Total steps, native / quarter | Total steps, Count4 |
|---:|---:|---:|---:|---:|
| 4 | 8 | 8 | 20 | 16 |
| 7 | 8 | 8 | 23 | 16 |
| 8 | 8 | 9 | 24 | 17 |
| 24 | 8 | 25 | 40 | 33 |

These are zero-based step indices for this fixture. Neither the seven-token crossover nor a speedup in milliseconds follows for other workloads. The 24 cases are deterministic checks, not independent population samples.

## Next evaluation gate

Compare native FCFS, Count4, Quarter, an age guard, and a conservative completion estimate. Add native cache-aware ordering for warm prefixes. Use paired counterfactual replay on identical arrivals. Report head start delay relative to FCFS, p95 and p99 TTFT, completion span, throughput, and the share of individually delayed requests. Separate user-level fairness from per-request delay.

Vary running-job residual durations, shared prefixes, cache pressure and decode growth. Keep the output cap fixed while realized lengths vary. Use only information visible at admission for decisions. Reserve realized lengths for scoring and a clearly labeled oracle. Freeze evaluation windows before tuning. Advance only if the alternative improves throughput without worsening the declared head-delay budget on new windows. If differences disappear under uncertainty, report that result.
