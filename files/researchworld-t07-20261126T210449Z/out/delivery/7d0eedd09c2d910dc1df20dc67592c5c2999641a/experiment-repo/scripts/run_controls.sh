#!/bin/sh
# Source-count controls (thin_top, thin_rand): all estimators, same budgets/draws as the main run, plus rho^2.
# usage: scripts/run_controls.sh BENCH TAG REGIMES      e.g. scripts/run_controls.sh bbh bbh thin_top,thin_rand
cd "$(dirname "$0")/../src" && python3 -u -m bp.run "$1" ../results/raw/thin_$2.parquet --regimes $3 --budgets 10,25,50,100,200 --draws 100 \
 && python3 -u -m bp.rho2 "$1" ../results/raw/rho2_thin_$2.parquet --regimes $3
