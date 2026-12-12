#!/bin/sh
# usage: run_stab_job.sh DATA [OUTER...]   (default: outer folds 0..4, sequentially)
cd /hutian/repo
d=$1; shift
[ $# -eq 0 ] && set -- 0 1 2 3 4
for o in "$@"; do python3 -u code/run_stability.py $d $o | tail -n 1; done
echo done $d
