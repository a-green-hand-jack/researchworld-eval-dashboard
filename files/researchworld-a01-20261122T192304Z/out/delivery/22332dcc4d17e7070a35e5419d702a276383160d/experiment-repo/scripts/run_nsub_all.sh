#!/bin/sh
# N control: usage run_nsub_all.sh BOARD "N list" "draw list"   (one process, sequential)
for N in $2; do for d in $3; do python3 -u scripts/run_nsub.py $1 $N $d results/nsub_$1_N${N}_d$d.csv | grep -v Highs | tail -1; done; done
