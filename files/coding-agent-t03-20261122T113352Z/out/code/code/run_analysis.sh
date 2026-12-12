#!/bin/bash
# Re-creates every derived table, figure and number macro from results/runs (about 10 min on 1 core). Run from /work.
set -e
cd /work
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
PY=".venv/bin/python -I"
$PY code/an_cells.py          # results/derived/cells.csv, inst.pkl
$PY code/an_extra.py          # extra.csv, cstar.csv, runsplit.csv   (post hoc secondary metrics)
$PY code/an_hyp.py            # h1..h6, e1, e2, misc, hyp.json
$PY code/an_lev.py            # e4_lev.csv, e4_summary.json         (needs the `lev` runs)
$PY code/make_figs.py         # paper/figs/*.pdf
$PY code/make_tex.py          # paper/gen/numbers.tex, tab_*.tex
$PY code/make_checklist.py    # paper/checklist_body.tex
cd paper && latexmk -pdf -interaction=nonstopmode main.tex
