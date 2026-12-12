#!/usr/bin/env bash
# Run from the directory containing audit/. Existing data should be in DATA (outside git).
set -euo pipefail
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
OUT=${1:-reproduced}
DATA=${2:-raw_chaosnli}
JOBS=${JOBS:-1} # increase only if ~3 GiB per worker is available for matched diagnostics
python -m audit.radial --out "$OUT/radial"
python -m audit.radial_exports --out "$OUT/radial"
python -m audit.factorial --stage pilot --jobs "$JOBS" --out "$OUT/pilot"
python -m audit.matched --pilot-oracles --out "$OUT/pilot"
python -m audit.finite_summary --plan --source "$OUT/pilot" --sizes "$OUT/pilot/pilot-oracles.json" --out "$OUT/recomputed-counts.json"
python -m audit.factorial --stage final --jobs "$JOBS" --counts audit/final_counts.json --out "$OUT/factorial"
python -m audit.finite_summary --source "$OUT/factorial" --sizes audit/final_counts.json --out "$OUT/finite_summary"
python -m audit.matched --jobs "$JOBS" --out "$OUT/matched"
python -m audit.quadrature_check --source "$OUT/matched" --out "$OUT/matched_2d_check.jsonl"
python -m audit.chaos --download --fetch-only --data "$DATA" --out "$OUT/chaos"
python -m audit.chaos --data "$DATA" --out "$OUT/chaos" --jobs "$JOBS"
python -m audit.chaos_summary --source "$OUT/chaos" --out "$OUT/chaos_summary"
python -m audit.verify --results "$OUT" --data "$DATA"
if [[ ${SENSITIVITY:-1} == 1 ]]; then
  python -m audit.factorial --stage final --weighted-hpd --jobs "$JOBS" --counts audit/final_counts.json --out "$OUT/weighted_factorial"
  python -m audit.weighted_summary --base "$OUT/factorial" --weighted "$OUT/weighted_factorial" --out "$OUT/weighted_factorial_summary"
  python -m audit.matched --weighted-hpd --cell 3 4 5 --cell 5 4 5 --jobs "$JOBS" --out "$OUT/weighted_matched"
  python -m audit.quadrature_check --source "$OUT/weighted_matched" --out "$OUT/weighted_matched_2d_check.jsonl"
  python -m audit.verify --results "$OUT" --weighted
fi
if [[ ${SIZING_RUN:-0} == 1 ]]; then
  python -m audit.matched --sizing --jobs "$JOBS" --out "$OUT/matched_precision_pilot"
fi
