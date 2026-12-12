"""SNIPE(1) - Chin regression bias against the degree dispersion of the realised graphs (Brief rev. 20 request O; outline C12 follow-up).
    python analysis/snipe_identity_cv.py SNIPE_CELLS.parquet BIAS_PREDICTION.csv DEGREE_CV.csv OUT_PREFIX
Population: Bernoulli designs, no edge noise, s > 0, noise multiple 0.5. Per-cell `degree_cv` is the mean over the graph draws of the run of SD(degree) / mean(degree).
 OUT_PREFIX_cells.csv  per (run, mechanism, s): the exact expected SNIPE(1) bias (`snipe1_exact_bias`, from the realised degrees), the exact population-OLS bias of the Chin regression
                       (`pred_bias`, analysis/predict_bias.py; mechanisms c, d, g where it exists), their difference, the measured SNIPE(1) - Chin bias with its MC-SE (c, d, g, h)
 OUT_PREFIX.csv        (1) the exact difference by group (family, d) and by CV bin; (2) regressions of the difference per unit s on the degree CV (alone; with log mean degree and p), cluster-robust
                       (runs are clusters: the cells of a run share graph draws); (2b) the log-log form (cells with a nonzero difference), (3) the same for the measured difference on ER, SBM, WS with the share of residuals beyond 3 MC-SE; (4) the measured difference minus the exact difference, in MC-SE units, by d.
Every cell enters with its own weight; the regressions are ordinary least squares with run-clustered (CR1) standard errors and a normal 95% interval."""
import sys

import numpy as np
import pandas as pd
from scipy import stats

REG = ("ER", "SBM", "WS")


def ols(df, y, xs, cluster="run_id"):
    X = np.column_stack([np.ones(len(df))] + [df[x].values for x in xs])
    Y = df[y].values
    XtXi = np.linalg.inv(X.T @ X)
    b = XtXi @ X.T @ Y
    e = Y - X @ b
    meat = np.zeros((X.shape[1], X.shape[1]))
    cl = df[cluster].values
    for g in np.unique(cl):
        m = cl == g
        u = X[m].T @ e[m]
        meat += np.outer(u, u)
    G, n, k = len(np.unique(cl)), len(Y), X.shape[1]
    V = XtXi @ meat @ XtXi * (G / (G - 1)) * ((n - 1) / (n - k))
    se = np.sqrt(np.diag(V))
    r2 = 1 - (e ** 2).sum() / ((Y - Y.mean()) ** 2).sum()
    return b, se, r2, e, G, n


def reg_rows(df, y, xs, label, pop):
    b, se, r2, e, G, n = ols(df, y, xs)
    rows = []
    for t, bb, ss in zip(["intercept"] + xs, b, se):
        rows.append(dict(analysis=label, population=pop, term=t, estimate=bb, ci_lo=bb - 1.96 * ss, ci_hi=bb + 1.96 * ss, n_cells=n, n_runs=G, r2=r2, y=y, regressors=" + ".join(xs)))
    return rows, e


