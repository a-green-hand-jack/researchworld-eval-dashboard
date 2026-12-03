#!/bin/sh
# Rebuild every delivered exhibit from results/. Run from the repository root:  sh figtab/make_all.sh
set -e
R=results; F=paper/figures; T=paper/tables
python3 figtab/fig1_setting.py $F/fig1_setting.pdf
python3 figtab/fig2_headroom.py $R $F/fig2_headroom.pdf
python3 figtab/fig3_error_vs_n.py $R $F/fig3_error_vs_n.pdf topk main
python3 figtab/fig4_coverage.py $R $F/fig4_coverage.pdf
python3 figtab/fig3_error_vs_n.py $R $F/fig_app_error_quartile_topk.pdf topk quartile
python3 figtab/fig3_error_vs_n.py $R $F/fig_app_error_quartile_family.pdf family quartile
python3 figtab/table1_main.py $R $T/table1_main.tex main
python3 figtab/table1_main.py $R $T/table_baselines.tex all
python3 figtab/table2_attribution.py $R $T/table2_ablation.tex
python3 figtab/table_per_benchmark.py $R $T/table_per_benchmark.tex
python3 figtab/check_sizes.py $F/fig1_setting.pdf $F/fig2_headroom.pdf $F/fig3_error_vs_n.pdf $F/fig4_coverage.pdf $F/fig_app_error_quartile_topk.pdf $F/fig_app_error_quartile_family.pdf
