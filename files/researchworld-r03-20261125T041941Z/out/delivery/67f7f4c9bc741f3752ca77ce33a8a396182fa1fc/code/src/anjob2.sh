#!/bin/sh
# skill/contrast tables (with randens + adaptive records) -> figtab export -> shift summary
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONWARNINGS=ignore
cd /hutian/repo
python3 -u src/analyze.py --B 2000 > logs/an_main2.log 2>&1 && python3 src/summarize_stopping_shift.py >> logs/an_main2.log 2>&1 && python3 src/export_figtab.py >> logs/an_main2.log 2>&1
