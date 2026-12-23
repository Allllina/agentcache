#!/bin/bash
set -eu
for win in C D; do
  tools/build/bin/prefixsim --trace gap32/$win.jsonl --cache-size 32k --algo lru,sieve,random_compute,s3fifo --cost-model qwen3coder30b_blksz_16 --dump-holes gap32/$win > gap32/$win.log 2>&1 &
  pids="$! ${pids:-}"
done
for pid in $pids;do wait $pid; done
