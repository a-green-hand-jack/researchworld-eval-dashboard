"""C5 (design.md C5 + amendment 3, and the stratification requested in experiment-repo#7 / Outline rev. 6, fixed before these results were computed).
Part A, `c5a_*`: does the leverage L predict empirical n Var beyond trivial predictors? Per stratum (verification lin0, lin1 baseline heterogeneity, non-linear g
under Bernoulli, cluster/saturation designs) and graph family: partial Spearman of L with empirical n Var given (log n, log p(1-p), log mean degree), the
R^2 gain of log L over these three in a log-log OLS, and the same with the *arithmetic mean degree* version of L, L_a = (1 + mean degree)/(p(1-p)) (the formula
with the arithmetic in place of the harmonic mean degree): L can add something only where they differ or the variance is not sigma^2 L/n. Cell-bootstrap CIs (B=1000).
Part B, `c5_cells.csv`, `c5_corr.csv`, `c5_selection.csv`, `c5_coverage.csv`: from e5_inference per-rep files (cell = graph instance x design x outcome; R=300):
 realised |bias| of reg_frac; corner disagreement D (per rep max(|poly2-frac|, |int-frac|), averaged); extrapolation-CV and in-distribution-CV score of each class;
 Spearman of |bias| with mean D / the extrapolation-CV score / its ratio to the in-distribution score; selection: per rep pick the class with the smallest score among
 {reg_frac, reg_poly2, reg_poly3, reg_int, reg_frac_cov}; RMSE of the selected class vs a random pick (expected over classes), vs the best fixed class of the cell (oracle)
 and vs always reg_frac; coverage of hc/cl/bi/bb for reg_frac, reg_poly2, reg_frac_cov and of the bias-aware interval est +- (1.96 se_bb + D_rep) for reg_frac."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "experiments"))
import numpy as np, pandas as pd
from scipy.stats import rankdata, spearmanr
import common as C
SUM = os.path.join(C.RES, "summary")
CAND = ["reg_frac", "reg_poly2", "reg_poly3", "reg_int", "reg_frac_cov"]
rng = np.random.default_rng(20261204)

# ---------------- Part A
def partial_spearman(x, y, Z):
    rx, ry = rankdata(x), rankdata(y); Zr = np.column_stack([np.ones(len(x))] + [rankdata(z) for z in Z.T])
    ex = rx - Zr @ np.linalg.lstsq(Zr, rx, rcond=None)[0]; ey = ry - Zr @ np.linalg.lstsq(Zr, ry, rcond=None)[0]
    d = np.sqrt((ex ** 2).sum() * (ey ** 2).sum()); return float((ex * ey).sum() / d) if d > 0 else np.nan

def r2(y, X):
    X = np.column_stack([np.ones(len(y)), X]); b = np.linalg.lstsq(X, y, rcond=None)[0]; r = y - X @ b
    return 1 - (r ** 2).sum() / ((y - y.mean()) ** 2).sum()

def stats(d):
    y = np.log(d.emp_nVar.values); Z = np.column_stack([np.log(d.n), np.log(d.p * (1 - d.p)), np.log(d.mean_deg)])
    Z = Z[:, Z.std(0) > 1e-9] if len(d) else Z   # controls without variation are dropped
    lL, lLa = np.log(d.L.values), np.log(d.L_a.values)
    r0 = r2(y, Z) if Z.shape[1] else 0.0
    gL = r2(y, np.column_stack([Z, lL])) - r0; gLa = r2(y, np.column_stack([Z, lLa])) - r0
    return dict(partial_rho_L=partial_spearman(lL, y, Z), partial_rho_La=partial_spearman(lLa, y, Z), r2_controls=r0, r2_gain_L=gL, r2_gain_La=gLa,
                gain_L_minus_La=gL - gLa)

def part_a():
    e1 = pd.read_csv(os.path.join(SUM, "c1_cells.csv")); e1 = e1[(e1.estimator == "reg_frac") & e1.outcome.isin(["lin0", "lin1"])]
    a = pd.DataFrame(dict(grid="e1_variance", graph=e1.graph, n=e1.n, p=e1.p, mean_deg=e1.mean_deg, design="bern", L=e1.L_realised, emp_nVar=e1.emp_nVar,
                          outcome=e1.outcome, stratum=np.where(e1.outcome == "lin0", "verification_lin0", "lin1_baseline_heterogeneity")))
    dp = pd.read_csv(os.path.join(SUM, "c1_departure_cells.csv")); dp = dp[dp.estimator == "reg_frac"]
    st = np.where(dp.design != "bern", "cluster_or_saturation_design", np.where(dp.row_type == "verification", "verification_lin0",
                  np.where(dp.form.isin(["quad", "sat", "convex", "thresh"]), "nonlinear_g_bernoulli", "linear_g_baseline_or_exposure_bernoulli")))
    b = pd.DataFrame(dict(grid=dp.grid, graph=dp.graph, n=dp.n, p=dp.p, mean_deg=dp.mean_deg, design=dp.design, L=dp.L_mean, emp_nVar=dp.emp_nVar, outcome=dp.outcome, stratum=st))
    d = pd.concat([a, b], ignore_index=True)
    d["fam"] = d.graph.str.extract(r"^([A-Za-z]+)")[0]; d["L_a"] = (1 + d.mean_deg) / (d.p * (1 - d.p))
    assert d[["L", "emp_nVar", "n", "p", "mean_deg"]].notna().all().all() and (d.L > 0).all()
    rows = []
    for (stratum, fam), g in list(d.groupby(["stratum", "fam"])) + [((s, "all"), g) for s, g in d.groupby("stratum")]:
        if len(g) < 12: continue
        rec = dict(stratum=stratum, family=fam, cells=len(g), n_levels=g.n.nunique(), p_levels=g.p.nunique(), deg_levels=g.mean_deg.round(0).nunique(),
                   grids="+".join(sorted(g.grid.unique())), **stats(g))
        bs = pd.DataFrame([stats(g.iloc[rng.integers(0, len(g), len(g))]) for _ in range(300)])
        for k in ("partial_rho_L", "partial_rho_La", "r2_gain_L", "r2_gain_La", "gain_L_minus_La"):
            rec[k + "_lo"], rec[k + "_hi"] = bs[k].quantile([.025, .975]).values
        rows.append(rec)
    r = pd.DataFrame(rows); r.to_csv(os.path.join(SUM, "c5a_by_stratum.csv"), index=False, float_format="%.4g")
    d.to_csv(os.path.join(SUM, "c5a_inputs.csv"), index=False, float_format="%.6g")
    return r

# ---------------- Part B
def part_b():
    d = os.path.join(C.RES, "e5_inference"); rows = []
    for f in sorted(os.listdir(d)):
        if not f.endswith(".parquet"): continue
        df = pd.read_parquet(os.path.join(d, f)); m = df.iloc[0]
        for oc, g in df.groupby("outcome", observed=True):
            err = g.pivot(index="rep", columns="estimator", values="err"); est = g.pivot(index="rep", columns="estimator", values="est")
            cx = g.pivot(index="rep", columns="estimator", values="cv_ex")[CAND]; ci = g.pivot(index="rep", columns="estimator", values="cv_in")[CAND]
            ok = err[CAND].notna().all(axis=1) & est[["reg_frac", "reg_poly2", "reg_int"]].notna().all(axis=1) & cx.notna().all(axis=1) & ci.notna().all(axis=1)
            R = int(ok.sum()); rec = dict(cell=f, outcome=oc, graph=m.graph, n=m.n, mean_deg=m.mean_deg, gseed=m.gseed, design=m.design, p=m.p, form=g.form.iloc[0], par=g.par.iloc[0],
                                          gamma=g.gamma.iloc[0], R=R, n_nan=len(err) - R)
            if R < 30: rows.append(rec); continue
            e = err[ok]; D = np.maximum((est.loc[ok, "reg_poly2"] - est.loc[ok, "reg_frac"]).abs(), (est.loc[ok, "reg_int"] - est.loc[ok, "reg_frac"]).abs())
            rec.update(bias_frac=e.reg_frac.mean(), bias_frac_se=e.reg_frac.std(ddof=1) / np.sqrt(R), sd_frac=e.reg_frac.std(ddof=1), D_mean=D.mean(), D_med=D.median(),
                       cv_ex_frac=cx.loc[ok, "reg_frac"].mean(), cv_in_frac=ci.loc[ok, "reg_frac"].mean(), cv_ratio_frac=(cx.loc[ok, "reg_frac"] / ci.loc[ok, "reg_frac"]).mean())
            for c in CAND: rec["rmse_" + c] = float(np.sqrt((e[c] ** 2).mean()))
            rec["rmse_oracle_form"] = float(np.sqrt((err.loc[ok, "oracle_form"] ** 2).mean())); rec["rmse_dim"] = float(np.sqrt((err.loc[ok, "dim"] ** 2).mean()))
            E = e[CAND].values
            for nm, S in (("ex", cx.loc[ok].values), ("in", ci.loc[ok].values)):
                pick = S.argmin(1); rec["rmse_sel_" + nm] = float(np.sqrt((E[np.arange(R), pick] ** 2).mean()))
                rec["pick_frac_" + nm] = float((pick == 0).mean())
            rec["rmse_random"] = float(np.sqrt((E ** 2).mean())); rec["rmse_best_fixed"] = min(rec["rmse_" + c] for c in CAND)
            rec["best_fixed"] = CAND[int(np.argmin([rec["rmse_" + c] for c in CAND]))]
            rec["regret_ex"] = rec["rmse_sel_ex"] - rec["rmse_best_fixed"]; rec["regret_in"] = rec["rmse_sel_in"] - rec["rmse_best_fixed"]
            rec["regret_random"] = rec["rmse_random"] - rec["rmse_best_fixed"]; rec["regret_frac"] = rec["rmse_reg_frac"] - rec["rmse_best_fixed"]
            for est_name in ("reg_frac", "reg_poly2", "reg_frac_cov"):
                gg = g[g.estimator == est_name].set_index("rep").loc[ok[ok].index]
                for t in ("hc", "cl", "bi", "bb"):
                    d_ = gg["se_" + t].notna()  # coverage over reps with a defined SE (amendment 6); the defined share is reported
                    rec[f"def_{est_name}_{t}"] = float(d_.mean())
                    rec[f"cov_{est_name}_{t}"] = float((gg.err.abs() <= 1.96 * gg["se_" + t])[d_].mean()) if d_.any() else np.nan
                    rec[f"width_{est_name}_{t}"] = float(2 * 1.96 * gg["se_" + t].mean())
            gg = g[g.estimator == "reg_frac"].set_index("rep").loc[ok[ok].index]
            d_ = gg.se_bb.notna()
            rec["cov_reg_frac_bias_aware"] = float((gg.err.abs() <= 1.96 * gg.se_bb + D)[d_].mean()) if d_.any() else np.nan; rec["width_reg_frac_bias_aware"] = float((2 * (1.96 * gg.se_bb + D)).mean())
            rows.append(rec)
    c = pd.DataFrame(rows)
    c["fam"] = c.graph.str.extract(r"^([A-Za-z]+)")[0]
    c["curv"] = np.where(c.form == "linear", "linear", np.where(c.form == "countlin", "countlin", np.where(c.form.isin(["quad", "sat", "convex", "thresh"]), "nonlinear_g", c.form)))
    c["abs_bias_frac"] = c.bias_frac.abs(); c["decidable"] = c.abs_bias_frac > 3 * c.bias_frac_se
    c.to_csv(os.path.join(SUM, "c5_cells.csv"), index=False, float_format="%.5g")
    assert len(c) == 108 * 9 and c.R.min() >= 30, (len(c), c.R.min())
    # correlations (cell level), overall and by stratum
    def boot_rho(x, y):
        rho = spearmanr(x, y)[0]; b = [spearmanr(x.iloc[i], y.iloc[i])[0] for i in (rng.integers(0, len(x), len(x)) for _ in range(500))]
        return rho, *np.nanquantile(b, [.025, .975])
    cr = []
    for name, sub in [("all", c), ("nonlinear_g", c[c.curv == "nonlinear_g"]), ("linear", c[c.curv == "linear"]), ("decidable_bias", c[c.decidable])] + \
                     [(f"{k}={v}", g) for k in ("fam", "design") for v, g in c.groupby(k)]:
        for pred in ("D_mean", "cv_ex_frac", "cv_ratio_frac"):
            if len(sub) < 20: continue
            rho, lo, hi = boot_rho(sub[pred], sub.abs_bias_frac); cr.append(dict(subset=name, cells=len(sub), predictor=pred, spearman_abs_bias=rho, ci_lo=lo, ci_hi=hi))
    pd.DataFrame(cr).to_csv(os.path.join(SUM, "c5_corr.csv"), index=False, float_format="%.4g")
    sel = c.groupby(["curv", "fam", "design"]).agg(cells=("R", "size"), regret_ex=("regret_ex", "mean"), regret_in=("regret_in", "mean"), regret_random=("regret_random", "mean"),
                                                   regret_frac=("regret_frac", "mean"), ex_beats_random=("regret_ex", lambda v: float("nan")), pick_frac_ex=("pick_frac_ex", "mean")).reset_index()
    sel["ex_beats_random"] = c.assign(w=c.rmse_sel_ex < c.rmse_random).groupby(["curv", "fam", "design"]).w.mean().values
    sel["in_beats_random"] = c.assign(w=c.rmse_sel_in < c.rmse_random).groupby(["curv", "fam", "design"]).w.mean().values
    sel["ex_beats_frac"] = c.assign(w=c.rmse_sel_ex < c.rmse_reg_frac).groupby(["curv", "fam", "design"]).w.mean().values
    sel.to_csv(os.path.join(SUM, "c5_selection.csv"), index=False, float_format="%.4g")
    covc = [x for x in c.columns if x.startswith("cov_")]
    defc = [x for x in c.columns if x.startswith("def_")]
    cov = c.groupby(["curv", "fam", "design"]).agg(cells=("R", "size"), **{k: (k, "mean") for k in covc + defc}).reset_index()
    cov.to_csv(os.path.join(SUM, "c5_coverage.csv"), index=False, float_format="%.4g")
    return c, pd.DataFrame(cr), sel, cov

if __name__ == "__main__":
    pd.set_option("display.width", 250); pd.set_option("display.max_rows", 300); pd.set_option("display.max_columns", 40)
    a = part_a(); print(a[["stratum", "family", "cells", "n_levels", "partial_rho_L", "partial_rho_La", "r2_controls", "r2_gain_L", "r2_gain_La", "gain_L_minus_La", "gain_L_minus_La_lo", "gain_L_minus_La_hi"]].round(3).to_string())
    c, cr, sel, cov = part_b()
    print(cr.round(3).to_string()); print(sel.round(3).to_string()); print(cov.round(3).to_string())
