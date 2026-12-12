#!/bin/bash
# Regenerates every table (paper/tables, results/tables) and figure (figures/) from results/raw and results/theory.
cd "$(dirname "$0")/.."
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
A="python3 -u code/analysis"
$A/tab_data.py
for t in ft30 main; do $A/tab_selectors.py $t family 3 5 10; done
$A/tab_required_k.py ft30 family
for t in ft30 main; do $A/fig1_curves.py $t family; $A/fig2_predictors.py $t family; done
$A/fig3_theory.py
$A/fig4_conditions.py
$A/tab_robust.py
$A/tab_paired.py
$A/tab_spearman.py
$A/make_tables.py
