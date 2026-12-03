#!/bin/sh
# Tier-2 sensitivity (post hoc, PREREG amendment 5): Neyman-type allocation fitted on the sources only, regimes r1_10 and r0; usage: scripts/run_neyman.sh BENCH
mkdir -p "$(dirname "$0")/../results/raw_ney"
M=rand_mean,pre:s,pre:sf,reg:s,reg:sf,post:s,postiso:s,ney:s,ney:sf,neyiso:s,neyiso:sf
cd "$(dirname "$0")/../src" && python3 -u -m bp.run "$1" ../results/raw_ney/ney_$1.parquet --regimes r1_10,r0 --budgets 25,50,100,200 --draws 100 --methods $M
