"""results/release/density_regression.csv: the H3 grid of results/tables/h3_main.csv (standardised OLS of I*_1, or log I*_1, on initial gap, frontier
density and initial rank), with every interval as numeric columns. One row per board x target set x rule x gamma x density window x log.
CIs: percentile, block bootstrap over targets (blocks of 10 status ranks), 1000 draws, rounded to 3 decimals by h3.py."""
import os, re, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import ROOT

LB = {"oll": "oll_results", "helm": "helm_mmlu"}


def ci(s):
    v = [float(x) for x in re.findall(r"-?\d+\.?\d*(?:e-?\d+)?", str(s).replace("np.float64", ""))]
    return v[0], v[1]


h = pd.read_csv(f"{ROOT}/results/tables/h3_main.csv")
rows = []
for _, r in h.iterrows():
    o = dict(leaderboard=LB[r.board], target_set=r.setting, rule=r.rule, gamma=r.gamma, density_window_sd=float(r.dens_scale), log=bool(r["log"]), n_targets=int(r.n))
    for b, c in (("gap", "gap_ci"), ("density", "density_ci"), ("rank", "rank_ci")):
        o[f"beta_{b}"] = r[f"beta_{b}"]; o[f"beta_{b}_ci_lo"], o[f"beta_{b}_ci_hi"] = ci(r[c])
    o["diff_abs_density_minus_abs_rank"] = r.abs_dens_minus_abs_rank
    o["diff_ci_lo"], o["diff_ci_hi"] = ci(r.diff_ci)
    o["density_wins"] = bool(r.dens_wins)
    o["ci_label"] = "percentile, block bootstrap over targets (blocks of 10 status ranks), 1000 draws; density_wins = lower end of the diff interval > 0"
    rows.append(o)
out = pd.DataFrame(rows)
out.to_csv(f"{ROOT}/results/release/density_regression.csv", index=False)
print(len(out), "rows; density_wins in", int(out.density_wins.sum()), "cells")
