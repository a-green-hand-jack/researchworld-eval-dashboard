"""PREREG amendment A2 (idea-repo#7, H10): the exact worst-case bias of the REG-L weights, M * int|K|, as an interval and as a design-only score.
python3 scripts/analyze_bstar.py [e7 e11]   needs results/raw/bstar_<grid>.parquet (scripts/replay_bstar.py)
  c7_bstar_cover.csv  coverage / width of iid, sandwich, constant-B, oracle constant-B, B*(M-hat), B*(M*) by design (grid), class (in / out), and all cells
  c7_bstar_score.csv  within-mechanism Spearman of kint, M* kint, Z, (1-p)^2+p^2)/2 with |bias|/scale, and AUC against the positive label
  c7_bstar_loose.csv  |bias| / (M* kint) per in-class cell with M* > 0 (and the constant-B version): median, range, violations
  c7_bstar_cells.csv  per-cell medians"""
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
OUT = "results/summary/c7_bstar_"
INSIDE = {"linear", "concave", "convex"}


def max_curv(row):
    if row["out.kind"] == "count":
        return 0.0
    k, sh = row["out.kappa"], row["out.shape"]
    w2 = 0.0 if pd.isna(row["out.w2"]) else row["out.w2"]
    k = 0.0 if pd.isna(k) else k
    if k == 0:
        return 0.0
    g = np.linspace(0, 1, 4001)
    th = 0.5 if pd.isna(row.get("out.theta")) else row["out.theta"]
    h2 = np.abs(np.diff(shape_h(g, sh, th), 2) / (g[1] - g[0]) ** 2)
    return float(row["out.gamma"] * (1 - w2) * k * h2.max())


def load(grid):
    raw = pd.read_parquet(f"results/raw/{grid}.parquet")
    R0 = int(raw["n_rep_cfg"].iloc[0])
    raw["cell"] = np.arange(len(raw)) // R0
    bs = pd.read_parquet(f"results/raw/bstar_{grid}.parquet")[["cell", "rep", "kint", "kmax"]]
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


