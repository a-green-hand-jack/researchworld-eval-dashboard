#!/bin/sh
# K7 ablation grid for one benchmark (regimes r1_10 and r0); usage: scripts/run_ablation.sh BENCH   (from the repo root)
M=post:s,post:sd,post:sf,post:sf:10,post:sf:2,postiso:s,postiso:sf,postiso:sf:10,postiso:sf:2,pre:s,pre:s:10,pre:s:2,pre:sd,pre:sf,pre:sf10,pre:sf40,pre:sf:10,pre:sf:2,preiso:s,preiso:sf,preiso:sd,preiso:sf:10,preiso:sf:2,rand_mean,reg:s,reg:sd,reg:sf,reg:sf10,reg:sf40
cd "$(dirname "$0")/../src" && python3 -u -m bp.run "$1" ../results/raw/abl_$1.parquet --regimes r1_10,r0 --budgets 25,50,100,200 --draws 100 --methods $M
