#!/usr/bin/env bash
# From analysis/: use one BLAS/OpenMP thread per worker to match the audit.
set -euo pipefail
stage=${1:?Usage: run_matrix.sh pilot|test|timing [parallel_workers]}
workers=${2:-1}
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1
export PYTHONUNBUFFERED=1
case "$stage" in
  pilot|timing)
    for spec in 'german rf' 'german boost' 'acs rf' 'acs boost' 'acs mlp' 'acs boost_probability'; do
      printf '%s\n' "$spec"
    done | xargs -P "$workers" -n 2 bash -eu -c '
      if [[ "$0" == pilot ]]; then python -m shapstudy.pilot --dataset "$1" --model "$2";
      else python -m shapstudy.run timing --dataset "$1" --model "$2"; fi' "$stage"
    ;;
  test)
    for spec in 'german rf 2' 'german boost 2' 'acs rf 4' 'acs boost 4' 'acs mlp 4' 'acs boost_probability 2'; do
      read -r d m count <<< "$spec"
      for ((i=0;i<count;i++)); do printf '%s %s %s %s\n' "$d" "$m" "$i" "$count"; done
    done | xargs -P "$workers" -n 4 bash -eu -c 'python -m shapstudy.run test --dataset "$0" --model "$1" --part "$2" --parts "$3"'
    ;;
  *) echo 'stage must be pilot, test or timing' >&2; exit 2 ;;
esac
