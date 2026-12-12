"""E6 summary.  Usage: analyze_e6.py E6DIR OUTDIR  -> OUTDIR/e6_summary.csv, e6_margin_by_c.csv.
(a) P(first) under task-score noise (Monte Carlo, 4000 draws, from run_e6.py): leader and runner-up with their P(first), number of models among the 50 best by official score with P(first) > 5% and > 1%, and the
probability that the official leader is the Monte Carlo winner.
(b) Price of a confident first place under the mean rule (target must beat every rival by c standard errors of the difference), targets = official ranks 2..30: per c the feasible share, median depth (points),
median depth ratio to c = 0, and the cluster-bootstrap (by family) CI of the median; and the median relative increase per unit c = (depth_c / depth_0 - 1) / c over c = 1, 2, 3."""
import sys, os
import numpy as np, pandas as pd
from stats_utils import cluster_boot, family_of
e6, out = sys.argv[1:3]; os.makedirs(out, exist_ok=True)
S, M = [], []
for b in ("helm", "olb_sub"):
    P = pd.read_csv(f"{e6}/e6_pfirst_{b}.csv"); P = P.sort_values("rank")
    S.append(dict(board=b, leader=P.model.iloc[0], leader_p_first=P.p_first.iloc[0], runner_up=P.model.iloc[1], runner_up_p_first=P.p_first.iloc[1],
                  third_p_first=P.p_first.iloc[2], n_models_p_gt_5pct=int((P.p_first > .05).sum()), n_models_p_gt_1pct=int((P.p_first > .01).sum()), mass_in_top50=float(P.p_first.sum())))
    D = pd.read_csv(f"{e6}/e6_margin_{b}.csv"); D["fam"] = [family_of(b, t) for t in D.target]
    d0 = D[D.c == 0].set_index("target").depth
    for c, g in D.groupby("c"):
        fin = g[np.isfinite(g.depth) & (g.target.map(d0) > 0)]
        r = dict(board=b, c=c, n_targets=len(g), feasible_share=float(np.isfinite(g.depth).mean()), depth_med=float(g.depth[np.isfinite(g.depth)].median()))
        if c > 0 and len(fin) > 2:
            ratio = (fin.depth / fin.target.map(d0)).values; r["ratio_to_c0_med"], r["ratio_lo"], r["ratio_hi"] = cluster_boot(ratio, fin.fam.values, np.median)
            inc = (ratio - 1) / c; r["rel_increase_per_unit_c_med"], r["inc_lo"], r["inc_hi"] = cluster_boot(inc, fin.fam.values, np.median)
        M.append(r)
pd.DataFrame(S).to_csv(f"{out}/e6_summary.csv", index=False); R = pd.DataFrame(M); R.to_csv(f"{out}/e6_margin_by_c.csv", index=False)
with pd.option_context("display.width", 250, "display.max_columns", 30): print(pd.DataFrame(S).round(3).T.to_string()); print(R.round(3).to_string())
