#!/bin/bash
# usage: code/experiments/run_p3r_all.sh PROCS D kappa...   (P3 follow-up, docs/P3_PREREGISTRATION_2.md; D in 3, 5, 10; writes results/size/P3R_D<D>_k<kappa>.parquet, skips finished)
P=$1; D=$2; shift; shift
mkdir -p results/size
for k in "$@"; do
  out=results/size/P3R_D${D}_k${k}.parquet; [ -f $out ] && continue
  if [ $D = 5 ]; then cell=kappa$k; else cell=D${D}_n500_k$k; fi
  python3 -u code/experiments/run_p3r.py $out --cell $cell --reps 100 --npts 40 --procs $P --N 100000
done
