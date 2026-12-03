#!/bin/bash
# greedy_raw vs greedy_reg on the cells revealed by neither (experiment-repo#14): the A role is greedy_reg, the rival greedy_raw.   usage: src/rawvsreg.sh <board>__<split>
n=$1
python3 -u src/analyze_commoncells.py --B 2000 --glob "results/raw/${n}__z_raw.preds.npz" --design greedy_reg --rival greedy_raw --imps fa --out results/tables/rawvsreg_$n.csv > logs/rawvsreg_$n.log 2>&1
