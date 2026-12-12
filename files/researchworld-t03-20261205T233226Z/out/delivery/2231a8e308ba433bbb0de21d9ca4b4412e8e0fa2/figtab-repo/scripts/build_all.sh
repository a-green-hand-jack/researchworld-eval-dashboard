#!/bin/sh
# usage: build_all.sh RESULTS_DIR OUT_DIR   (RESULTS_DIR = results/ of paper-repo dev or of experiment-repo main)
# Main text: fig1-fig5, tab_setup (Table 1), tab_cert (Table 3).
# Appendix: figA1_* (budget curves), figA_oppoints_* (Fig 2 variants), figA_plugin_residuals, figA_certificate_*,
#           tab_A2..A9, tab_e7 (Table 4), tab_A7_* (certificate scorers, other schemes and estimators).
set -e
export SOURCE_DATE_EPOCH=1767225600   # fixed PDF dates: rebuilt files are byte-identical when inputs are
R=$1; O=$2; S=$(dirname "$0"); mkdir -p "$O"
P="python3 -I"
SL=$R/setting_level.csv; IL=$R/instance_level.parquet; OP=$R/operating_points_tidy.csv
# ---- main text
$P "$S/fig1_budget_curves.py" "$SL" "$IL" "$O/fig1_budget_curves.pdf"
$P "$S/fig2_operating_points.py" "$SL" "$OP" "$O/fig2_operating_points.pdf"
$P "$S/fig3_plugin.py" "$R" "$O/fig3_plugin.pdf" --resid-out "$O/figA_plugin_residuals.pdf"
$P "$S/fig4_nonadditivity.py" "$R" "$O/fig4_nonadditivity.pdf"
$P "$S/fig5_certificate.py" "$R" "$O/fig5_certificate.pdf"
$P "$S/table1_setup.py" "$R" "$O/tab_setup.tex"
$P "$S/table3_certificate.py" "$R" "$O/tab_cert.tex"
# ---- appendix
for d in german pima acs; do
  for y in reliability share; do $P "$S/figA1_budget_curves.py" "$SL" "$O/figA1_${d}_$y.pdf" --dataset $d --y $y; done
done
for t in 0.9 0.8 0.95; do $P "$S/table_oppoints.py" "$R" "$O" --tau $t; done
$P "$S/fig2_operating_points.py" "$SL" "$OP" "$O/figA_oppoints_conservative.pdf" --col op_ii_budget_conservative
for t in 0.8 0.95; do $P "$S/fig2_operating_points.py" "$SL" "$OP" "$O/figA_oppoints_tau$t.pdf" --tau $t; done
for e in permutation_antithetic kernel_paired_cl; do
  $P "$S/fig2_operating_points.py" "$SL" "$OP" "$O/figA_oppoints_$e.pdf" --est $e
done
$P "$S/table2_estimators.py" "$R" "$O/tab_A3_estimators.tex"
$P "$S/tables_appendix.py" "$R" "$O"
$P "$S/table_validity.py" "$R" "$O"
$P "$S/table_margin_strat.py" "$R" "$O/tab_A6_margin_strat.tex"
for sch in LOMO within_dataset_2fold; do
  $P "$S/table3_certificate.py" "$R" "$O/tab_A7_cert_$sch.tex" --long --scheme $sch
done
for e in perm ks_cl; do $P "$S/fig5_certificate.py" "$R" "$O/figA_certificate_$e.pdf" --est $e; done
$P "$S/table_e7_context.py" "$R" "$O/tab_e7.tex"
python3 -I "$S/make_docs.py" "$R" "$O"
