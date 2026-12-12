#!/bin/bash
# Sensitivity (PREREG Addendum 2, "grouping by uploader instead"): the OLB G hold-out with whole uploaders held out instead of family stems.
# <data_dir> is a copy of the OLB data directory whose models.csv has `org` := uploader (matrix_long.parquet, tasks.csv linked). Stage A, then stage B with S0 and S6 (all 50 splits), then aggregation.
# usage: 44_olb_uploader.sh <uploader_data_dir> <work_dir> <out_dir>
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
export MC_KGRID=1,2,3,5,8,13 MC_RANKS=1,2,3,4,6,8,12,16
cd "$(dirname "$0")"
D=$1; W=$2; O=$3; mkdir -p $W $O
LIST=$( for f in 0 1 2 3 4 5 6 7 8 9; do echo "G $f"; done )
echo "$LIST" | xargs -P ${NP:-4} -L 1 sh -c "python3 -u state.py $D $W \$0 \$1"
echo "$LIST" | xargs -P ${NP:-4} -L 1 sh -c "python3 -u 21_eval_ct.py $D $W \$0 \$1 $W/ct S0,S6 ct 50"
python3 24_aggregate_ct.py $D $W/ct $O ct
echo HUTIAN_WAKE: olb uploader done