def main(cells_path, pred_path, cv_path, prefix):
    c = pd.read_parquet(cells_path)
    c = c[(c.design == "bern") & (c.edge_noise_q == 0) & (c.s > 0) & (c.sigma == 0.5) & c.mechanism.isin(list("cdgh"))].copy()
    cv = pd.read_csv(cv_path).groupby("run_id").agg(degree_cv=("degree_cv", "mean"), share_deg_le2=("share_deg_le2", "mean"), mean_degree_realised=("mean_degree", "mean")).reset_index()
    pb = pd.read_csv(pred_path)
    pb = pb[pb.exact & pb.mechanism.isin(list("cdg"))][["run_id", "mechanism", "s", "pred_bias"]]
    k = c.merge(cv, on="run_id", how="left").merge(pb, on=["run_id", "mechanism", "s"], how="left")
    k["exact_diff"] = k.snipe1_exact_bias - k.pred_bias
    k["measured_diff"] = k.snipe1_minus_chin_bias
    k["measured_z"] = k.snipe1_minus_chin_bias / k.snipe1_minus_chin_bias_mcse
    k["log_mean_degree"] = np.log(k.mean_degree_realised)
    k["exact_diff_per_s"] = k.exact_diff / k.s
    k["measured_diff_per_s"] = k.measured_diff / k.s
    keep = ["run_id", "graph", "d_target", "p", "mechanism", "s", "degree_cv", "share_deg_le2", "mean_degree_realised", "snipe1_exact_bias", "pred_bias", "exact_diff", "measured_diff",
            "snipe1_minus_chin_bias_mcse", "measured_z"]
    k[keep].to_csv(prefix + "_cells.csv", index=False)
    rows = []
    ex = k.dropna(subset=["exact_diff", "degree_cv"])
    for lab, sel in (("all families", ex), ("near-regular (ER, SBM, WS)", ex[ex.graph.isin(REG)])):
        rows.append(dict(analysis="exact difference, summary", population=lab, term="median |snipe1_exact_bias - pred_bias|", estimate=float(ex.loc[sel.index, "exact_diff"].abs().median()), n_cells=len(sel),
                         n_runs=sel.run_id.nunique()))
    for (g, d), x in ex.groupby(["graph", "d_target"]):
        rows.append(dict(analysis="exact difference by graph and d", population=f"{g}, d = {int(d)}", term="median |difference|; mean degree CV in n_runs", estimate=float(x.exact_diff.abs().median()),
                         ci_lo=float(x.degree_cv.mean()), ci_hi=float(x.exact_diff.median()), n_cells=len(x), n_runs=x.run_id.nunique()))
    ex = ex.assign(cv_bin=pd.cut(ex.degree_cv, [0, 0.15, 0.3, 0.6, 1.0, 5]).astype(str))
    for b, x in ex.groupby("cv_bin"):
        rows.append(dict(analysis="exact difference by degree CV bin", population=b, term="median |difference| per unit s; median CV in ci_lo; median difference per s in ci_hi",
                         estimate=float(x.exact_diff_per_s.abs().median()), ci_lo=float(x.degree_cv.median()), ci_hi=float(x.exact_diff_per_s.median()), n_cells=len(x), n_runs=x.run_id.nunique()))
    for pop, sel in (("all families, mechanisms c d g", ex), ("ER, SBM, WS, mechanisms c d g", ex[ex.graph.isin(REG)])):
        for xs in (["degree_cv"], ["degree_cv", "log_mean_degree", "p"]):
            r, _ = reg_rows(sel, "exact_diff_per_s", xs, "exact difference per unit s on degree CV", pop)
            rows += r
    lg = ex[ex.exact_diff_per_s.abs() > 1e-7].assign(log_abs_diff_per_s=lambda x: np.log(x.exact_diff_per_s.abs()), log_degree_cv=lambda x: np.log(x.degree_cv),
                                                     is_d=lambda x: (x.mechanism == "d").astype(float), is_g=lambda x: (x.mechanism == "g").astype(float))
    for pop, sel in (("all families, all d", lg), ("synthetic (ER, SBM, WS, BA, DC-SBM, HK, LN), all d", lg[~lg.graph.isin(["Stanford3", "ego-Facebook"])]),
                     ("real graphs (Stanford3, ego-Facebook), all d", lg[lg.graph.isin(["Stanford3", "ego-Facebook"])]), ("all families, d = 5", lg[lg.d_target == 5]),
                     ("all families, d = 20", lg[lg.d_target == 20]), ("all families, d = 80", lg[lg.d_target == 80])):
        if sel.run_id.nunique() > 3:
            r, _ = reg_rows(sel, "log_abs_diff_per_s", ["log_degree_cv"] + [m for m in ("is_d", "is_g") if sel[m].nunique() > 1], "log |exact difference per unit s| on log degree CV (mechanism (c) is the reference)", pop)
            rows += r
    ms = k[k.graph.isin(REG)].dropna(subset=["degree_cv"])
    for xs in (["degree_cv"], ["degree_cv", "log_mean_degree", "p"]):
        for lab, y in (("measured difference per unit s on degree CV", "measured_diff_per_s"),):
            r, e = reg_rows(ms, y, xs, lab, "ER, SBM, WS, mechanisms c d g h")
            res_z = e * ms.s.values / ms.snipe1_minus_chin_bias_mcse.values        # residual in units of the MC-SE of the cell
            for x in r:
                x["share_residual_beyond_3_mcse"] = float((np.abs(res_z) > 3).mean())
            rows += r
    mx = ms.dropna(subset=["exact_diff"]).assign(rz=lambda x: (x.measured_diff - x.exact_diff) / x.snipe1_minus_chin_bias_mcse)
    for lab, sel in (("all d", mx), ("d = 5", mx[mx.d_target == 5]), ("d = 20", mx[mx.d_target == 20]), ("d = 80", mx[mx.d_target == 80])):
        rows.append(dict(analysis="measured minus exact difference (c, d, g)", population="ER, SBM, WS, " + lab, term="share of cells beyond 3 MC-SE; median |z| in ci_lo; share of measured gaps beyond 3 MC-SE in ci_hi",
                         estimate=float((sel.rz.abs() > 3).mean()), ci_lo=float(sel.rz.abs().median()), ci_hi=float((sel.measured_z.abs() > 3).mean()), n_cells=len(sel), n_runs=sel.run_id.nunique()))
    rows.append(dict(analysis="measured difference", population="ER, SBM, WS, mechanisms c d g h", term="share of cells with |difference| beyond 3 MC-SE (no regression)", estimate=float((ms.measured_z.abs() > 3).mean()),
                     n_cells=len(ms), n_runs=ms.run_id.nunique()))
    pd.DataFrame(rows).to_csv(prefix + ".csv", index=False)


if __name__ == "__main__":
    main(*sys.argv[1:5])
