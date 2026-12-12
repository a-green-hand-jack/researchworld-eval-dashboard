#!/bin/bash
# usage: code/experiments/run_size_all.sh PROCS cell...   (C2 size runs; skips finished)
P=$1; shift
mkdir -p results/size
for c in "$@"; do
  [ -f results/size/${c}.parquet ] && continue
  python3 -u code/experiments/run_size.py results/size/$c.parquet --cell $c --reps 40 --npts 60 --procs $P --N 50000
done
