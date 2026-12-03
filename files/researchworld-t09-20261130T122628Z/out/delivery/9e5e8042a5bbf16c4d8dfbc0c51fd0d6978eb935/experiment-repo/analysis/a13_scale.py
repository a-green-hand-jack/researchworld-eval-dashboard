"""C3 scope (request story-repo#6): does the richer-feature variance penalty shrink with n? Uses E9 (ER / SBM, n = 500..32000, Bernoulli 0.5)."""
import numpy as np, pandas as pd
from common import load, map_class, mech_label, save, RES
import os
d = map_class(load("e09"))
d["mech"] = mech_label(d)
d["gk"] = d.graph_kind
d["n_"] = d.graph_n.astype(int)
base = d[d.estimator == "OLS_lin_f"].set_index(["gk", "mech", "mech_gamma", "n_"])
rows, cross = [], []
# Two-term model per (graph, mechanism, gamma, estimator): MSE(n) = b^2 + v / n  (|bias| floor b, SD term c / sqrt(n), v = c^2), fitted by
# non-negative least squares on the four grid points with relative weights 1 / MSE (so n = 500 does not dominate); fit_err = largest relative
# error of the fitted RMSE over the grid. Crossing of a richer estimator r with OLS_lin_f (l): MSE_r < MSE_l  <=>  (v_r - v_l) / n < b_l^2 - b_r^2.
from scipy.optimize import nnls
NG = 32000
MATERIAL = 0.05  # a floor counts as smaller only if it is lower by more than 0.05 (5 % of delta = 1) and by more than 2 SE of the bias at n = 32000
def two_term(n, rmse):
    w = 1 / rmse ** 2
    A = np.column_stack([np.ones(len(n)), 1 / n]) * w[:, None]
    (b2, v), _ = nnls(A, rmse ** 2 * w)
    fit = np.sqrt(b2 + v / n)
    return np.sqrt(b2), v, float(np.max(np.abs(fit / rmse - 1)))
fits = {}
for (gk, m, g, est), s in d.groupby(["gk", "mech", "mech_gamma", "estimator"]):
    s = s.sort_values("n_")
    fits[(gk, m, g, est)] = two_term(s.n_.values.astype(float), s.rmse.values) + (float(s.bias_se.iloc[-1]),)
for est in ("OLS_eng", "Ridge_eng", "OLS_poly3", "Oracle"):
    e = d[d.estimator == est].set_index(["gk", "mech", "mech_gamma", "n_"])
    j = e.join(base[["rmse", "bias", "sd"]], rsuffix="_lf").reset_index()
    j["log_ratio"] = np.log(j.rmse / j.rmse_lf)
    j["estimator"] = est
    rows.append(j)
    for (gk, m, g), s in j.groupby(["gk", "mech", "mech_gamma"]):
        s = s.sort_values("n_")
        x, y = np.log(s.n_.values), s.log_ratio.values
        slope, icp = np.polyfit(x, y, 1)
        below = s.n_[s.log_ratio < 0].tolist()
        br, vr, er, sr = fits[(gk, m, g, est)]
        bl, vl, el, sl = fits[(gk, m, g, "OLS_lin_f")]
        # floor difference in units of its SE at n = 32000 (conservative: both SEs added); a difference below 2 SE is "not distinguishable"
        z = (bl - br) / (sr + sl)
        smaller = (bl - br) > MATERIAL and z > 2
        if below:
            status, ncross = "observed", float(min(below))
        elif not smaller and vr >= vl:
            status, ncross = "never", np.nan
        elif smaller and vr > vl:
            status, ncross = ("predicted_on_grid_range" if (vr - vl) / (bl ** 2 - br ** 2) <= NG else "predicted_beyond_grid"), (vr - vl) / (bl ** 2 - br ** 2)
        elif smaller:
            status, ncross = "below_at_all_n", 0.0
        else:  # richer floor not smaller, variance smaller: richer is better at small n and loses its advantage at large n
            status, ncross = "reversal_above_n", (vl - vr) / (br ** 2 - bl ** 2) if br > bl else np.nan
        nstar = (vr - vl) / (bl ** 2 - br ** 2) if (smaller and vr > vl) else np.nan
        cross.append(dict(graph=gk, mech=m, gamma=g, estimator=est, status=status,
                          n_cross_observed=float(min(below)) if below else np.nan,
                          n_star_model=nstar, floor_richer=br, floor_lin_f=bl, floor_diff_z=z, sd_coef_richer=np.sqrt(vr), sd_coef_lin_f=np.sqrt(vl),
                          fit_err_richer=er, fit_err_lin_f=el, slope_logratio_per_logn=slope,
                          **{f"logratio_n{int(n)}": v for n, v in zip(s.n_, s.log_ratio)}))
