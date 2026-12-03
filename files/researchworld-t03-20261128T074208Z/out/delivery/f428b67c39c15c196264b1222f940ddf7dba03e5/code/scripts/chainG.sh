#!/bin/bash
# E5 certificate trajectories and E4 floors, German (d=20), cheap models with exact references
cd "$(dirname "$0")/.."
for m in lr gbdt_logit; do
  ./runpy.sh src/run_e5.py --dataset german --model $m --mseed 0 --n 40 --R 20 --T 65 --procs 2 > logs/e5_german_$m.log 2>&1
  ./runpy.sh src/e4_floors.py german $m 40 10 10 > logs/e4_german_$m.log 2>&1
done
