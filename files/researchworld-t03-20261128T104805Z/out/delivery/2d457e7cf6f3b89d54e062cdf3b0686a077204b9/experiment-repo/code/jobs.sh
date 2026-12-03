#!/bin/bash
# One cell of the Tier 1 grid, log-odds output unless OUTPUT=prob.
# Usage: bash code/jobs.sh DATASET MODEL [SEED] [OUTPUT]
#   e.g. bash code/jobs.sh german MLP 0      bash code/jobs.sh acs GBDT 0 prob
# Other cells pass run_cell options in EXTRA, with TAG naming the log:
#   EXTRA="--d 40 --budgets 1024 2048" TAG=_d40 bash code/jobs.sh arrhythmia LR 0
#   EXTRA="--reruns 200 --instances ... --arms covert_unbiased --skip_default --out ../results/..." TAG=_r200 bash code/jobs.sh german GBDT 0
# German MLP (d = 20 > ENUM_MAX_D) needs the converged reference first: reference.py runs it, validated on
# 20 instances against chunked enumeration, unless the reference file already exists.
# The body is a function so bash parses all of it before running any of it: bash reads a script as it
# goes, so an edit to a file while a job runs made that job fail (job-b9a07d8ddc). Replace this file by
# renaming a new one over it, never by writing it in place.
set -e
main() {
  DATASET=$1; MODEL=$2; SEED=${3:-0}; OUTPUT=${4:-logodds}
  EXTRA=${EXTRA:-}; TAG=${TAG:-}
  cd "$(dirname "$0")"
  export PYTHONWARNINGS=ignore
  LOG=../results/logs
  mkdir -p $LOG
  if [ "$MODEL" = "MLP" ] && [ "$DATASET" = "german" ] && [ ! -f ../results/reference_german_MLP_s$SEED.npz ]; then
    python reference.py --dataset german --model MLP --seed $SEED --n_inst 100 --validate 20 \
      > $LOG/ref_german_MLP_s$SEED.log 2>&1
  fi
  python run_cell.py --dataset $DATASET --model $MODEL --seed $SEED --n_inst 100 --reruns 20 --output $OUTPUT \
    $EXTRA > $LOG/${DATASET}${TAG}_${MODEL}_s${SEED}_${OUTPUT}.log 2>&1
  echo CELL_DONE $DATASET $MODEL $SEED $OUTPUT
}
main "$@"
