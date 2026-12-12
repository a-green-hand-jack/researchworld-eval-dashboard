#!/usr/bin/env bash
# Reproduce sequentially on CPU, or use the individual module commands for parallel units.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMBA_NUM_THREADS=1 BLIS_NUM_THREADS=1
usage() {
  printf 'Usage: %s RAW_DIRECTORY NEW_WORK_DIRECTORY {locked|refit|fresh}\n' "$0" >&2
  printf '  locked = archived fits and timing/calibration locks; re-run all outcomes\n  refit = refit from source and verify both locks; re-run all outcomes\n  fresh = refit and recompute the timing/cohort and threshold locks before the test\n' >&2
  exit 2
}
[[ $# == 3 ]] || usage
raw=$(realpath -m -- "$1"); work=$(realpath -m -- "$2"); mode=$3
cd "$here"
case "$mode" in locked|refit|fresh) ;; *) usage;; esac
if [[ -e "$work/cohorts.json" ]]; then
  printf 'A new work directory is required; use individual modules for a staged resume.\n' >&2
  exit 2
fi
cells=(german:rf_prob german:boost_raw acs:rf_prob acs:boost_raw acs:mlp_raw)
all=("${cells[@]}" acs:boost_prob)
python -m shap_audit.selftest
python -u -m shap_audit.cohorts --raw "$raw" --work "$work" --fetch
mkdir -p "$work/results"
if [[ "$mode" == 'locked' ]]; then
  for cell in "${all[@]}"; do
    data=${cell%:*}; m=${cell#*:}
    cp "results/manifests/fixed_models/$data/$m.joblib" "$work/$data/"
    cp "results/manifests/$data/$m.fit.json" "$work/$data/"
  done
else
  python -u -m shap_audit.models --work "$work"
fi
if [[ "$mode" == 'fresh' ]]; then
  for cell in "${all[@]}"; do
    python -u -m shap_audit.evaluate both --work "$work" --stage pilot --dataset "${cell%:*}" --model "${cell#*:}"
  done
  python -u -m shap_audit.pretest --work "$work"
else
  python - "$work" <<'PY'
from pathlib import Path
from sys import argv
from shap_audit.design import read_json,sha256
assert sha256(Path(argv[1])/'cohorts.json') == read_json('results/pretest_lock.json')['cohort_manifest_sha256']
PY
  cp results/pretest_lock.json "$work/results/"
  if [[ "$mode" == 'refit' ]]; then
    python -m shap_audit.verify_refit --work "$work" --archive results/manifests/fixed_models --lock results/pretest_lock.json
  fi
fi
for cell in "${cells[@]}"; do
  python -u -m shap_audit.evaluate attempts --work "$work" --stage cal --dataset "${cell%:*}" --model "${cell#*:}"
done
python -u -m shap_audit.calibrate --work "$work"
if [[ "$mode" != 'fresh' ]]; then
  # This compares actual recalibrated thresholds before any held-out algorithm is evaluated.
  cmp results/policy_lock.json "$work/results/policy_lock.json"
fi
for cell in "${cells[@]}"; do
  python -u -m shap_audit.evaluate both --work "$work" --stage test --dataset "${cell%:*}" --model "${cell#*:}"
done
python -u -m shap_audit.evaluate both --work "$work" --stage scale --dataset acs --model boost_prob
python -u -m shap_audit.summarize --work "$work"
