#!/bin/sh
# floor records (incl. native fill) -> skill/contrast tables -> figtab export
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONWARNINGS=ignore
cd /hutian/repo
python3 -u src/floor_same.py > logs/an_main_floorsame.log 2>&1 && python3 -u src/analyze.py --B 2000 >> logs/an_main_floorsame.log 2>&1 && python3 src/export_figtab.py >> logs/an_main_floorsame.log 2>&1
