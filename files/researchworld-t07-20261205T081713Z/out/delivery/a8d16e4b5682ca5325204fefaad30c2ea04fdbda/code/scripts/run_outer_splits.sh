#!/bin/bash
# Exploratory outer runs: source cuts (30/70 %), equal-source-count variants (30 % random subset of the 50/70 % cuts), interpolation (split seed 0).
# Configurations are those selected by the tuning inside each split (results/selected_n50_<split>.json); equal-count variants use the full cut's selection.
# usage: run_outer_splits.sh PAR
cd /hutian/repo; export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
PAR=${1:-4}; mkdir -p logs
B="mmlu_pro bbh ifeval openllm_math musr gpqa arc_challenge commonsense gsm legalbench math med_qa mmlu"
for b in $B; do
  for s in extrap_c30 extrap_c70 interpolation; do echo "python3 -u scripts/run_outer.py --bench $b --split $s >> logs/outer_${b}_$s.log 2>&1"; done
  echo "python3 -u scripts/run_outer.py --bench $b --split extrap_c70_k30 --sel_split extrap_c70 >> logs/outer_${b}_c70k30.log 2>&1"
  echo "python3 -u scripts/run_outer.py --bench $b --split extrap_c50_k30 --sel_split extrapolation >> logs/outer_${b}_c50k30.log 2>&1"
done > /tmp/cmds_splits.txt
xargs -P $PAR -I{} bash -c "{}" < /tmp/cmds_splits.txt
