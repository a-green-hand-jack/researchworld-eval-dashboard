#!/usr/bin/env bash
# Print the grid jobs of the study (one command per line); run each with `ht-resource run` or in a shell.
cd "$(dirname "$0")/.."
G="python3 -u code/run_grid.py"
echo "$G helm57 all all full 1 results/grid_helm57_full.csv"
for d in oll6raw oll6norm ollbbh24 ollfine; do
  echo "$G $d 100 all full 1 results/grid_${d}_N100_full_clean.csv all 1"
  echo "$G $d 300 top100 core 0 results/grid_${d}_N300_core_clean.csv all 1"
  echo "$G $d 1000 top100 core 0 results/grid_${d}_N1000_core_clean.csv all 1"
  echo "$G $d all top100 core 0 results/grid_${d}_Nall_core_score.csv score"
done
for d in helm57:79 ollfine:100 ollbbh24:100 oll6raw:100; do
  ds=${d%%:*}; N=${d##*:}
  c=1; sfx=_clean; [ "$ds" = helm57 ] && c=0 && sfx=""
  echo "python3 -u code/run_robust.py $ds $N boot 200 results/robust_${ds}_boot${sfx}.csv $c"
  [ "$ds" != oll6raw ] && echo "python3 -u code/run_robust.py $ds $N scale 100 results/robust_${ds}_scale${sfx}.csv $c"
done
echo "python3 code/geo_frontier_bound.py results/geo_frontier_bound.csv"
echo "python3 code/unreported_rules.py"
