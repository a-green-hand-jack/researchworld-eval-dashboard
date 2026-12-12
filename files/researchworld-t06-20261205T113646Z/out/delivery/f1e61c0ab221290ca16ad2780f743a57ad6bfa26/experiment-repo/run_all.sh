#!/usr/bin/env bash
# Run from reproduction/. Plain sequential CPU execution avoids BLAS oversubscription.
set -euo pipefail
D=${1:-data}
W=${2:-work-replay}
if [[ -e "$W" ]]; then echo "Choose a new output directory (already exists: $W)" >&2; exit 1; fi
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
python3 fetch_data.py --data "$D"
for part in 0 1 2 3; do
  python3 -u audit.py --data "$D" --out "$W/audit" --task arena --parts 4 --part "$part"
done
for a in merge-arena mt-core mt-repeat arena-rules mt-rules; do
  python3 -u audit.py --data "$D" --out "$W/audit" --task "$a" --parts "$([[ $a == merge-arena ]] && echo 4 || echo 1)"
done
for mode in arena-random arena-row arena-stratified mt-random mt-question; do
  python3 -u resample.py --data "$D" --out "$W/resample" --task "$mode" --draws 1000
done
python3 -u validate.py --data "$D" --out "$W/validation"
python3 summarize.py --audit "$W/audit" --resample "$W/resample" --out "$W/summary"
python3 diagnostics.py --raw "$W"
for group in audit repeat resample; do
  if [[ $group == repeat ]]; then
    python3 -u verify_run.py --data "$D" --raw "$W" --task "$group"
  else
    python3 -u verify_run.py --data "$D" --raw "$W" --task "$group" --proof
  fi
done
python3 package_results.py pack "$W" "$W/packaged"
python3 package_results.py verify "$W/packaged"
