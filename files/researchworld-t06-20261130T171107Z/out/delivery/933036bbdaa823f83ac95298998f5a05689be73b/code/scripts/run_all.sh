#!/bin/bash
# Regenerates every per-leaderboard output in results/raw (see REPRODUCE.md).  usage: scripts/run_all.sh [ncpu] [stage]
# stage: main | twin | kspread | extra | paired | c0 | all (default all)
set -e
N=${1:-4}
STAGE=${2:-all}
cd "$(dirname "$0")/.."
D="arena_full mt nba arena_grid"
if [[ $STAGE == main || $STAGE == all ]];    then for d in $D; do python3 -u scripts/run_main.py $d $N; done; fi
if [[ $STAGE == twin || $STAGE == all ]];    then for d in $D; do python3 -u scripts/run_main.py $d $N twin; done; fi
if [[ $STAGE == kspread || $STAGE == all ]]; then for d in $D; do python3 -u scripts/run_main.py $d $N kspread; done; fi
if [[ $STAGE == extra || $STAGE == all ]];   then for d in $D; do python3 -u scripts/run_main.py $d $N extra; done; fi
if [[ $STAGE == paired || $STAGE == all ]];  then python3 -u scripts/run_paired.py mt $N; python3 -u scripts/run_paired.py arena $N; fi
if [[ $STAGE == c0 || $STAGE == all ]];      then python3 -u scripts/c0_synthetic_large.py $N; python3 -u scripts/c0_synthetic.py; fi
