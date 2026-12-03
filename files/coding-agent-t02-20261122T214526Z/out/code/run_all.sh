#!/bin/bash
# Reproduces every result file, table, figure and the paper. Expected wall time on a 4-core CPU quota: see README.md.
# Usage: bash run_all.sh   (from the repository root; needs ./.venv, see README)
set -e
cd "$(dirname "$0")/code"
PY=../.venv/bin/python
$PY test_model.py
for e in e1_width_data e2_lr_wd e3_capacity e4_scope e5_ref_replicates; do
  $PY run_grid.py $e --workers 4
done
$PY analyse_e1.py; $PY analyse_e1_extra.py; $PY analyse_e2.py; $PY analyse_e3.py; $PY analyse_e4.py; $PY analyse_e5.py
$PY make_numbers.py; $PY make_tables.py; $PY make_figures.py
cd ../paper && latexmk -pdf -interaction=nonstopmode main.tex