rows_cov, rows_score, rows_loose, cells = [], [], [], []
for grid in GRIDS:
    raw, summ = load(grid)
    p = raw.p_obs
    c = ((1 - p) ** 2 + p ** 2) / 2
    raw = raw.merge(summ[["cell_id", "Mstar", "mech", "bias", "scale", "bias_se"]], on="cell_id")
    raw["Mhat"] = raw.d3_B / c
    raw["err"] = raw["REG-L"] - raw["tau"]
    hs = 1.96 * raw["REG-L_se"]
    half = {"iid": 1.96 * raw["REG-L_se_iid"], "sandwich": hs, "constB": hs + raw.d3_B, "oracle_constB": hs + raw.Mstar * c,
            "Bstar_Mhat": hs + raw.Mhat * raw.kint, "Bstar_Mstar": hs + raw.Mstar * raw.kint}
    for k, v in half.items():
        raw["hit_" + k] = raw.err.abs() <= v
        raw["w_" + k] = 2 * v
    raw["inclass"] = raw.mech.isin(INSIDE)
    cm = raw.groupby("cell_id")
    t = summ.set_index("cell_id")[["mech", "Mstar", "bias", "scale", "bias_se"]].copy()
    t["design"] = raw.groupby("cell_id")["design.kind"].first()
    t["p"] = cm["p_obs"].median(); t["Z"] = cm["d_eff"].median() if "d_eff" in raw else np.nan
    t["Z"] = np.sqrt(cm["d_eff"].median() * (1 - t.p) / t.p)
    t["kint"] = cm["kint"].median(); t["kint_mean"] = cm["kint"].mean(); t["const"] = ((1 - t.p) ** 2 + t.p ** 2) / 2
    t["Mhat"] = cm["Mhat"].median()
    t["B_const"] = cm["d3_B"].median()
    t["B_star_Mstar"] = t.Mstar * t.kint
    t["B_star_Mstar_mean"] = t.Mstar * t.kint_mean      # the theorem bounds the replicate-mean bias: |mean err| <= M* mean(kint)
    t["B_star_Mhat"] = (raw.Mhat * raw.kint).groupby(raw.cell_id).median()
    t["absbias_rel"] = t.bias.abs() / t.scale
    t["inclass"] = t.mech.isin(INSIDE)
    t["grid"] = grid
    for k in half:
        t["cover_" + k] = cm["hit_" + k].mean(); t["width_" + k] = cm["w_" + k].mean(); t["medwidth_" + k] = cm["w_" + k].median()
    t["resolved"] = t.bias.abs() > 2 * t.bias_se
    t["positive"] = t.bias.abs() > 0.10 * t.scale
    cells.append(t.reset_index())
    for des, d in t.groupby("design"):
        for cls, dd in [("in-class", t[(t.design == des) & t.inclass]), ("out-of-class", t[(t.design == des) & ~t.inclass]), ("all", t[t.design == des])]:
            wi = dd["width_iid"].mean()
            for k in half:
                rows_cov.append(dict(grid=grid, design=des, cls=cls, interval=k, n_cells=len(dd), mean_cover=dd["cover_" + k].mean(),
                                     frac_cells_below_0p90=(dd["cover_" + k] < 0.9).mean(), mean_width=dd["width_" + k].mean(),
                                     width_ratio_iid=dd["width_" + k].mean() / wi,
                                     width_ratio_iid_median_rep=dd["medwidth_" + k].mean() / dd["medwidth_iid"].mean()))
        d = t[t.design == des]
        for mech, dm in d.groupby("mech"):
            r = dict(grid=grid, design=des, mech=mech, n_cells=len(dm))
            for sc, col in [("kint", "kint"), ("Mstar_kint", "B_star_Mstar"), ("Z", "Z"), ("const_B", "const"), ("B_star_Mhat", "B_star_Mhat"), ("B_const_data", "B_const")]:
                x = dm[col]
                r["rho_" + sc] = spearmanr(x, dm.absbias_rel)[0] if x.nunique() > 1 and dm.absbias_rel.nunique() > 1 else np.nan
            rows_score.append(r)
        rs = d[d.resolved]
        if rs.positive.nunique() > 1:
            r = dict(grid=grid, design=des, mech="(all resolved)", n_cells=len(rs), n_pos=int(rs.positive.sum()))
            for sc, col in [("kint", "kint"), ("Mstar_kint", "B_star_Mstar"), ("Z", "Z"), ("const_B", "const"), ("B_star_Mhat", "B_star_Mhat"), ("B_const_data", "B_const")]:
                r["auc_" + sc] = roc_auc_score(rs.positive, rs[col])
            rows_score.append(r)
        ic = d[d.inclass & (d.Mstar > 0)]
        for nm, col in [("M*kint (cell median, as registered)", "B_star_Mstar"), ("M*kint (cell mean, the bound on the mean error)", "B_star_Mstar_mean"),
                        ("constant ((1-p)^2+p^2)/2 M*", None)]:
            den = ic[col] if col else ic.Mstar * ic.const
            ratio = ic.bias.abs() / den
            res = ic[ic.resolved]
            dres = res[col] if col else res.Mstar * res.const
            rows_loose.append(dict(grid=grid, design=des, bound=nm, n_cells=len(ic), median_ratio=ratio.median(), min=ratio.min(), max=ratio.max(),
                                   median_ratio_resolved=(res.bias.abs() / dres).median(),
                                   violations_2se=int(((ic.bias.abs() - 2 * ic.bias_se) > den).sum())))
pd.DataFrame(rows_cov).to_csv(OUT + "cover.csv", index=False)
pd.DataFrame(rows_score).to_csv(OUT + "score.csv", index=False)
pd.DataFrame(rows_loose).to_csv(OUT + "loose.csv", index=False)
pd.concat(cells).to_csv(OUT + "cells.csv", index=False)
pd.set_option("display.width", 250, "display.max_columns", 30, "display.max_rows", 300)
for n in ("cover", "score", "loose"):
    print(n); print(pd.read_csv(OUT + n + ".csv").round(3).to_string())
