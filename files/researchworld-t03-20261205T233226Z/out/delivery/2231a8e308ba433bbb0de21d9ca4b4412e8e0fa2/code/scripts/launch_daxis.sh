#!/bin/bash
# German d axis (DESIGN 7.3): value tables of the first 100 (population) instances for the d=10,14,17 subsets, then estimator runs.
cd /hutian/repo
for n in german10 german14; do for m in lr rf gb mlp; do
  ht-resource run local-compute --cwd /hutian/repo --cpus 1 --memory 4000 --note "tables $n $m 0-100" -- python3 -I scripts/tables.py $n $m 0 100
done; done
for m in lr rf gb mlp; do for lo in 0 25 50 75; do
  ht-resource run local-compute --cwd /hutian/repo --cpus 1 --memory 4000 --note "tables german17 $m $lo" -- python3 -I scripts/tables.py german17 $m $lo $((lo+25))
done; done
