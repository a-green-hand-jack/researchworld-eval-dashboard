#!/bin/sh
# usage: run_fa_floor.sh DATA [SCHEME]   (after the main-grid pickles of DATA exist)
cd /hutian/repo
for s in "lofo 0" "lofo 1" "lofo 2" "lofo 3" "lofo 4" "iid 0" "iid 1" "iid 2" "iid 3" "iid 4" "temporal 0" "temporal 1" "temporal 2" "topq 0"; do
  case "$s" in "$2"*|"") ;; *) [ -n "$2" ] && continue ;; esac
  python3 code/fa_floor.py $1 $s > /dev/null || echo FAILED $1 $s
done
echo done $1
