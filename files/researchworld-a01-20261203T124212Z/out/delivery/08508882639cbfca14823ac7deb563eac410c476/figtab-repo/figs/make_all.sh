#!/bin/sh
# Regenerate every figure and table.  Usage: figs/make_all.sh EXPERIMENT_REPO_DIR   (about 20 s on one CPU)
set -e
cd "$(dirname "$0")/.."
E=$1
python3 figs/tab_datasets_winners.py "$E" tables > /dev/null
python3 figs/tab_cost_breadth.py "$E" tables > /dev/null
python3 figs/fig_frontier.py "$E" figures
python3 figs/fig_dist.py "$E" figures
python3 figs/fig_scaling.py "$E" figures
python3 figs/fig_sensitivity.py "$E" figures
# appendix variants: all 9 rules
python3 figs/fig_frontier.py "$E" figures all 100
python3 figs/fig_dist.py "$E" figures all 100
