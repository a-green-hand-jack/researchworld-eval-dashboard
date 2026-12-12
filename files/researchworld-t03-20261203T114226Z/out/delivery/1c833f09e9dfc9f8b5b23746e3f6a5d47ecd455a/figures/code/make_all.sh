#!/bin/sh
# Regenerate every file of figures/ from the analysis result files:  sh figures/code/make_all.sh   (from the repository root)
set -e
R=analysis/results; O=figures; export PYTHONPATH=figures/code
for m in fig1_cellmap fig2_budget fig3_margin fig4_scaling fig_redrawn; do python3 -m figtab.$m $R $O/$m.pdf; done
python3 -m figtab.tab_verdicts $R $O
python3 -m figtab.tab_budget $R $O
python3 -m figtab.tab_scope $R $O
