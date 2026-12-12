#!/bin/bash
# usage: launch_benchpred_cuts.sh RUNS PAR PROCS TIMEOUT
# Exploratory (Fig 1, gap by construction): the cheap benchpred methods on the source cuts c30 / c70 (the c50 cut is the confirmatory extrapolation split).
# Not run: bbh, mmlu_pro (size), the slow and IRT methods.  Results resume from per-seed checkpoints (results/benchpred_fast/ckpt).
R=${1:-30}; PAR=${2:-2}; PROCS=${3:-2}; TO=${4:-900}
M=random_sampling,aipw,random_sampling_and_learn,lasso,anchor_points_weighted,anchor_points_predictor
cd /hutian/repo; export PYTHONUNBUFFERED=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
for b in ifeval openllm_math musr arc_challenge gpqa commonsense gsm legalbench math med_qa mmlu; do
 for s in extrap_c30 extrap_c70; do echo "$b $s"; done
done | xargs -P $PAR -L 1 bash -c 'python3 -u scripts/run_benchpred.py --bench $0 --split $1 --runs '$R' --procs '$PROCS' --timeout '$TO' --methods '$M' --out results/benchpred_fast 2>&1 | tr "\r" "\n" | grep -E "MAE|rror|Traceback" >> logs/bp_cuts.log'
