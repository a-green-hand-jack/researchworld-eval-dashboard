#!/bin/sh
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONWARNINGS=ignore
cd /hutian/repo
python3 -u src/run_meta.py --board olb2_sub --split lofo --kfold 10 --max_test 600 > logs/meta_olb2_sub_lofo.log 2>&1
python3 -u src/run_meta.py --board olb2_sub --split temporal --max_test 300 > logs/meta_olb2_sub_temporal.log 2>&1
