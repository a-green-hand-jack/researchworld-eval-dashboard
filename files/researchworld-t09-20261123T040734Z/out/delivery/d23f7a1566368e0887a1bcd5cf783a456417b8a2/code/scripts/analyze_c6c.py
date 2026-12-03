"""H6' audit of the diagnostics (PREREG A1.1, A1.2, A1.4) on e7 (Bernoulli) and e11 (graph cluster randomisation), same rule on both.
python3 scripts/analyze_c6c.py [grid ...] -> results/summary/c6c_<what>.csv   (what: auc, flag, cover, fpr, cells)
Positive = |bias of REG-L| > 0.10 * scale; AUC and precision/recall on cells whose bias is resolved (|bias| > 2 MC-SE), as in analyze_c6.py.
Z uses the mean degree on Bernoulli grids and the effective degree d_eff (PREREG A1.4) under graph cluster randomisation."""
import sys
import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score

GRIDS = sys.argv[1:] or ["e7", "e11"]
CELL = ["graph.kind", "graph.n", "graph.d", "graph.kw.mu", "out.kind", "out.kappa", "out.shape", "out.w2", "out.sigma", "out.sigma_alpha",
        "out.gamma", "design.kind", "design.p", "design.res", "design.labels"]
OUT = "results/summary/c6c_"


def mech(r):
    if r["out.kind"] == "count":
        return "count"
    if r["out.shape"] == "thresh":
        return "thresh"
    if r["out.shape"] == "concave":
        return "concave"
    if r["out.shape"] == "convex":
        return "convex-2hop" if r["out.w2"] == 0.5 else "convex"
    return "linear"


def load(g):
    raw = pd.read_parquet(f"results/raw/{g}.parquet")
    summ = pd.read_csv(f"results/summary/{g}.csv")
    summ = summ[summ.est == "REG-L"].reset_index(drop=True)
    cols = [c for c in CELL if c in raw.columns and c in summ.columns]
    for c in cols:
        if raw[c].dtype == object or summ[c].dtype == object:
            raw[c] = raw[c].astype(str); summ[c] = summ[c].astype(str)
    raw["_c"] = raw.groupby(cols, dropna=False).ngroup()
    cid = raw.groupby("_c")[cols].first().reset_index().merge(
        summ[cols + ["bias", "bias_se", "scale", "sd", "rho", "d_eff"] + [c for c in summ.columns if c.startswith(("cover_", "width_")) and not c.endswith(("_lo", "_hi"))]],
        on=cols, how="left", suffixes=("", "_s"))
    assert cid.bias.notna().all() and len(cid) == len(summ), (g, len(cid), len(summ))
    cid["mech"] = cid.apply(mech, axis=1)
    cid["rho_s"] = cid["rho"]
    raw = raw.merge(cid[["_c", "mech", "bias", "bias_se", "scale"]], on="_c")
    bern = raw["design.kind"].iloc[0] == "bern" if "design.kind" in raw else True
    deff = raw["d_mean"] if bern else raw["d_eff"]
    raw["Z"] = np.sqrt(deff * (1 - raw["p_obs"]) / raw["p_obs"])
    for c in ("d1c", "d1_se"):    # e7 predates A1: no D1c / noise-aware D1 there
        if c not in raw:
            raw[c] = np.nan
    raw["d1na"] = np.maximum(raw["d1"] - raw["d1_se"], 0)
    raw["thr"] = 0.10 * np.maximum(raw["REG-L"].abs(), raw["sd_y"])
    return raw, cid.set_index("_c")


