#!/bin/sh
# usage: src/rawrun.sh <suite name>   greedy_raw comparator (experiment-repo#13): Aout, greedy_reg and greedy_raw (raw pairwise-complete covariance), fa imputer; random, most_observed and kmedoids are kept in the run only because they consume the shared rng (the Aout and greedy_reg records then equal the headline run exactly, checked on olb_head6). Arguments of src/suite.txt, tag _raw,
# arguments of src/suite.txt, tag _raw, then the common-cell contrast of Aout against greedy_raw and greedy_reg -> results/tables/commoncells_raw_<suite>.csv
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONWARNINGS=ignore
cd "$(dirname "$0")/.."
n=$1
args=$(awk -v n=$n '$1==n{$1="";print}' src/suite.txt)
python3 -u src/run_experiment.py $args --selectors random,most_observed,kmedoids,Aout,greedy_reg,greedy_raw --imputers fa --tag _raw --save_draws 1 > logs/raw_run_$n.log 2>&1 || exit 1
b=$(echo $args | sed 's/.*--board \([a-z0-9_]*\).*/\1/'); s=$(echo $args | sed 's/.*--split \([a-z]*\).*/\1/')
python3 -u src/analyze_commoncells.py --B 2000 --glob "results/raw/${b}__${s}__z_raw.preds.npz" --rival greedy_raw,greedy_reg --imps fa --out results/tables/commoncells_raw_$n.csv > logs/raw_cc_$n.log 2>&1
