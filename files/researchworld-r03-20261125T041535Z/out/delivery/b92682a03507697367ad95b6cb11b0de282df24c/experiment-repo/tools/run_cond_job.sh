#!/bin/sh
# usage: run_cond_job.sh DATA COND   (all 5 outer folds, sequentially)   |   run_cond_job.sh DATA adaptive
cd /hutian/repo
for o in 0 1 2 3 4; do
  if [ "$2" = adaptive ]; then python3 -u code/run_adaptive.py $1 $o | tail -n 1; else python3 -u code/run_cond.py $1 $2 $o | tail -n 1; fi
done
echo done $1 $2
