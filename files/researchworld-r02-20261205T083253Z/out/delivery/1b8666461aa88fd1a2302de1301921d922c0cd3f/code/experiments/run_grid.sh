#!/bin/bash
# usage: code/experiments/run_grid.sh PROCS REPS cell1 cell2 ...   (skips finished cells)
P=$1; R=$2; shift 2
mkdir -p results/synth
for c in "$@"; do
  [ -f results/synth/${c}_cfg.json ] && continue
  python3 -u code/experiments/run_synth.py results/synth/$c --cell $c --reps $R --procs $P
done
