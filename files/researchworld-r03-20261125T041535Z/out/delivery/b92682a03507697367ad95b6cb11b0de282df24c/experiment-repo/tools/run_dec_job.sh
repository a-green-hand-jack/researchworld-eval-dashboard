#!/bin/sh
# usage: run_dec_job.sh DATA [SCHEME]   (decision/interval-score runs for all 14 outer folds, sequentially)
cd /hutian/repo
for s in "lofo 0" "lofo 1" "lofo 2" "lofo 3" "lofo 4" "iid 0" "iid 1" "iid 2" "iid 3" "iid 4" "temporal 0" "temporal 1" "temporal 2" "topq 0"; do
  case "$s" in "$2"*|"") ;; *) [ -n "$2" ] && continue ;; esac
  python3 -u code/run_decision.py $1 $s | tail -n 1
done
echo done $1
