from probe import metrics, report


def snapshot(n):
    return metrics(
        f"""# TYPE vllm:prefix_cache_hits counter
vllm:prefix_cache_hits_total{{model_name="fixture"}} {n*5}
vllm:prefix_cache_queries_total {n*10}
vllm:generation_tokens_total {n*8}
vllm:time_to_first_token_seconds_sum {n*.125}
vllm:time_to_first_token_seconds_count {n}
vllm:kv_cache_usage_perc 0.2
"""
    )


a, b = snapshot(1), snapshot(21)
assert report(a, b, 10, 20) == dict(
    requests=20,
    mean_ttft_ms=125,
    generated_tokens_per_wall_second=16,
    hit_fraction=0.5,
    kv_fraction_after=0.2,
)
for x, y, n in [(b, a, 20), (a, b, 19)]:
    try:
        report(x, y, 10, n)
    except ValueError:
        continue
    raise AssertionError()
print("metric fixture passed")
