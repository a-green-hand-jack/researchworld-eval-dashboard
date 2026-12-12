#!/usr/bin/env bash
# Clean replay: data/ is input; work/ holds local preprocessing/model caches.
set -euo pipefail
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 BLIS_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1
here=$(cd -- "$(dirname -- "$0")" && pwd)
cd "$here"
data=${DATA_DIR:-data}
work=${WORK_DIR:-work}
out=${RESULTS_DIR:-replay}
if [[ -e "$out/calibration-lock.json" ]]; then
  printf '%s\n' 'Choose a fresh RESULTS_DIR for replay.' >&2
  exit 1
fi
python3 prepare.py download --data "$data"
python3 prepare.py prepare --data "$data" --prepared "$work"
python3 -m unittest discover -s tests -v
for pair in 'german rf' 'german gb' 'acs rf' 'acs gb' 'acs mlp'; do
  read -r dataset model <<< "$pair"
  python3 -m shap_audit.run pilot --prepared "$work" --out "$out" --dataset "$dataset" --model "$model"
  python3 -m shap_audit.run validate --prepared "$work" --out "$out" --dataset "$dataset" --model "$model"
done
python3 -m shap_audit.run calibrate --prepared "$work" --out "$out"
python3 -m shap_audit.run evaluate --prepared "$work" --out "$out"
for pair in 'german rf' 'german gb' 'acs rf' 'acs gb' 'acs mlp'; do
  read -r dataset model <<< "$pair"
  python3 -m shap_audit.run audit --prepared "$work" --out "$out" --dataset "$dataset" --model "$model"
done
python3 -m shap_audit.run audit --prepared "$work" --out "$out" --dataset acs --model mlp --variant background2
python3 -m shap_audit.run audit --prepared "$work" --out "$out" --dataset acs --model gb --variant probability
for pair in 'german rf' 'german gb' 'acs rf' 'acs gb' 'acs mlp'; do
  read -r dataset model <<< "$pair"
  python3 -m shap_audit.run timing --prepared "$work" --out "$out" --dataset "$dataset" --model "$model"
done
mkdir -p "$out/data-manifests"
cp "$work"/*-manifest.json "$out/data-manifests/"
python3 -m shap_audit.summarize --out "$out"
python3 -m shap_audit.verify --out "$out" --prepared "$work"
