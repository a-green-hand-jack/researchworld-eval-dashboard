#!/bin/sh
# tables and statistics from the raw run files (results/*.csv): usage analyze_all.sh [TABLES_DIR=results_tables] [RAWDIR=results]
set -e
T=${1:-results_tables}; R=${2:-results}
python3 scripts/make_results.py $T
python3 analysis/run_analysis.py $T
python3 analysis/r4.py $R $T
python3 analysis/units.py $R $T
python3 analysis/predictors.py $T
python3 analysis/e5.py $R $T
python3 analysis/e6.py $R $T
python3 analysis/e7.py $R $T
python3 analysis/spillover.py $T $T
python3 analysis/r2_ci.py $T
python3 analysis/verdicts.py $T $R
python3 analysis/nsub.py $R $T
python3 analysis/h6.py $T
python3 analysis/helm_all.py $T
RAW=$R python3 scripts/make_results.py $T analysis_meta
python3 analysis/headline.py $T $T/headline.json
