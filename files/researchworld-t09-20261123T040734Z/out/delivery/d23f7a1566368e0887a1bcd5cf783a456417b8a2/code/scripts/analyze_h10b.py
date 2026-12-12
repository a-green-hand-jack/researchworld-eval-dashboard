"""Idea rev. 9 items on the A2 replay data (idea-repo#7): H10b and the design-time check. No new grid.
python3 scripts/analyze_h10b.py     needs results/raw/{e7,e11}.parquet, results/raw/bstar_{e7,e11}.parquet, results/summary/{e7,e11}.csv
  c7_h10b_breakdown.csv  per replicate M_b = (|tau_hat| - 1.96 se)/kint (REG-L, sandwich se): share with M_b >= M* (sign certified at the true curvature), median M_b/M*,
                         share with M_b >= M-hat (certified at the data-based curvature), and the share of certified replicates with the right sign; by grid, design p, class
  c7_designtime.csv      per (graph, d, outcome) group of designs on one graph: Spearman of kint (cell mean) and Z with |bias| and RMSE across designs, the design each score picks and its RMSE regret
  c7_designtime_mech.csv the same, summarised by mechanism (median rho, share rho>0, mean regret)"""
import os
import sys

import numpy as np
import pandas as pd
from scipy.stats import spearmanr

