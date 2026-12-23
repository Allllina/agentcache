"""Measure a dedicated loopback vLLM instance with synthetic prompts."""

import json, time, uuid, urllib.request
from prometheus_client.parser import text_string_to_metric_families


def get(path, payload=None):
    req = urllib.request.Request(
        "http://127.0.0.1:8000/" + path,
        data=None if payload is None else json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(
        req, timeout=120
    ) as r:
        return r.read().decode()


def metrics(text):
    out = {}
    for family in text_string_to_metric_families(text):
        for s in family.samples:
            name = s.name.removesuffix("_total").removeprefix("vllm:")
            if name == "kv_cache_usage_perc":
                out[name] = max(out.get(name, 0), s.value)
            elif name in (
                "prefix_cache_hits",
                "prefix_cache_queries",
                "generation_tokens",
                "time_to_first_token_seconds_sum",
                "time_to_first_token_seconds_count",
            ):
                out[name] = out.get(name, 0) + s.value
    return out


def report(a, b, t, n):
    def delta(k):
        v = b[k] - a[k]
        if v < 0:
            raise ValueError("counter reset")
        return v

    count = delta("time_to_first_token_seconds_count")
    if count != n:
        raise ValueError("TTFT count mismatch")
    queries = delta("prefix_cache_queries")
    return dict(
        requests=n,
        mean_ttft_ms=1000 * delta("time_to_first_token_seconds_sum") / count,
        generated_tokens_per_wall_second=delta("generation_tokens") / t,
        hit_fraction=delta("prefix_cache_hits") / queries if queries else None,
        kv_fraction_after=b["kv_cache_usage_perc"],
    )


if __name__ == "__main__":
    model = json.loads(get("v1/models"))["data"][0]["id"]

    def run(prompt):
        result = json.loads(
            get(
                "v1/completions",
                dict(model=model, prompt=prompt, max_tokens=16, temperature=0),
            )
        )
        assert result["choices"]

    run("Warm up the engine.")
    time.sleep(2)
    a = metrics(get("metrics"))
    prefix = uuid.uuid4().hex + " benchmark" * 512
    start = time.perf_counter()
    for i in range(20):
        run(prefix + " item " + str(i))
    elapsed = time.perf_counter() - start
    for _ in range(15):
        time.sleep(1)
        b = metrics(get("metrics"))
        if (
            b.get("time_to_first_token_seconds_count", 0)
            - a.get("time_to_first_token_seconds_count", 0)
            >= 20
        ):
            break
    print(json.dumps(dict(model=model, **report(a, b, elapsed, 20)), allow_nan=False))
