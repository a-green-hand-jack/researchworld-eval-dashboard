#!/bin/sh
# usage: src/ccrun.sh <suite name>   e.g. mteb_eng_lofo.  Rerun of a headline run (arguments of src/suite.txt, identical rng stream, hence identical records) with --tag _cc --save_draws 1:
# the run meta then records the exact z-scale of every fold and the predictions / masks of every random draw are kept (key random#<draw>),
# which analyze_commoncells.py needs (the common-cell contrast of the design against the mean over the 5 random draws, as in the headline contrasts).
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONWARNINGS=ignore
cd "$(dirname "$0")/.."
n=$1
args=$(awk -v n=$n '$1==n{$1="";print}' src/suite.txt)
exec python3 -u src/run_experiment.py $args --tag _cc --save_draws 1 > logs/cc_run_$n.log 2>&1
