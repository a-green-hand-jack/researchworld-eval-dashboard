#!/usr/bin/env bash
# From the analysis source directory: bash reproduce.sh /path/for/replay 4
set -euo pipefail
src=$(cd -- "$(dirname -- "$0")" && pwd)
root=${1:-reproduction}
workers=${2:-4}
mkdir -p "$root"
root=$(cd -- "$root" && pwd)
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
export PYTHONHASHSEED=0
bash "$src/download.sh" "$root/raw"
time python3 "$src/prepare.py" --raw "$root/raw" --out "$root/work"
time python3 "$src/cohort.py" --raw "$root/raw" --work "$root/work"
for cohort in mteb oll; do
  python3 "$src/run.py" "$cohort" --work "$root/work" --out "$root/outputs" --planning
done
python3 "$src/checks.py" --out "$root/outputs"
for cohort in mteb oll mteb_documented mteb_broader mteb_version118 oll_documented oll_broader; do
  python3 -u "$src/run.py" "$cohort" --work "$root/work" --out "$root/outputs" --workers "$workers"
done
python3 -u "$src/summarize.py" --work "$root/work" --outer "$root/outputs" --out "$root/results"
python3 -u "$src/availability.py" --work "$root/work" --outer "$root/outputs" --out "$root/results"
python3 -u "$src/review_supplement.py" --work "$root/work" --results "$root/results"
