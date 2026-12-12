#!/bin/bash
# Pseudo-frontier tuning (sources only) for the exploratory splits: gap by construction (source cut 30/70%) and interpolation.
# usage: run_tune_splits.sh PAR
cd /hutian/repo; export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
PAR=${1:-8}
for s in extrap_c30 extrap_c70 interpolation; do for b in bbh mmlu_pro ifeval openllm_math musr gpqa arc_challenge commonsense gsm legalbench math med_qa mmlu; do echo "$b $s"; done; done |
 xargs -P $PAR -L 1 bash -c 'python3 -u scripts/tune_inner.py --bench $0 --split $1 --n 50 >> logs/tune_$0_$1.log 2>&1'
for s in extrap_c30 extrap_c70 interpolation; do python3 scripts/select_configs.py 50 $s; done
