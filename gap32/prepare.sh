#!/bin/bash
set -eu
mkdir -p gap32/{A,B,C,D} data
python3 extract.py
python3 gap32/independent.py
python3 slice.py
cp data/sample.jsonl gap32/A.jsonl
for i in b c d; do python3 "gap32/make_$i.py"; done
bash gap32/run.sh
bash gap32/check.sh
python3 gap32/check.py
