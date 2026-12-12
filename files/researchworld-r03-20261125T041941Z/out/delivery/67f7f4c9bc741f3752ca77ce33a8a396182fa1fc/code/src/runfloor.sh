#!/bin/sh
# usage: src/runfloor.sh   -> k=N floor for every suite.txt run whose meta.json exists and whose floor file does not
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONWARNINGS=ignore
cd "$(dirname "$0")/.."
while read n args; do
  b=$(echo "$args" | sed -E 's/.*--board ([^ ]+).*/\1/'); s=$(echo "$args" | sed -E 's/.*--split ([^ ]+).*/\1/')
  f=results/raw/${b}__${s}__z
  if [ -f $f.meta.json ] && [ ! -f ${f}_floor.records.parquet ]; then python3 src/run_floor.py $args > logs/floor_$n.log 2>&1; fi
done < src/suite.txt
