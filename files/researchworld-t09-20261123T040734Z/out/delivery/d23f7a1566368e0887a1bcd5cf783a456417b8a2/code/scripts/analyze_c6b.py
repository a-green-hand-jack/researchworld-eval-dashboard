"""C6 follow-ups (PREREG amendment A1; asked in story-repo#6 and idea-repo#7), on the diagnostic grids.
python3 scripts/analyze_c6b.py [e7 e11 e17]   ->   results/summary/c6b_*.csv

  c6b_inout.csv    coverage / width of every interval, inside vs outside the curvature class of the bias-aware interval, by regime (A1.5, story-repo#6.3)
                   + the oracle-M interval  tau_hat +- (1.96 se_sandwich + B(M*))  with M* the exact max curvature of the cell's response
  c6b_width.csv    per cell: B (data), B(M*) (oracle), c* (smallest additive inflation of the sandwich interval reaching coverage >= 0.9), Z, n_eff, sigma
  c6b_widthlaw.csv log-log slopes of B and c* on Z, n_eff, sigma_tot (prediction: Z^2 sigma_eff / sqrt(n_eff))
  c6b_fpr.csv      D1, D1 noise-aware (A1.2), D1c (A1.1): false-positive rate in the correct-model slice by Z bin; flag rate by class
  c6b_auc.csv      AUC (cell level) of every score by grid / design / rho bin / mechanism class, with leverage and Z baselines
Class definitions: inside = linear, concave, convex (smooth 1-hop curvature, what D3 assumes); outside = 2-hop, threshold/contagion, count; het-* = degree-dependent effects.
"""
import os
import sys

import numpy as np
import pandas as pd
from scipy.stats import spearmanr
from sklearn.metrics import roc_auc_score

