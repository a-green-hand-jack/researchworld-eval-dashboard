#!/bin/sh
# Regenerate every delivered figure/table from the canonical result files. Usage: sh make_all.sh <results_dir> <outdir>
R=$1; O=$2; cd "$(dirname "$0")"
python3 fig2_errcurve.py $R $O
for s in ollb1 mteb; do
  python3 fig3_selector_predictor.py $R $O $s
  python3 fig5_calibration.py $R $O $s
  python3 figA1_coverage_k.py $R $O $s
done
python3 fig4_synth.py $R $O
python3 tab1_conditions.py $R $O
python3 tab2_history.py $R $O
python3 tab3_kstar.py $R $O
python3 tab4_design_vs_predictor.py $R $O
python3 tab5_fixed_codesign.py $R $O
python3 captions.py $R $O
