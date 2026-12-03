"""C6 evaluation of the pre-registered diagnostic and bias-aware interval (PREREG.md) on grid e7.
python3 scripts/analyze_c6.py -> results/summary/c6_rank.csv, c6_flag.csv, c6_cover.csv, c6_cover_cells.csv
Thresholds and definitions are those of PREREG.md; nothing here is tuned on e7 except the oracle baseline thresholds
(which PREREG.md grants to the baselines)."""
import numpy as np
import pandas as pd
from scipy.stats import spearmanr
from sklearn.metrics import roc_auc_score

raw = pd.read_parquet("results/raw/e7.parquet")
summ = pd.read_csv("results/summary/e7.csv")
summ = summ[summ.est == "REG-L"].reset_index(drop=True)
CELL = ["graph.kind", "graph.n", "graph.d", "out.kind", "out.kappa", "out.shape", "out.w2", "out.sigma", "out.sigma_alpha",
        "out.gamma", "design.kind", "design.p"]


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


summ["mech"] = summ.apply(mech, axis=1)
raw["_c"] = raw.groupby(CELL, dropna=False).ngroup()
keys = raw.groupby(CELL, dropna=False).ngroup().unique()
# align cells of raw and summary by merge on CELL columns
cid = raw.groupby("_c")[CELL].first().reset_index()
cid = cid.merge(summ[CELL + ["mech", "bias", "bias_se", "scale", "sd", "d_mean"]], on=CELL, how="left")
assert cid.bias.notna().all() and len(cid) == len(summ)
raw = raw.merge(cid[["_c", "mech", "bias", "bias_se", "scale", "sd"]], on="_c")
raw["abs_err"] = (raw["REG-L"] - raw["tau"]).abs()
raw["p_hat"] = raw["p_obs"]
raw["Zcorner"] = np.sqrt(raw["d_mean"] * (1 - raw["p_hat"]) / raw["p_hat"])
raw["thr"] = 0.10 * np.maximum(raw["REG-L"].abs(), raw["sd_y"])

SCORES = {"D1 extrapolation": "d1", "D1 (REG-Q audited)": "d1q", "D2 family spread": "d2", "D3 curvature bound B": "d3_B",
          "leverage iid-SE (baseline a)": "REG-L_se_iid", "corner distance Z (baseline b)": "Zcorner"}
g = raw.groupby("_c")
med = g[list(SCORES.values())].median()
cells = cid.set_index("_c").join(med)
cells["abs_bias"] = cells.bias.abs()
cells["positive"] = cells.abs_bias > 0.10 * cells.scale
cells["resolved"] = cells.abs_bias > 2 * cells.bias_se

# ---- rank correlations -------------------------------------------------------------------------------------------
rows = []
for name, col in SCORES.items():
    for grp, m in [("all", cells.index == cells.index)] + [(k, cells.mech == k) for k in sorted(cells.mech.unique())]:
        c = cells[m]
        rho, pv = spearmanr(c[col], c.abs_bias)
        rows.append(dict(score=name, group=grp, level="cell", n=len(c), spearman=rho, p=pv))
    pr = raw.groupby("_c").apply(lambda d: spearmanr(d[col], d.abs_err)[0] if d[col].nunique() > 1 else np.nan)
    rows.append(dict(score=name, group="all", level="replicate (median over cells of within-cell rho)", n=int(pr.notna().sum()),
                     spearman=float(pr.median()), p=np.nan))
    rho, pv = spearmanr(raw[col], raw.abs_err, nan_policy="omit")
    rows.append(dict(score=name, group="all", level="replicate pooled", n=len(raw), spearman=rho, p=pv))
rk = pd.DataFrame(rows)
rk.to_csv("results/summary/c6_rank.csv", index=False)

# ---- flag performance -------------------------------------------------------------------------------------------
def prf(flag, pos):
    tp = int((flag & pos).sum()); fp = int((flag & ~pos).sum()); fn = int((~flag & pos).sum())
    return tp, fp, fn, tp / max(tp + fp, 1), tp / max(tp + fn, 1)


