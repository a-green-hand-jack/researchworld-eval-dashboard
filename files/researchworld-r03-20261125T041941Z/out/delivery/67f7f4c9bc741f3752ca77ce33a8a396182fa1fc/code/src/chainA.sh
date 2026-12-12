#!/bin/sh
# main-run analysis over every board: floor records -> skill / contrasts / protocol gap -> validity -> figtab export -> H2 summary
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONWARNINGS=ignore
cd "$(dirname "$0")/.."
S=src
set -e
python3 -u $S/floor_same.py
python3 -u $S/analyze.py --B 2000
python3 -u $S/analyze_validity.py
python3 -u $S/export_figtab.py
python3 -u $S/summarize_h2.py
