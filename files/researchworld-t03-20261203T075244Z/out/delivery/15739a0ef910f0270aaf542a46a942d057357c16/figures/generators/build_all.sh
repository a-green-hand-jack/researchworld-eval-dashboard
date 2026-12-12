#!/bin/sh
# Rebuild every figure and table of the paper from the delivered results.
# Usage: build_all.sh RESULTS_DIR OUTDIR     (e.g. from figures/generators: sh build_all.sh ../../results ..)
# Needs Python 3 with numpy, pandas, pyarrow, matplotlib. Output file names are those the paper includes.
set -e
R=${1:?results dir}; O=${2:?output dir}
cd "$(dirname "$0")"
mkdir -p "$O"
python3 f1_protocol.py "$O/.f1tmp" && mv "$O/.f1tmp/f1_protocol.pdf" "$O/fig_f1_protocol.pdf" && rmdir "$O/.f1tmp"
python3 f2_reliability_vs_budget.py "$R" "$O/fig_f2_reliability_vs_budget.pdf"
python3 f2_app_models.py "$R" "$O/fig_f2_app_models.pdf"
python3 f3_phase_map.py "$R" "$O/fig_f3_phase_map.pdf"
python3 f4_flip_vs_gap.py "$R" "$O/fig_f4_flip_vs_gap.pdf"
python3 f5_estimators.py "$R" "$O/fig_f5_estimators.pdf" acs_income
for d in pima acs_employment german; do python3 f5_estimators.py "$R" "$O/fig_f5_app_$d.pdf" $d; done
python3 f6_noise_sources.py "$R" "$O/fig_f6_noise_sources.pdf"
python3 f7_equalcost_flags.py "$R" "$O/fig_f7_equalcost_flags.pdf" acs_income
python3 f7_equalcost_flags.py "$R" "$O/fig_f7_app_pima.pdf" pima
python3 f7_app_highdim.py "$R" "$O/fig_f7_app_highdim.pdf"
python3 f8_highd.py "$R" "$O/fig_f8_highd.pdf"
python3 t1_datasets_models.py "$R" "$O/tab_t1_datasets_models.tex"
python3 t2_verdicts.py "$R" "$O/tab_t2_verdicts.tex"
python3 t3_sensitivity.py "$R" "$O/tab_t3_sensitivity.tex"
python3 t4_highd.py "$R" "$O/tab_t4_highd.tex"
