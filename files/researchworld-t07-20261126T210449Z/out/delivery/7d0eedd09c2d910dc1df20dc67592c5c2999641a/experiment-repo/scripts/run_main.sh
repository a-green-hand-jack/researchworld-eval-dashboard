#!/bin/sh
# Main run for one benchmark: 15 estimators x regimes R0, R1 (top 5/10/20%), R2 (ten blocks), R3 x n in {10,25,50,100,200} x 100 draws, then the rho^2 and ceiling tables.
# usage: scripts/run_main.sh BENCH   (from the repo root; writes results/raw/BENCH*.parquet, rho2_BENCH, ceil_BENCH)
# The source-count controls (thin_top, thin_rand) are separate: scripts/run_controls.sh.
set -e
R=r1_10,r0,r2,r1_5,r1_20,r3
cd "$(dirname "$0")/../src"; mkdir -p ../results/raw
python3 -u -m bp.run "$1" ../results/raw/$1.parquet --regimes $R --budgets 10,25,50,100,200 --draws 100
python3 -u -m bp.rho2 "$1" ../results/raw/rho2_$1.parquet --regimes $R
python3 -u -m bp.ceiling "$1" ../results/raw/ceil_$1.parquet --regimes $R
