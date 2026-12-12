#!/bin/bash
# History-only k_q (experiment-repo#7, F2) -> results/kcv_*.csv: real matrices (src/kcv_real.py in /hutian/data/kcvreal, against the outer curves in /hutian/data/sum) and the
# simulation coverage (src/kcv_sim.py in /hutian/data/kcvsim). usage: bash scripts/build_kcv_results.sh [OUT=results]
set -e
OUT=${1:-results}; S=${SUM:-/hutian/data/sum}; KR=${KCVREAL:-/hutian/data/kcvreal}; KS=${KCVSIM:-/hutian/data/kcvsim}
python3 -W ignore -m src.export_kcv $OUT $KR $S block60=block60_family helm_mmlu=helm_family block40=block40_family eng_v2=eng_v2_family lite28=lite28_family olb12=olb12_family olb2=olb2_family olb1=olb1_family
python3 -W ignore -m src.kcv_sim_summary $KS $OUT > /dev/null
echo "wrote kcv_real_curve.csv kcv_real_kq.csv kcv_vs_outer.csv kcv_sim_coverage.csv kcv_sim_curve_bias.csv in $OUT"
