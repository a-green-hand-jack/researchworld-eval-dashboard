#!/bin/bash
# usage: e2_nba.sh FIRST LAST   (season end-years, single-season windows, regular season)
export PYTHONPATH=code
for y in $(seq $1 $2); do
 for adv in remove flip; do python3 -u code/scripts/run_claims.py --dataset nba:$y-$y --adv $adv --relax-pairs 20; done
done