J = pd.concat(rows)
C = pd.DataFrame(cross)
C.to_csv(os.path.join(RES, "summary", "e09_crossover.csv"), index=False)
tab = J.groupby(["estimator", "mech", "n_"]).agg(log_ratio_median=("log_ratio", "median"), log_ratio_min=("log_ratio", "min"), log_ratio_max=("log_ratio", "max"), cells=("log_ratio", "size")).reset_index()
tab.to_csv(os.path.join(RES, "summary", "e09_logratio_by_n.csv"), index=False)
# per-estimator relrmse and |bias|, SD by n for every estimator (including OLS_lin_f and DM)
ab = d.groupby(["estimator", "mech", "n_"]).agg(relrmse=("relrmse", "median"), abs_bias=("bias", lambda x: np.median(np.abs(x))), sd=("sd", "median")).reset_index()
ab.to_csv(os.path.join(RES, "summary", "e09_scale_table.csv"), index=False)
# scaling exponents of |bias| and SD in n for each estimator x mechanism (median over graph x gamma)
ex = []
for (est, m, gk, g), s in d.groupby(["estimator", "mech", "gk", "mech_gamma"]):
    s = s.sort_values("n_")
    ex.append(dict(estimator=est, mech=m, gk=gk, gamma=g, slope_sd=np.polyfit(np.log(s.n_), np.log(s.sd), 1)[0],
                   slope_absbias=np.polyfit(np.log(s.n_), np.log(np.abs(s.bias) + 1e-9), 1)[0]))
ex = pd.DataFrame(ex)
exm = ex.groupby(["estimator", "mech"])[["slope_sd", "slope_absbias"]].median().reset_index()
exm.to_csv(os.path.join(RES, "summary", "e09_exponents.csv"), index=False)
# does the two-term model place the crossing where the grid saw it? bracket = (previous grid n, first grid n below]
chk = C[(C.status == "observed") & (C.n_cross_observed > 500)].copy()
chk["lo"] = chk.n_cross_observed / 4
chk["in_bracket"] = (chk.n_star_model > chk.lo / 1.0) & (chk.n_star_model <= chk.n_cross_observed)
print("model n* within the grid bracket of the observed crossing:", int(chk.in_bracket.sum()), "of", len(chk))
print(chk[["graph", "mech", "gamma", "estimator", "n_cross_observed", "n_star_model", "in_bracket"]].round(0).to_string())
res = {"cells": int(len(d) // d.estimator.nunique()), "n_grid": sorted(d.n_.unique().tolist()),
       "share_of_cells_richer_below_lin_f_at_n32000": {est: float((J[(J.estimator == est) & (J.n_ == 32000)].log_ratio < 0).mean()) for est in ("OLS_eng", "Ridge_eng", "OLS_poly3", "Oracle")},
       "share_of_cells_richer_below_lin_f_at_n500": {est: float((J[(J.estimator == est) & (J.n_ == 500)].log_ratio < 0).mean()) for est in ("OLS_eng", "Ridge_eng", "OLS_poly3", "Oracle")},
       "median_log_ratio_by_n": {est: {int(n): float(J[(J.estimator == est) & (J.n_ == n)].log_ratio.median()) for n in sorted(d.n_.unique())} for est in ("OLS_eng", "Ridge_eng", "OLS_poly3", "Oracle")},
       "median_slope_sd": float(ex[ex.estimator == "OLS_lin_f"].slope_sd.median()),
       "median_slope_absbias_lin_f_misspecified": float(ex[(ex.estimator == "OLS_lin_f") & (ex.mech != "lin_frac")].slope_absbias.median()),
       "model_vs_observed_crossing": {"n_observed_above_500": int(len(chk)), "model_in_bracket": int(chk.in_bracket.sum())},
       "crossing_summary": {est: C[C.estimator == est].status.value_counts().to_dict() for est in C.estimator.unique()}}
save("c3_scale.json", res)
pd.set_option("display.width", 250)
print(tab.pivot_table(index=["estimator", "mech"], columns="n_", values="log_ratio_median").round(2).to_string())
print(exm.round(2).to_string())
# summary per estimator x mechanism (over the four graph x gamma cells)
def summ(s):
    o, p = s.n_cross_observed.dropna(), s.n_star_model.dropna()
    p = p[s.status.loc[p.index].isin(["predicted_on_grid_range", "predicted_beyond_grid"])]
    return pd.Series(dict(cells=len(s), observed=int((s.status == "observed").sum()), never=int((s.status == "never").sum()),
                          predicted_beyond_grid=int(s.status.isin(["predicted_on_grid_range", "predicted_beyond_grid"]).sum()),
                          other=int((~s.status.isin(["observed", "never", "predicted_on_grid_range", "predicted_beyond_grid"])).sum()),
                          observed_n_min=o.min() if len(o) else np.nan, observed_n_max=o.max() if len(o) else np.nan,
                          n_star_min=p.min() if len(p) else np.nan, n_star_max=p.max() if len(p) else np.nan,
                          floor_richer_median=s.floor_richer.median(), floor_lin_f_median=s.floor_lin_f.median(), fit_err_max=max(s.fit_err_richer.max(), s.fit_err_lin_f.max())))
CS = C.groupby(["estimator", "mech"]).apply(summ, include_groups=False).reset_index()
CS.to_csv(os.path.join(RES, "summary", "e09_crossover_summary.csv"), index=False)
print(CS.round(3).to_string())
print(res)
