#!/bin/sh
# Full reproduction (CPU, 4 cores): ~1.2 h wall-clock in total. Run from /work with the venv at /work/venv.
set -e
PY=/work/venv/bin/python
sh code/get_data.sh /work/data_raw
$PY -I code/tests.py                                  # 33 s  -> results/tests.txt
$PY -I code/dev_tune.py; $PY -I code/dev_tune2.py     # ~4 min -> results/dev/*; $PY -I code/dev_analyse.py -> results/dev_summary.csv
$PY -I code/run_grid.py results/main 10 20 --procs 4  # ~35 min -> results/main/raw (660 files)
$PY -I code/aggregate.py results/main                 # 35 s -> split_level.csv, summary.csv
$PY -I code/ablate.py                                 # ~15 min + ~3 min -> results/ablate/raw (1600 files)
$PY -I code/shiftsweep.py                             # ~15 min -> results/shift/raw (390 files)
$PY -I code/floor_analysis.py                         # ~2 min -> results/floor.csv
$PY -I code/aggregate_extra.py                        # -> ablate_summary.csv, shift_summary.csv
$PY -I code/contrast.py                               # -> contrasts.csv
$PY -I code/make_tables.py && $PY -I code/make_numbers.py && $PY -I code/make_figs.py results/main paper/figs && $PY -I code/make_appendix.py
$PY -I code/check_macros.py
cd paper && latexmk -pdf -interaction=nonstopmode main.tex
