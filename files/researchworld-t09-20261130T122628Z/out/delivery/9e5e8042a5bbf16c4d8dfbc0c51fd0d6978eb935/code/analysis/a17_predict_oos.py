"""E13 prediction (request story-repo#7, idea-review story-repo#10): the two-term model of a13_scale.py (fitted on the E9 grid n = 500..32000
only) predicts the RMSE of OLS_poly3 / Oracle / OLS_eng relative to OLS_lin_f at n = 64000 and 128000 on the four sat_count c = 3 cells (ER, SBM x
gamma = 1, -0.6). Written to summary/e13_prediction.csv BEFORE the E13 runs were started (committed first); a17_oos.py compares them with the runs.
Pre-set rule for the primary cell (SBM, gamma = -0.6, OLS_poly3 vs OLS_lin_f; E9 predicts a crossing at n* ~ 36000): the prediction is confirmed
if the log RMSE ratio at n = 128000 is negative with a 95 % interval (resampling replicates, same assignment draws in both estimators) below 0 and
its point estimate at 64000 is negative; refuted if the point estimate at 128000 is positive; otherwise inconclusive."""
import numpy as np, pandas as pd, os
from scipy.optimize import nnls
from common import load, mech_label, OUT

d = load("e09")
d["mech"] = mech_label(d)
d = d[d.mech.str.startswith("sat_count")]


def two_term(n, rmse):
    w = 1 / rmse ** 2
    A = np.column_stack([np.ones(len(n)), 1 / n]) * w[:, None]
    (b2, v), _ = nnls(A, rmse ** 2 * w)
    return b2, v


rows = []
for (gk, g), s in d.groupby(["graph_kind", "mech_gamma"]):
    fit = {e: two_term(t.sort_values("graph_n").graph_n.values.astype(float), t.sort_values("graph_n").rmse.values) for e, t in s.groupby("estimator")}
    for e in ("OLS_poly3", "Oracle", "OLS_eng"):
        for n in (64000, 128000):
            ml, mr = fit["OLS_lin_f"][0] + fit["OLS_lin_f"][1] / n, fit[e][0] + fit[e][1] / n
            rows.append(dict(graph=gk, gamma=g, estimator=e, n=n, pred_rmse_lin_f=np.sqrt(ml), pred_rmse_est=np.sqrt(mr), pred_log_ratio=0.5 * np.log(mr / ml)))
P = pd.DataFrame(rows)
P.to_csv(os.path.join(OUT, "e13_prediction.csv"), index=False)
print(P.round(3).to_string())
