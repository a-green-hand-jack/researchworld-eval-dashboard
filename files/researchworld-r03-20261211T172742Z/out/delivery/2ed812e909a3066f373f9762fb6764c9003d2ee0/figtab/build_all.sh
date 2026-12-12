#!/bin/bash
# usage: ANALYSIS_COMMIT=<sha of experiment-repo> bash figtab/build_all.sh RESULTS_DIR   (repo root as cwd)
set -e
R=${1:?results dir}
python3 -m figtab.make_fig1 "$R" figtab/fig1_error_vs_k.pdf
python3 -m figtab.make_fig2 "$R" figtab/fig2_spectrum.pdf
python3 -m figtab.make_fig3 "$R" figtab/fig3_theory_vs_measurement.pdf
python3 -m figtab.make_fig4 "$R" figtab/fig4_scope_map.pdf
python3 -m figtab.make_fig4 "$R" figtab/fig4_scope_map_mteb.pdf --mteb-only
python3 -m figtab.make_tables "$R" figtab
python3 -m figtab.make_table3 "$R" figtab
python3 -m figtab.make_table_olb "$R" figtab
python3 -m figtab.make_table_inner "$R" figtab
python3 -m figtab.make_table_adaptive "$R" figtab
python3 -m figtab.make_table_rank "$R" figtab
python3 -m figtab.make_table_olb_groups "$R" figtab
python3 -m figtab.make_fig5 "$R" figtab/fig5_excess_pred_vs_meas.pdf
python3 -m figtab.make_fig6 "$R" figtab/fig6_margin_curve.pdf
for f in figtab/fig*.pdf; do python3 -c "from figtab import style; print(style.VENUE['min_pt'])" | xargs -I{} python3 figtab/check_pdf.py $f {} 5.5; done
