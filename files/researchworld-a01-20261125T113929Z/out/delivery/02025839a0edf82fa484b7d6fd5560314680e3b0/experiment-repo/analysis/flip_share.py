"""results/release/flip_share.csv: share of the status-quo top targets (OLL: top 100; HELM MMLU: all 79 models) for which the exact price of the mean
is below the exact price of the median, at each gamma of the flip grid (1..40; score space, ceiling (a), r=1, unweighted rules; the exact
solver on all 39 / 57 tasks, from results/tables/h2_flip_targets.csv written by h2.py). CI: bootstrap over targets, blocks of 10 status ranks."""
import os, re, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import ROOT, boot_ci, rank_blocks

LB = {"oll": "oll_results", "helm": "helm_mmlu"}
ft = pd.read_csv(f"{ROOT}/results/tables/h2_flip_targets.csv")
rows = []
for bn, g in ft.groupby("board"):
    blocks = rank_blocks(g["rank"].values)
    for c in [c for c in ft.columns if re.fullmatch(r"mc_g[\d.]+", c)]:
        y = g[c].astype(float).values
        e, lo, hi = boot_ci(y, np.mean, B=2000, blocks=blocks)
        rows.append(dict(leaderboard=LB[bn], cost_space="score", ceiling="a", r=1, gamma=float(c[4:]), n_targets=len(g), n_mean_cheaper=int(y.sum()),
                         share_mean_cheaper=e, ci_lo=lo, ci_hi=hi, ci_label="bootstrap over targets (blocks of 10 status ranks), 2000 draws"))
out = pd.DataFrame(rows).sort_values(["leaderboard", "gamma"])
out.to_csv(f"{ROOT}/results/release/flip_share.csv", index=False)
print(out.round(3).to_string())
