#!/bin/sh
# Regenerate every delivered figure/table from the released result data.
# usage: ./run_all.sh DATA_DIR OUT_DIR   (DATA_DIR = assets of experiment-repo release data-v0.2; RELEASE_TAG env names it in the provenance)
set -e
DATA=${1:-/hutian/data/v02}; OUT=${2:-out}
mkdir -p "$OUT"
for f in fig1_ratio_vs_n fig2_account figA1_diagnostic figA2_source_controls fig3_intervals_ranking; do
  python3 -I src/$f.py "$DATA" "$OUT/${f}.pdf"
  python3 -I src/check_pdf.py "$OUT/${f}.pdf"
done
python3 -I src/tables_primary.py "$DATA" "$OUT/tables"
python3 -I src/tables_ablation.py "$DATA" "$OUT/tables"
python3 -I src/tables_contrasts.py "$DATA" "$OUT/tables"
