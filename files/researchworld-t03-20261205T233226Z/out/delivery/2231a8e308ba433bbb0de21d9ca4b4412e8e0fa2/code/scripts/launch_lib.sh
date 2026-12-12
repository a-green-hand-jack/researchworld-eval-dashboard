#!/bin/bash
# library KernelSHAP runs (see run_lib.py). German: R=100 at j=-1,0,1 (index 5,6,7) on the 100 population instances (runs_lib);
# R=20 at the other budgets, same instances (runs_lib2). Pima/ACS: R=20, all budgets, all 200 instances.
cd /hutian/repo
for m in lr gb mlp rf; do for lo in 0 25 50 75; do
  ht-resource run local-compute --cwd /hutian/repo --cpus 1 --memory 4000 --note "lib german $m $lo R100 j-1..1" -- python3 -I scripts/run_lib.py german $m $lo $((lo+25)) 100 5,6,7 runs_lib
done; done
for m in lr gb mlp rf; do for lo in 0 25 50 75; do
  ht-resource run local-compute --cwd /hutian/repo --cpus 1 --memory 4000 --note "lib german $m $lo R20 other budgets" -- python3 -I scripts/run_lib.py german $m $lo $((lo+25)) 20 0,1,2,3,4,8,9,10 runs_lib2
done; done
for ds in pima acs; do for m in lr gb mlp rf; do for lo in 0 100; do
  ht-resource run local-compute --cwd /hutian/repo --cpus 1 --memory 4000 --note "lib $ds $m $lo" -- python3 -I scripts/run_lib.py $ds $m $lo $((lo+100)) 20 all runs_lib
done; done; done
