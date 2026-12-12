#!/bin/bash
# E9 job: usage e9_job.sh OPT N K TRAIN_EQ_VAL TAG  -> seeds 1,2,3 in parallel, 4 threads each; fresh set = first 800 truth items, 50 bootstrapping items
# (DESIGN.md section 10); the untuned program's truth accuracy is computed once by the `base` run, not repeated here (SKIP_BASE_TRUTH=1)
cd "$(dirname "$0")"
export PYTHONPATH=$PWD/pkgs HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 THREADS=4 SKIP_BASE_TRUTH=1 HOME=/tmp
opt=$1; n=$2; K=$3; leak=$4; tag=$5
pids=""
for s in 1 2 3; do
  python3 -u src/dspy_arm.py Qwen2.5-1.5B-Instruct data out/e9_${tag}_s$s.json $opt $s $n $K 50 800 $leak > out/e9_${tag}_s$s.log 2>&1 &
  pids="$pids $!"
done
# resident memory of the three runs every 60 s (the first BFSRS launch ended after ~11 min without a traceback: suspected out-of-memory kill)
( while true; do echo "$(date +%s) $(ps -o rss= -p $(echo $pids | tr " " ",") 2>/dev/null | tr '\n' ' ')" >> out/rss_${tag}.txt; sleep 60; done ) &
mon=$!
for p in $pids; do wait $p; echo "pid $p exit $?" >> out/exit_${tag}.txt; done
kill $mon