def boot_auc(e, cols, B=2000, seed=0):
    """Cell bootstrap (cells are the unit): percentile 95% CI of the AUC of each column, and of AUC(col) - AUC(corner Z), same resamples."""
    rng = np.random.default_rng(seed)
    y = e.positive.to_numpy(); X = {c: e[c].to_numpy() for c in cols}; n = len(e)
    out = {c: [] for c in cols}
    for _ in range(B):
        i = rng.integers(0, n, n)
        if y[i].min() == y[i].max():
            continue
        for c in cols:
            out[c].append(roc_auc_score(y[i], X[c][i]))
    return {c: np.array(v) for c, v in out.items()}


ev = cells[cells.resolved]    # PREREG: cells with |bias| <= 2 MC-SE excluded from precision/recall (positives are all resolved: 0.1*scale >> 2 SE)
rows = []
bt = boot_auc(ev, list(SCORES.values()))
zcol = SCORES["corner distance Z (baseline b)"] if "corner distance Z (baseline b)" in SCORES else list(SCORES.values())[-1]
for name, col in SCORES.items():
    auc = roc_auc_score(ev.positive, ev[col])
    lo, hi = np.percentile(bt[col], [2.5, 97.5])
    dl, dh = np.percentile(bt[col] - bt[zcol], [2.5, 97.5])
    # pre-registered rule applies to D1, D2 (flag per replicate; cell flagged if the majority of replicates is flagged)
    if col in ("d1", "d1q", "d2"):
        fl = (raw[col] > raw["thr"]).groupby(raw._c).mean().reindex(ev.index) > 0.5
        tp, fp, fn, pr_, rc = prf(fl, ev.positive)
        rows.append(dict(score=name, rule="pre-registered 0.10*max(|tau_hat|,sd_y)", n_cells=len(ev), n_pos=int(ev.positive.sum()),
                         tp=tp, fp=fp, fn=fn, precision=pr_, recall=rc, auc=auc, auc_lo=lo, auc_hi=hi, auc_minus_Z_lo=dl, auc_minus_Z_hi=dh))
    # oracle threshold (Youden J = recall - false-positive rate on the median score; best-F1 degenerates to flag-everything at a base rate of 0.82)
    best = None
    npos, nneg = int(ev.positive.sum()), int((~ev.positive).sum())
    for t in np.unique(ev[col].dropna()):
        fl = ev[col] >= t
        tp, fp, fn, pr_, rc = prf(fl, ev.positive)
        j = rc - fp / nneg
        if best is None or j > best[0]:
            best = (j, t, tp, fp, fn, pr_, rc)
    rows.append(dict(score=name, rule=f"oracle Youden-J threshold ({best[1]:.3g})", n_cells=len(ev), n_pos=int(ev.positive.sum()),
                     tp=best[2], fp=best[3], fn=best[4], precision=best[5], recall=best[6], auc=auc, auc_lo=lo, auc_hi=hi, auc_minus_Z_lo=dl, auc_minus_Z_hi=dh))
fl = pd.DataFrame(rows)
fl.to_csv("results/summary/c6_flag.csv", index=False)

# AUC by mechanism (within-mechanism, threshold-free)
rows = []
for k in sorted(cells.mech.unique()):
    e = ev[ev.mech == k]
    r = dict(mech=k, n=len(e), n_pos=int(e.positive.sum()))
    ok = 0 < e.positive.sum() < len(e)
    bm = boot_auc(e, list(SCORES.values()), seed=1) if ok else None
    for name, col in SCORES.items():
        r["auc " + name] = roc_auc_score(e.positive, e[col]) if ok else np.nan
        r["auc_lo " + name], r["auc_hi " + name] = np.percentile(bm[col], [2.5, 97.5]) if ok and len(bm[col]) else (np.nan, np.nan)
    rows.append(r)
pd.DataFrame(rows).to_csv("results/summary/c6_auc_by_mech.csv", index=False)

# ---- intervals ----------------------------------------------------------------------------------------------------
cells["regime"] = np.where(cells.abs_bias <= 0.5 * cells.sd, "variance-dominated",
                           np.where(cells.abs_bias > 2 * cells.sd, "bias-dominated", "between"))
