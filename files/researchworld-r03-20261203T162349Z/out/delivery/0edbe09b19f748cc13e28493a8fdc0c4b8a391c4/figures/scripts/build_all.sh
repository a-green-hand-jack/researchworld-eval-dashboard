#!/bin/sh
# usage: sh build_all.sh RESULTS_ROOT [OUT_ROOT]
#   RESULTS_ROOT: directory holding results/*.csv (an experiment-repo checkout, or the paper-repo root)
#   OUT_ROOT: where figures/ and tables/ are written (default: the parent of this script's directory)
set -e
R=${1:?directory containing results/}; C=$(dirname "$0"); O=${2:-$C/..}; F=$O/figures; T=$O/tables
mkdir -p "$F" "$T"
for g in curves gap theory holdout conditions ablation sparse synth; do python3 "$C/fig_$g.py" "$R" "$F/fig_$g.pdf"; done
python3 "$C/tab_main.py" "$R" "$T/tab_main.tex"
python3 "$C/tab_main.py" "$R" "$T/tab_spearman.tex" --metric spearman_per_model
python3 "$C/tab_kstar.py" "$R" "$T/tab_kstar.tex"
