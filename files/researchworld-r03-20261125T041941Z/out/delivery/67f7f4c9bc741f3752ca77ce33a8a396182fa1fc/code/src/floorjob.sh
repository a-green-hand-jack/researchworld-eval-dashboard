#!/bin/sh
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONWARNINGS=ignore
cd /hutian/repo
n=$1
args=$(awk -v n=$n '$1==n{$1="";print}' src/suite.txt)
python3 -u src/run_floor.py $args --out results/raw > logs/floorcells_$n.log 2>&1