IV = {"iid OLS": "iid", "network sandwich": "sandwich", "pairs bootstrap": "bootstrap", "Louvain block bootstrap": "blockboot",
      "sandwich + B (pre-registered)": "biasaware"}
cs = summ.set_index(summ.index)
sm = cid.set_index("_c")[CELL].merge(summ[CELL + [f"cover_{v}" for v in IV.values()] + [f"width_{v}" for v in IV.values()]], on=CELL).set_index(cid["_c"])
for v in IV.values():
    cells[f"cover_{v}"] = sm[f"cover_{v}"].values
    cells[f"width_{v}"] = sm[f"width_{v}"].values
cells.reset_index().to_csv("results/summary/c6_cover_cells.csv", index=False)
rows = []
for grp, key in [("regime", "regime"), ("mech", "mech"), ("all", None)]:
    groups = [(k, d) for k, d in cells.groupby(key)] if key else [("all", cells)]
    for k, d in groups:
        for nm, v in IV.items():
            rows.append(dict(by=grp, group=k, interval=nm, n_cells=len(d), mean_coverage=d[f"cover_{v}"].mean(),
                             min_coverage=d[f"cover_{v}"].min(), frac_cells_below_0p90=(d[f"cover_{v}"] < 0.90).mean(),
                             mean_width=d[f"width_{v}"].mean(), median_width=d[f"width_{v}"].median()))
cv = pd.DataFrame(rows)
# width-matched control: inflate the iid-SE and sandwich interval half-widths by a constant k so that mean width equals biasaware
for base, col in [("sandwich", "REG-L_se"), ("iid", "REG-L_se_iid")]:
    w_t = (2 * (1.96 * raw["REG-L_se"] + raw["d3_B"])).mean()
    k = w_t / (2 * 1.96 * raw[col]).mean()
    hit = ((raw["REG-L"] - raw["tau"]).abs() <= k * 1.96 * raw[col])
    c = hit.groupby(raw._c).mean()
    d = cells.assign(cov=c)
    for grp, key in [("regime", "regime"), ("mech", "mech"), ("all", None)]:
        groups = [(kk, dd) for kk, dd in d.groupby(key)] if key else [("all", d)]
        for kk, dd in groups:
            cv = pd.concat([cv, pd.DataFrame([dict(by=grp, group=kk, interval=f"{base} SE x{k:.2f} (width-matched to B-interval)", n_cells=len(dd),
                                                   mean_coverage=dd["cov"].mean(), min_coverage=dd["cov"].min(),
                                                   frac_cells_below_0p90=(dd["cov"] < 0.90).mean(),
                                                   mean_width=float((2 * k * 1.96 * raw[col]).mean()), median_width=np.nan)])])
cv.to_csv("results/summary/c6_cover.csv", index=False)
# how tight is B?  median over cells of B/|bias| in bias-dominated cells, share of cells with B >= |bias|
b = cells[cells.regime == "bias-dominated"]
print("B/|bias| bias-dominated: median", (b.d3_B / b.abs_bias).median(), "share B>=|bias|", (b.d3_B >= b.abs_bias).mean())
print("by mech share B>=|bias| (bias-dominated):\n", b.groupby("mech").apply(lambda d: pd.Series(dict(n=len(d), share=(d.d3_B >= d.abs_bias).mean(), med_ratio=(d.d3_B / d.abs_bias).median()))))
f = cells[cells.cover_biasaware < 0.90]
print("bias-aware failure cells", len(f))
for k in ["graph.kind", "design.p", "graph.d", "out.sigma", "graph.n"]:
    print(f.groupby(k).size().to_dict(), "of", cells.groupby(k).size().to_dict())
cells[["mech", "d3_B", "abs_bias"]].assign(ratio=cells.d3_B / cells.abs_bias).to_csv("results/summary/c6_B_vs_bias.csv")
pd.set_option("display.width", 250, "display.max_columns", 30, "display.max_rows", 200)
print(cells.regime.value_counts()); print(cells.mech.value_counts()); print(cells.positive.mean(), cells.resolved.mean())
print(rk.round(3).to_string()); print(fl.round(3).to_string())
print(pd.read_csv("results/summary/c6_auc_by_mech.csv").round(2).to_string())
print(cv.round(3).to_string())