sys.path.insert(0, os.path.dirname(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from export_tidy import cell_id, mechanism  # noqa: E402
from netgate.outcomes import shape_h  # noqa: E402

GRIDS = sys.argv[1:] or ["e7", "e11"]
INSIDE = {"linear", "concave", "convex"}
CLASS = {**{k: "inside" for k in INSIDE}, "2hop-linear": "outside", "2hop-convex": "outside", "threshold": "outside", "contagion": "outside",
         "count": "outside", "het-direct": "degree-dependent", "het-indirect": "degree-dependent"}
IV = ["iid", "sandwich", "bootstrap", "blockboot", "biasaware", "oracleM"]


def max_curv(row):
    """max over g in [0,1] of |d^2/dg^2| of the 1-hop response gamma (1-w2) [(1-kappa) g + kappa h(g)]; inf for sqrt (unbounded at 0)."""
    if row["out.kind"] == "count":
        return 0.0
    k, sh, w2 = row["out.kappa"], row["out.shape"], row["out.w2"]
    k = 0.0 if pd.isna(k) else k
    w2 = 0.0 if pd.isna(w2) else w2
    if k == 0:
        return 0.0
    if sh == "sqrt":
        return np.inf
    g = np.linspace(0, 1, 4001)
    th = 0.5 if pd.isna(row.get("out.theta")) else row["out.theta"]
    h = shape_h(g, sh, th)
    h2 = np.abs(np.diff(h, 2) / (g[1] - g[0]) ** 2)
    return float(row["out.gamma"] * (1 - w2) * k * h2.max())


def load(grid):
    raw = pd.read_parquet(f"results/raw/{grid}.parquet")
    summ = pd.read_csv(f"results/summary/{grid}.csv")
    summ = summ[summ.est == "REG-L"].reset_index(drop=True)
    if "tag" not in summ:
        summ["tag"] = np.nan
    summ["cell_id"] = cell_id(summ, grid)
    for c in ("out.kind", "out.shape", "out.w2", "out.theta", "out.sigma_alpha", "out.kappa", "design.res", "graph.kw.mu"):
        if c not in summ:
            summ[c] = np.nan
        if c not in raw:
            raw[c] = np.nan
    raw["cell_id"] = cell_id(raw, grid)
    summ["mech"] = summ.apply(mechanism, axis=1)
    summ["cls"] = summ.mech.map(CLASS)
    summ["Mstar"] = summ.apply(max_curv, axis=1)
    summ["sigma_tot"] = np.sqrt(summ["out.sigma"].fillna(0) ** 2 + summ["out.sigma_alpha"].fillna(0) ** 2)
    summ["grid"] = grid
    return raw, summ


def cell_table(raw, summ):
    raw = raw.merge(summ[["cell_id", "Mstar", "bias", "sd", "scale", "bias_se"]], on="cell_id")
    p = raw["p_obs"]
    raw["B_or"] = raw["Mstar"] * ((1 - p) ** 2 + p ** 2) / 2
    raw["err"] = raw["REG-L"] - raw["tau"]
    raw["hw_sand"] = 1.96 * raw["REG-L_se"]
    raw["hit_oracle"] = raw.err.abs() <= raw.hw_sand + raw.B_or
    raw["w_oracle"] = 2 * (raw.hw_sand + raw.B_or)
    raw["slack"] = raw.err.abs() - raw.hw_sand
    g = raw.groupby("cell_id")
    t = pd.DataFrame(dict(B_data=g["d3_B"].median(), B_oracle=g["B_or"].median(), cover_oracleM=g["hit_oracle"].mean(),
                          width_oracleM=g["w_oracle"].mean(), cstar=g["slack"].quantile(0.9).clip(lower=0), n_rep=g.size(),
                          d1=g["d1"].median(), d1q=g["d1q"].median(), d2=g["d2"].median(), d3_B=g["d3_B"].median(),
                          se_iid_med=g["REG-L_se_iid"].median()))
    t["d1_adj"] = (g["d1"].median() - g["d1_se"].median()).clip(lower=0) if "d1_se" in raw else np.nan
    for c in ("d1c", "d4", "d1c_cov"):
        t[c] = g[c].median() if c in raw else np.nan
    if "d1_se" in raw:
        raw["d1_adj_r"] = (raw["d1"] - raw["d1_se"]).clip(lower=0)
        t["d1_adj"] = raw.groupby("cell_id")["d1_adj_r"].median()
    t["thr"] = (0.10 * np.maximum(raw["REG-L"].abs(), raw["sd_y"])).groupby(raw.cell_id).median()
    t["flag_d1"] = (raw["d1"] > 0.10 * np.maximum(raw["REG-L"].abs(), raw["sd_y"])).groupby(raw.cell_id).mean()
    if "d1_se" in raw:
        t["flag_d1_adj"] = (raw["d1_adj_r"] > 0.10 * np.maximum(raw["REG-L"].abs(), raw["sd_y"])).groupby(raw.cell_id).mean()
    if "d1c" in raw:
        t["flag_d1c"] = ((raw["d1c"] > 0.10 * np.maximum(raw["REG-L"].abs(), raw["sd_y"]))).groupby(raw.cell_id).mean()
        t["mass1"], t["mass0"] = g["mass1"].median(), g["mass0"].median()
    if "d4" in raw:
        t["flag_d4"] = (raw["d4"] > 0.10 * np.maximum(raw["REG-L"].abs(), raw["sd_y"])).groupby(raw.cell_id).mean()
    return t.reset_index()


def main():
    cells = []
    for grid in GRIDS:
        if not os.path.exists(f"results/raw/{grid}.parquet"):
            print("skip", grid, "(not run)")
            continue
        raw, summ = load(grid)
        t = cell_table(raw, summ)
        c = summ.merge(t, on="cell_id")
        c["abs_bias"] = c.bias.abs()
        c["positive"] = c.abs_bias > 0.10 * c.scale
        c["resolved"] = c.abs_bias > 2 * c.bias_se
        c["regime"] = np.where(c.abs_bias <= 0.5 * c.sd, "variance-dominated", np.where(c.abs_bias > 2 * c.sd, "bias-dominated", "between"))
        c["Z"] = np.sqrt(c.d_eff * (1 - c["design.p"]) / c["design.p"])
        c["Zsum"] = np.sqrt(c.d_eff / (c["design.p"] * (1 - c["design.p"])))
        c["design"] = c["design.kind"]
        cells.append(c)
    C = pd.concat(cells, ignore_index=True)
    C.to_csv("results/summary/c6b_width.csv", index=False)

    # ---- inside / outside class coverage and width, per interval ------------------------------------------------------
    rows = []
    for (grid, design, cls, regime), d in list(C.groupby(["grid", "design", "cls", "regime"])) + list(C.assign(regime="all").groupby(["grid", "design", "cls", "regime"])):
        for iv in IV:
            if f"cover_{iv}" not in d or d[f"cover_{iv}"].isna().all():
                continue
            rows.append(dict(grid=grid, design=design, cls=cls, regime=regime, interval=iv, n_cells=len(d), mean_coverage=d[f"cover_{iv}"].mean(),
                             min_coverage=d[f"cover_{iv}"].min(), frac_below_0p90=(d[f"cover_{iv}"] < 0.9).mean(),
                             mean_width=d[f"width_{iv}"].mean(), median_width=d[f"width_{iv}"].median()))
    pd.DataFrame(rows).to_csv("results/summary/c6b_inout.csv", index=False)

    # ---- width law -------------------------------------------------------------------------------------------------------
    # fitted per grid (a coordinate that does not vary in a grid, e.g. n_eff in e7, is left out rather than given a slope); n_eff is only varied in e12
    rows = []
    for grid in C.grid.unique():
        for cls in ["inside", "outside", "all"]:
            for y in ["B_data", "B_oracle", "cstar"]:
                d0 = C[C.grid == grid]
                d0 = d0 if cls == "all" else d0[d0.cls == cls]
                d0 = d0[np.isfinite(d0[y]) & (d0[y] > 0) & (d0.sigma_tot > 0) & (d0.n_eff > 0)]
                if len(d0) < 8:
                    continue
                xs = {"Z": np.log(d0.Z.values), "n_eff": np.log(d0.n_eff.values), "sigma": np.log(d0.sigma_tot.values)}
                use = [k for k, v in xs.items() if np.ptp(v) > 0.5]  # varies by more than a factor 1.6
                X = np.column_stack([np.ones(len(d0))] + [xs[k] for k in use])
                ly = np.log(d0[y].values)
                b_, *_ = np.linalg.lstsq(X, ly, rcond=None)
                res = ly - X @ b_
                cov = np.linalg.pinv(X.T @ X) * res.var(ddof=X.shape[1])
                row = dict(grid=grid, cls=cls, y=y, n_cells=len(d0), predictors="+".join(use), R2=1 - res.var() / ly.var())
                for k, nm in enumerate(use):
                    row[f"slope_log_{nm}"] = b_[k + 1]
                    row[f"se_log_{nm}"] = np.sqrt(max(cov[k + 1, k + 1], 0))
                if len(use) == 3:
                    x1 = np.log(d0.Z ** 2 * d0.sigma_tot / np.sqrt(d0.n_eff)); s1 = np.polyfit(x1, ly, 1)
                    row.update(slope_on_Z2sigma_over_sqrtn=s1[0], R2_one_coordinate=np.corrcoef(x1, ly)[0, 1] ** 2, spearman_one_coordinate=spearmanr(x1, ly)[0])
                rows.append(row)
    pd.DataFrame(rows).to_csv("results/summary/c6b_widthlaw.csv", index=False)

    # ---- false positives and AUC ---------------------------------------------------------------------------------------------
    C["Zbin"] = pd.cut(C.Zsum, [0, 5, 10, 20, 40, 1e9])
    ok = C[(C.mech == "linear") & (~C.positive)]
    rows = []
    for (grid, design, zb), d in ok.groupby(["grid", "design", "Zbin"], observed=True):
        r = dict(grid=grid, design=design, Zsum_bin=str(zb), n_cells=len(d), mean_Zsum=d.Zsum.mean())
        for f in ["flag_d1", "flag_d1_adj", "flag_d1c", "flag_d4"]:
            if f in d and d[f].notna().any():
                r["fpr_" + f[5:]] = d[f].mean()
        rows.append(r)
    fpr = pd.DataFrame(rows)
    fpr.to_csv("results/summary/c6b_fpr.csv", index=False)

    score_cols = {"D1": "d1", "D1 noise-aware": "d1_adj", "D1c (corner mass)": "d1c", "D1-Q": "d1q", "D2": "d2", "D3 (B)": "d3_B", "D4": "d4",
                  "leverage iid-SE": "se_iid_med", "Z": "Z"}
    C["rho_bin"] = pd.cut(C.rho, [-0.01, 0.01, 0.4, 0.6, 0.8, 0.9, 1.0])
    rows = []
    for keys, d in [(("all", "all", "all"), C)] + [((g, k, "all"), x) for (g, k), x in C.groupby(["grid", "design"])] + \
            [((g, k, str(b)), x) for (g, k, b), x in C.groupby(["grid", "design", "rho_bin"], observed=True)] + \
            [((g, k, c), x) for (g, k, c), x in C.groupby(["grid", "design", "cls"])]:
        e = d[d.resolved]
        if len(e) < 10 or e.positive.nunique() < 2:
            continue
        r = dict(grid=keys[0], design=keys[1], group=keys[2], n_cells=len(e), n_pos=int(e.positive.sum()), mean_rho=e.rho.mean())
        for nm, col in score_cols.items():
            v = e[col]
            r["auc " + nm] = roc_auc_score(e.positive, v.fillna(0)) if v.notna().mean() > 0.5 else np.nan
            r["spearman " + nm] = spearmanr(v, e.abs_bias, nan_policy="omit")[0] if v.notna().mean() > 0.5 else np.nan
        rows.append(r)
    auc = pd.DataFrame(rows)
    auc.to_csv("results/summary/c6b_auc.csv", index=False)
    pd.set_option("display.width", 250, "display.max_columns", 40, "display.max_rows", 300)
    print(pd.read_csv("results/summary/c6b_inout.csv").query("regime=='all'").round(3).to_string())
    print(pd.read_csv("results/summary/c6b_widthlaw.csv").round(3).to_string())
    print(fpr.round(3).to_string())
    print(auc.round(3).to_string())


if __name__ == "__main__":
    main()
