#!/bin/bash
# Rank ablation (fixed-target protocol): the factor-model rank fixed at r instead of chosen by inner cross-validation.
cd "$(dirname "$0")/.."
R="python3 -u code/run_experiment.py"
for s in mteb_eng2 mteb_fra mteb_rus; do for r in 1 2 3 5; do
  ht-resource run local-compute --cpus 1 --memory 4000 --note "rk$r-$s" -- bash -c "export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1; $R $s --protocol family --target-frac 0.3 --rank $r --selectors random,medoid,fa_opt,emp --predictors fa --tag ft30rk$r > results/logs/$s-rank$r.log 2>&1" > /dev/null
done; done