sys.path.insert(0, os.path.dirname(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from export_tidy import cell_id, mechanism  # noqa: E402
from analyze_bstar_lib import max_curv  # noqa: E402

OUT = "results/summary/c7_"
INSIDE = {"linear", "concave", "convex"}
SMOOTH = {"concave", "convex"}


def load(grid):
    raw = pd.read_parquet(f"results/raw/{grid}.parquet")
    R0 = int(raw["n_rep_cfg"].iloc[0])
    raw["cell"] = np.arange(len(raw)) // R0
    bs = pd.read_parquet(f"results/raw/bstar_{grid}.parquet")[["cell", "rep", "kint"]]
    raw = raw.merge(bs, on=["cell", "rep"])
    summ = pd.read_csv(f"results/summary/{grid}.csv")
    summ = summ[summ.est == "REG-L"].reset_index(drop=True)
    if "tag" not in summ:
        summ["tag"] = np.nan
    for c in ("out.kind", "out.shape", "out.w2", "out.theta", "out.sigma_alpha", "out.kappa", "design.res", "graph.kw.mu"):
        for d in (raw, summ):
            if c not in d:
                d[c] = np.nan
    summ["cell_id"] = cell_id(summ, grid)
    raw["cell_id"] = cell_id(raw, grid)
    summ["mech"] = summ.apply(mechanism, axis=1)
    summ["Mstar"] = summ.apply(max_curv, axis=1)
    return raw, summ


rows_b, des_rows, cells = [], [], []
for grid in ("e7", "e11"):
    raw, summ = load(grid)
    p = raw.p_obs
    c = ((1 - p) ** 2 + p ** 2) / 2
    raw = raw.merge(summ[["cell_id", "Mstar", "mech"]], on="cell_id")
    raw["Mhat"] = raw.d3_B / c
    raw["Mb"] = (raw["REG-L"].abs() - 1.96 * raw["REG-L_se"]) / raw.kint
    raw["cert"] = raw.Mb > 0
    raw["cert_star"] = raw.Mb >= raw.Mstar
    raw["cert_hat"] = raw.Mb >= raw.Mhat
    raw["right_sign"] = np.sign(raw["REG-L"]) == np.sign(raw.tau)
    raw["inclass"] = raw.mech.isin(INSIDE)
    raw["ratio"] = raw.Mb / raw.Mstar
    ic = raw[raw.inclass & (raw.Mstar > 0)]
    for (des, dp), d in ic.groupby(["design.kind", "design.p"]):
        rows_b.append(dict(grid=grid, design=des, p=dp, n_cells=d.cell_id.nunique(), n_rep=len(d), share_Mb_ge_Mstar=d.cert_star.mean(),
                           median_Mb_over_Mstar=d.ratio.median(), share_Mb_ge_Mhat=d.cert_hat.mean(), share_Mb_pos=d.cert.mean(),
                           wrong_sign_given_cert_star=1 - d.right_sign[d.cert_star].mean() if d.cert_star.any() else np.nan))
    for des, d in ic.groupby("design.kind"):
        rows_b.append(dict(grid=grid, design=des, p="all", n_cells=d.cell_id.nunique(), n_rep=len(d), share_Mb_ge_Mstar=d.cert_star.mean(),
                           median_Mb_over_Mstar=d.ratio.median(), share_Mb_ge_Mhat=d.cert_hat.mean(), share_Mb_pos=d.cert.mean(),
                           wrong_sign_given_cert_star=1 - d.right_sign[d.cert_star].mean() if d.cert_star.any() else np.nan))
    # cell level for the design-time check
    cm = raw.groupby("cell_id")
    t = summ.set_index("cell_id")[["mech", "Mstar", "bias", "rmse", "sd", "scale", "graph.kind", "graph.d", "graph.kw.mu", "design.kind", "design.p", "design.res", "out.kind", "out.shape", "out.kappa", "out.w2"]].copy()
    t["p"] = cm.p_obs.median()
    t["kint"] = cm.kint.mean()
    t["Z"] = np.sqrt(cm.d_eff.median() * (1 - t.p) / t.p)
    t["grid"] = grid
    t["absbias"] = t.bias.abs() / t.scale
    t["rmse_rel"] = t.rmse / t.scale
    cells.append(t.reset_index())
pd.DataFrame(rows_b).to_csv(OUT + "h10b_breakdown.csv", index=False)

T = pd.concat(cells)
T["design_label"] = T["design.kind"] + "|p" + T["design.p"].round(3).astype(str) + "|res" + T["design.res"].fillna(0).astype(str)
# groups: the same graph configuration and outcome; ws any d, sbm at mu = .7 (the default of e7; e11 has mu .7 and GCR by blocks)
T["mu"] = np.where(T["graph.kind"] == "sbm", T["graph.kw.mu"].fillna(0.7), np.nan)
T = T[(T["graph.kind"] == "ws") | ((T["graph.kind"] == "sbm") & (T.mu == 0.7))]
key = ["graph.kind", "graph.d", "mech"]
for k, g in T.groupby(key):
    g = g[g.mech.isin(INSIDE | {"threshold", "count", "2hop-linear", "2hop-convex"})].copy()
    if len(g) < 4:
        continue
    r = dict(graph=k[0], d=k[1], mech=k[2], n_designs=len(g), n_bern=int((g["design.kind"] == "bern").sum()), n_gcr=int((g["design.kind"] == "gcr").sum()))
    for sc in ("kint", "Z"):
        for tgt in ("absbias", "rmse_rel"):
            r[f"rho_{sc}_{tgt}"] = spearmanr(g[sc], g[tgt])[0] if g[sc].nunique() > 1 and g[tgt].nunique() > 1 else np.nan
        gg = g.reset_index(drop=True)
        r[f"pick_{sc}"] = gg.loc[gg[sc].idxmin(), "design_label"]
        r[f"regret_rmse_{sc}"] = gg.loc[gg[sc].idxmin(), "rmse_rel"] / gg.rmse_rel.min() - 1
        r[f"regret_absbias_{sc}"] = gg.loc[gg[sc].idxmin(), "absbias"] - gg.absbias.min()
    gg = g.reset_index(drop=True)
    r["best_rmse"] = gg.loc[gg.rmse_rel.idxmin(), "design_label"]
    r["best_bias"] = gg.loc[gg.absbias.idxmin(), "design_label"]
    # fixed rule: Bernoulli p = .5
    b5 = gg[(gg["design.kind"] == "bern") & (gg["design.p"].round(2) == 0.5)]
    r["regret_rmse_bern50"] = b5.rmse_rel.iloc[0] / gg.rmse_rel.min() - 1 if len(b5) else np.nan
    # matched p = .5, varying only res (GCR) / only p (Bernoulli)
    for nm, sub in (("res_p50", gg[(gg["design.kind"] == "gcr") & (gg["design.p"].round(2) == 0.5)]), ("bern_p", gg[gg["design.kind"] == "bern"])):
        for sc in ("kint", "Z"):
            r[f"rho_{sc}_absbias_{nm}"] = spearmanr(sub[sc], sub.absbias)[0] if len(sub) >= 3 and sub[sc].nunique() > 1 and sub.absbias.nunique() > 1 else np.nan
    des_rows.append(r)
D = pd.DataFrame(des_rows)
D.to_csv(OUT + "designtime.csv", index=False)
rho_cols = [c for c in D.columns if c.startswith(("rho_", "regret_"))]
M = D.groupby("mech").agg(n_groups=("d", "size"), **{c + "_med": (c, "median") for c in rho_cols})
for c in ("rho_kint_absbias", "rho_Z_absbias", "rho_kint_rmse_rel", "rho_Z_rmse_rel"):
    M[c + "_share_pos"] = D.groupby("mech")[c].apply(lambda x: (x > 0).mean())
M.reset_index().to_csv(OUT + "designtime_mech.csv", index=False)
pd.set_option("display.width", 250, "display.max_columns", 40, "display.max_rows", 300)
print(pd.read_csv(OUT + "h10b_breakdown.csv").round(3).to_string())
print(D.round(2).to_string())
print(M.round(2).to_string())