SC = {"D1": "d1", "D1c": "d1c", "D1 noise-aware": "d1na", "D1 (REG-Q)": "d1q", "D2": "d2", "D3": "d3_B", "leverage SE": "REG-L_se_iid", "Z": "Z"}
auc_rows, flag_rows, cov_rows, fpr_rows, cell_all = [], [], [], [], []
for g in GRIDS:
    raw, cid = load(g)
    cells = cid.join(raw.groupby("_c")[list(SC.values())].median())
    cells["abs_bias"] = cells.bias.abs()
    cells["positive"] = cells.abs_bias > 0.10 * cells.scale
    cells["resolved"] = cells.abs_bias > 2 * cells.bias_se
    cells["grid"] = g
    cells["inclass"] = cells.mech.isin(["linear", "convex", "concave"])
    ev = cells[cells.resolved]
    print(g, "cells", len(cells), "resolved", len(ev), "positives", int(ev.positive.sum()), "base rate", round(ev.positive.mean(), 3))
    groups = [("all", ev)] + [(k, ev[ev.mech == k]) for k in sorted(ev.mech.unique())] + [("in-class", ev[ev.inclass])]
    if "rho" in ev:
        q = ev.rho.quantile([1 / 3, 2 / 3]).values
        groups += [(f"rho tercile {i}", ev[(ev.rho >= lo) & (ev.rho < hi)]) for i, (lo, hi) in
                   enumerate(zip([-1, q[0], q[1]], [q[0], q[1], 9]))] if g != "e7" else []
    for gn, e in groups:
        r = dict(grid=g, group=gn, n=len(e), n_pos=int(e.positive.sum()))
        for nm, col in SC.items():
            ok = e[col].notna()
            r["auc " + nm] = roc_auc_score(e.positive[ok], e[col][ok]) if 0 < e.positive[ok].sum() < ok.sum() else np.nan
        auc_rows.append(r)
    for nm in ("D1", "D1c", "D1 noise-aware", "D1 (REG-Q)", "D2"):
        col = SC[nm]
        sc = raw[col]
        fl = ((sc > raw.thr) & sc.notna()).groupby(raw._c).mean().reindex(ev.index) > 0.5
        tp = int((fl & ev.positive).sum()); fp = int((fl & ~ev.positive).sum()); fn = int((~fl & ev.positive).sum())
        flag_rows.append(dict(grid=g, score=nm, n_cells=len(ev), n_pos=int(ev.positive.sum()), tp=tp, fp=fp, fn=fn,
                              precision=tp / max(tp + fp, 1), recall=tp / max(tp + fn, 1)))
    # false-positive rate vs Z on the correct-model cells (linear response; positive := |bias| <= 0.10 scale)
    lin = cells[(cells.mech == "linear") & ~cells.positive]
    for nm in ("D1", "D1c", "D1 noise-aware"):
        col = SC[nm]
        fr = ((raw[col] > raw.thr) & raw[col].notna()).groupby(raw._c).mean().reindex(lin.index)
        zb = pd.cut(lin.Z, [0, 2, 4, 6, 9, 100])
        for b, d in fr.groupby(zb, observed=True):
            fpr_rows.append(dict(grid=g, score=nm, Z_bin=str(b), n_cells=len(d), mean_flag_rate=d.mean(), frac_cells_flagged=(d > 0.5).mean()))
    for ic, d in [("in-class", cells[cells.inclass]), ("out-of-class", cells[~cells.inclass]), ("all", cells)]:
        for iv in ("iid", "sandwich", "bootstrap", "blockboot", "biasaware"):
            if f"cover_{iv}" in d:
                cov_rows.append(dict(grid=g, cls=ic, interval=iv, n_cells=len(d), mean_cover=d[f"cover_{iv}"].mean(),
                                     frac_cells_below_0p90=(d[f"cover_{iv}"] < 0.9).mean(), mean_width=d[f"width_{iv}"].mean()))
    cell_all.append(cells.reset_index(drop=True))
pd.DataFrame(auc_rows).to_csv(OUT + "auc.csv", index=False)
pd.DataFrame(flag_rows).to_csv(OUT + "flag.csv", index=False)
pd.DataFrame(fpr_rows).to_csv(OUT + "fpr.csv", index=False)
pd.DataFrame(cov_rows).to_csv(OUT + "cover.csv", index=False)
pd.concat(cell_all).to_csv(OUT + "cells.csv", index=False)
# bias at matched p: the GCR grid is mostly p = .5, where the Bernoulli bias of a symmetric response is also ~0
_all = pd.concat(cell_all)
_all["rb"] = _all.abs_bias / _all.scale
_all["above"] = _all.rb > 0.10
byp = (_all.groupby(["grid", "mech", "design.p"] if "grid" in _all else ["design.kind", "mech", "design.p"])
       .agg(n_cells=("rb", "size"), median_rel_bias=("rb", "median"), max_rel_bias=("rb", "max"),
            share_above_0p10=("above", "mean"), median_Z=("Z", "median")).reset_index())
byp.to_csv(OUT + "byp.csv", index=False)
pd.set_option("display.width", 250, "display.max_columns", 30, "display.max_rows", 300)
for n in ("auc", "flag", "fpr", "cover"):
    print(n); print(pd.read_csv(OUT + n + ".csv").round(3).to_string())

print("byp"); print(byp.round(3).to_string())
