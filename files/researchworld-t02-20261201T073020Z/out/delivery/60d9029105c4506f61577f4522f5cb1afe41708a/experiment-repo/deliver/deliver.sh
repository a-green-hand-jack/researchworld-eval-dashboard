#!/usr/bin/env bash
# usage: bash deliver/deliver.sh PAPER_REPO_CLONE [TABLES_DIR=tables]
# Copies code and the delivered results into paper-repo's code/ and results/ (then commit+push there).
# Run after `bash reproduce.sh` has produced TABLES_DIR from the complete sweeps.
set -euo pipefail
P=$1; T=${2:-tables}
mkdir -p $P/code $P/results/c0/raw
for d in grok analysis manifests prereg; do rm -rf $P/code/$d; rsync -a --exclude __pycache__ $d $P/code/; done
cp reproduce.sh README.md $P/code/
cp deliver/results_README.md $P/results/README.md
cp deliver/c0_README.md $P/results/c0/README.md
cp $T/c0_runs.csv $P/results/c0/c0_runs.csv
cp results/c0/*.npz $P/results/c0/raw/
# final-pass tables: per-run table, per-arm tables (per-cell and per-run), claim tests
cp $T/runs.csv $P/results/; cp tables/README.md $P/code/tables_schema.md
for a in std53 std53_pass1 p43 ws claims; do rm -rf $P/results/$a; rsync -a $T/$a $P/results/; done
[ -f $T/c11fine/runs.csv ] && { mkdir -p $P/results/c11fine; cp $T/c11fine/runs.csv $P/results/c11fine/runs.csv; }
rm -rf $P/results/power; mkdir -p $P/results/power; cp results/power/synth_check* $P/results/power/
# raw per-batch trajectories (npz) of every sweep that the tables are computed from
for s in pilot1 pilot2 main1 tier1b tier1c c11 c11fine; do mkdir -p $P/results/raw/$s; cp results/$s/*.npz $P/results/raw/$s/; done
