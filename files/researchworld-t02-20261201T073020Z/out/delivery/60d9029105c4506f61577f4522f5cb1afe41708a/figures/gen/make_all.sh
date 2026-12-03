#!/bin/sh
# Regenerate every figure and table of the paper from the delivered results.
# usage (from the root of paper-repo): sh figures/gen/make_all.sh [RESULTS_DIR=results] [OUT_ROOT=.]
# writes OUT_ROOT/figures/*.pdf, OUT_ROOT/figures/*.log.json, OUT_ROOT/tables/*.tex, OUT_ROOT/tables/*.log.json.
# Needs Python 3.11, matplotlib 3.11, numpy, pandas, scipy.  About 1 min on one CPU.
set -e
export PYTHONDONTWRITEBYTECODE=1
G=$(dirname "$0"); R=${1:-results}; O=${2:-.}
F=$O/figures; T=$O/tables
mkdir -p "$F" "$T"
# figures
python -I $G/f1_c0.py $R/c0 $F/f1.pdf
python -I $G/f2_regime_map.py $R/std53/regime_counts.csv $F/f2.pdf --M $R/std53/M.csv --edge $R/std53/edge.csv --boundary $R/std53/boundary_n_hi.csv
python -I $G/f2_regime_map.py $R/ws/regime_counts.csv $F/f2_ws.pdf --M $R/ws/M.csv --edge $R/ws/edge.csv --boundary $R/ws/boundary_n_hi.csv
python -I $G/f2_regime_map.py $R/p43/regime_counts.csv $F/f2_p43.pdf --M $R/p43/M.csv --edge $R/p43/edge.csv --boundary $R/p43/boundary_n_hi.csv
python -I $G/f3_capacity_edge.py $R/std53 $F/f3.pdf
python -I $G/f4_delay_width.py $F/f4.pdf --n 1264,1404,1545 --row standard=$R/std53/delay.csv --row width-stable=$R/ws/delay.csv
python -I $G/f4_delay_width.py $F/f4_p43.pdf --n 924,1109,1294 --row p43=$R/p43/delay.csv
python -I $G/f_slopes.py $R/claims/claims_v2b.json $F/f4b.pdf $R/claims/claims_v2c.json
python -I $G/f_c11.py $R/claims/claims_v2c.json $F/f4c.pdf $( [ -f $R/claims/c11_time_exponents_fine.json ] && echo --bounds $R/claims/c11_time_exponents_fine.json )
python -I $G/f5_delay_theta.py $R/std53/delay.csv $F/f5_delay_theta.pdf
# tables
python -I $G/t_c0.py $R/c0/c0_runs.csv $T/c0.tex
python -I $G/t_steptime.py $G/steptime.csv $T/steptime.tex
python -I $G/t2_scorecard.py $R $T/t2.tex
python -I $G/t3_robustness.py $R $T/t3.tex
