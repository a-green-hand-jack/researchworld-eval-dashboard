#!/bin/sh
# Draw every figure and table whose input exists. Run from the repository root.
# RESULTS = directory of experiment-repo's result files (default: results).
# Headline grid (72 configurations) goes to figures/ and tables/; the 60-configuration grid, when
# $RESULTS/grid60 exists, is drawn from the same scripts into figures/grid60/ and tables/grid60/.
set -e
RESULTS=${RESULTS:-results}
python3 -I tables/src/tab1_setup.py "$RESULTS/pool.json" "$RESULTS/pilot.json" "$RESULTS/setup.json" tables/tab1_setup.tex
python3 -I figures/src/figA2_synth_prediction.py "$RESULTS/synth_gap.csv" figures/figA2_synth_prediction.pdf
python3 -I figures/src/figA1_leakage.py "$RESULTS/leakage.csv" figures/figA1_leakage.pdf
python3 -I figures/src/figA4_leak_vs_gap.py "$RESULTS/leak_vs_gap.csv" figures/figA4_leak_vs_gap.pdf
python3 -I figures/src/figA5_shift.py "$RESULTS/shift.csv" figures/figA5_shift.pdf

# one grid: draw_grid DIR FIGDIR TABDIR FITTED_CALIBRATION_MODEL [GAP_60_FOR_DASHED_LINES]
draw_grid() {
  D=$1; F=$2; T=$3; FM=$4; G60=$5
  mkdir -p "$F" "$T"
  python3 -I figures/src/fig1_gap.py "$D/gap.csv" "$F/fig1_gap.pdf" confirm $G60
  python3 -I figures/src/fig2_prediction.py "$D/gap_pred.csv" "$F/fig2_prediction.pdf"
  python3 -I figures/src/figA6_calibration.py "$RESULTS/gap_pred.csv" "$RESULTS/calib.csv" "$F/figA6_calibration.pdf" "$FM"
  python3 -I figures/src/fig3_oc.py "$D/oc.csv" "$D/decisions.csv" "$F/fig3_oc.pdf"
  python3 -I figures/src/fig4_coverage.py "$D/methods.csv" "$F/fig4_coverage.pdf"
  python3 -I figures/src/fig5_reserve.py "$D/reserve.csv" "$F/fig5_reserve.pdf"
  python3 -I tables/src/tabA1_decisions.py "$D/decisions.csv" "$T/tabA1_decisions.tex"
}
G60=; [ -f "$RESULTS/grid60/gap.csv" ] && G60="$RESULTS/grid60/gap.csv"
draw_grid "$RESULTS" figures tables fitted_dev72 "$G60"
[ -f "$RESULTS/adaptive/methods_byK.csv" ] && python3 -I tables/src/tabA3_adaptive.py "$RESULTS/adaptive/methods_byK.csv" "$RESULTS/adaptive/gap.csv" tables/tabA3_adaptive.tex
python3 -I tables/src/tab2_methods.py "$RESULTS/methods.csv" "$RESULTS/r5p/methods.csv" "$RESULTS/setup.json" tables/tab2_methods.tex main "$RESULTS/r6_check.json"
python3 -I tables/src/tab2_methods.py "$RESULTS/methods.csv" "$RESULTS/r5p/methods.csv" "$RESULTS/setup.json" tables/tabA2_methods_full.tex full "$RESULTS/r6_check.json"
if [ -f "$RESULTS/grid60/methods.csv" ]; then
  draw_grid "$RESULTS/grid60" figures/grid60 tables/grid60 fitted_dev60 ""
  python3 -I tables/src/tab2_methods.py "$RESULTS/grid60/methods.csv" "$RESULTS/r5p/methods.csv" "$RESULTS/setup.json" tables/grid60/tab2_methods.tex main "$RESULTS/r6_check.json"
fi
