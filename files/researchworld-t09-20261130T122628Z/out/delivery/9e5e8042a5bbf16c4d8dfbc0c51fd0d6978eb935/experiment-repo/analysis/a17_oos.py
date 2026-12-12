"""E13 (out-of-sample test of the E9 two-term model): observed RMSE of OLS_poly3 / Oracle / OLS_eng relative to OLS_lin_f at n = 64000 and 128000 on the
sat_count c = 3 cells, against the predictions of a17_predict_oos.py (fitted on n <= 32000 only, written before the runs). Log RMSE ratio with a 95 %
percentile bootstrap over replicates (B = 2000; the two estimators share the assignment draws, so the same replicate indices are resampled for both).
Rule for the primary cell (SBM, gamma = -0.6, OLS_poly3): see a17_predict_oos.py."""
import numpy as np, pandas as pd, os, json
from common import load, load_raw, mech_label, save, OUT

d = load("e13")
raw = load_raw("e13")
P = pd.read_csv(os.path.join(OUT, "e13_prediction.csv"))
e9 = load("e09")
e9["mech"] = mech_label(e9)
rng = np.random.default_rng(0)
B = 2000


def errs(cell, est, tau):
    t = raw[f"{int(cell)}|{est}|tau"].astype(float)
    return t - tau


rows = []
for (cell, gk, g, n), s in d.groupby(["cell", "graph_kind", "mech_gamma", "graph_n"]):
    s = s.set_index("estimator")
    tau = float(s.tau_true.iloc[0])
    el = errs(cell, "OLS_lin_f", tau)
    ok = np.isfinite(el)
    for est in ("OLS_poly3", "Oracle", "OLS_eng", "Ridge_eng", "DM"):
        er = errs(cell, est, tau)
        m = ok & np.isfinite(er)
        a, b = er[m], el[m]
        lr = 0.5 * np.log(np.mean(a ** 2) / np.mean(b ** 2))
        idx = rng.integers(0, len(a), (B, len(a)))
        bs = 0.5 * (np.log((a[idx] ** 2).mean(1)) - np.log((b[idx] ** 2).mean(1)))
        pr = P[(P.graph == gk) & (P.gamma == g) & (P.estimator == est) & (P.n == n)]
        rows.append(dict(graph=gk, gamma=g, n=int(n), estimator=est, R=int(m.sum()), rmse_est=float(np.sqrt(np.mean(a ** 2))), rmse_lin_f=float(np.sqrt(np.mean(b ** 2))),
                         bias_est=float(a.mean()), bias_lin_f=float(b.mean()), sd_est=float(a.std(ddof=1)), sd_lin_f=float(b.std(ddof=1)),
                         log_ratio=float(lr), lo=float(np.quantile(bs, .025)), hi=float(np.quantile(bs, .975)),
                         pred_log_ratio=float(pr.pred_log_ratio.iloc[0]) if len(pr) else np.nan,
                         pred_rmse_lin_f=float(pr.pred_rmse_lin_f.iloc[0]) if len(pr) else np.nan, pred_rmse_est=float(pr.pred_rmse_est.iloc[0]) if len(pr) else np.nan))
T = pd.DataFrame(rows)
# the E9 grid values at n = 32000 for the same cell, for the curve
g9 = e9[(e9.mech.str.startswith("sat_count")) & (e9.graph_n == 32000)].pivot_table(index=["graph_kind", "mech_gamma"], columns="estimator", values="rmse")
T["log_ratio_n32000_e09"] = [0.5 * np.log(g9.loc[(r.graph, r.gamma), r.estimator] ** 2 / g9.loc[(r.graph, r.gamma), "OLS_lin_f"] ** 2) for r in T.itertuples()]
T["sign_as_predicted"] = np.sign(T.log_ratio) == np.sign(T.pred_log_ratio)
T["obs_minus_pred"] = T.log_ratio - T.pred_log_ratio
# Outline r13 rule (c): a row "agrees" if its interval contains the prediction, or the sign is as predicted and |difference| < 0.15
T["agrees"] = ((T.pred_log_ratio >= T.lo) & (T.pred_log_ratio <= T.hi)) | (T.sign_as_predicted & (T.obs_minus_pred.abs() < 0.15))
T.to_csv(os.path.join(OUT, "e13_oos.csv"), index=False)
pd.set_option("display.width", 250)
print(T.round(3).drop(columns=["bias_est", "bias_lin_f", "sd_est", "sd_lin_f"]).to_string())
pc = T[(T.graph == "sbm") & (T.gamma == -0.6) & (T.estimator == "OLS_poly3")].set_index("n")
verdict = "inconclusive"
if len(pc) == 2:
    if pc.loc[128000, "hi"] < 0 and pc.loc[64000, "log_ratio"] < 0:
        verdict = "confirmed"
    elif pc.loc[128000, "log_ratio"] > 0:
        verdict = "refuted"
sub = T[T.estimator.isin(["OLS_poly3", "OLS_eng", "Oracle"])]
out = dict(primary_cell="sbm, sat_count c=3, gamma=-0.6, OLS_poly3 vs OLS_lin_f", verdict=verdict,
           primary=pc[["log_ratio", "lo", "hi", "pred_log_ratio", "rmse_est", "rmse_lin_f", "bias_est", "bias_lin_f"]].round(4).to_dict("index"),
           sign_as_predicted_all=dict(n=int(len(sub)), agree=int(sub.sign_as_predicted.sum())),
           median_abs_error_log_ratio=float(sub.obs_minus_pred.abs().median()),
           ci_contains_prediction=dict(n=int(len(sub)), inside=int(((sub.pred_log_ratio >= sub.lo) & (sub.pred_log_ratio <= sub.hi)).sum())))
ag = T[T.estimator.isin(["OLS_poly3", "OLS_eng", "Oracle"])]
out["agrees_rule_c"] = {e: dict(n=int(len(g)), agree=int(g.agrees.sum())) for e, g in ag.groupby("estimator")}
out["agrees_rule_c"]["all"] = dict(n=int(len(ag)), agree=int(ag.agrees.sum()))
# Outline r13 rule (b): OLS_eng never overtakes = ratio > 0 in all four graph x gamma cells at both n (lower bound not required)
oe = T[T.estimator == "OLS_eng"]
out["ols_eng_never"] = dict(rows=int(len(oe)), ratio_positive=int((oe.log_ratio > 0).sum()), holds=bool(len(oe) == 8 and (oe.log_ratio > 0).all()))
save("c3_oos.json", out)
print(json.dumps(out, indent=1, default=float))
