#!/bin/bash
# usage: code/experiments/run_eps_sens.sh PROCS REPS   (C3 zero-replacement sensitivity: same cells/seeds as results/synth/<cell>, other eps)
P=$1; R=$2; mkdir -p results/synth_eps
for c in count20 count50; do for e in 1e-6 1e-2 1e-1; do
  [ -f results/synth_eps/${c}_eps${e}_cfg.json ] && continue
  python3 -u code/experiments/run_synth.py results/synth_eps/${c}_eps${e} --cell $c --reps $R --procs $P --eps $e
done; done
