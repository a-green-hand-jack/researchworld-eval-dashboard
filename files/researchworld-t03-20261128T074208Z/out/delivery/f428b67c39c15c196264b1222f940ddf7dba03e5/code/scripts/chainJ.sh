#!/bin/bash
# review round 1 (review must 1, 7, may 8): E5 certificate trajectories on more model seeds / instances / a second dataset, E4 floors on acsemp
cd "$(dirname "$0")/.."
for s in 1 2; do for m in gbdt_logit lr; do
  ./runpy.sh src/run_e5.py --dataset german --model $m --mseed $s --n 100 --R 20 --T 65 --procs 2 > logs/e5_german_${m}_s$s.log 2>&1
done; done
for m in gbdt_logit lr_logit; do
  ./runpy.sh src/run_e5.py --dataset acsemp --model $m --mseed 0 --n 100 --R 20 --T 65 --procs 2 > logs/e5_acsemp_$m.log 2>&1
  ./runpy.sh src/e4_floors.py acsemp $m 40 10 10 > logs/e4_acsemp_$m.log 2>&1
done
echo "HUTIAN_WAKE: chainJ done"
