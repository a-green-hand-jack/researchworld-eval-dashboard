"""C5: operating characteristics of data-computable diagnostics for the error of the regression GATE estimate, per feature map and
at three error thresholds, evaluated on held-out groups (leave-one-mechanism-out and leave-one-graph-out); abstention rules
(no rule, SE rule, SE + held-out model-disagreement cut, curvature-bound rule of the Brief at B = true, 2x, 0.5x) with false-safe rates and
cell-clustered bootstrap intervals.
Writes results/summary_c5_auc.csv (fraction map; targets |err|>.25 and the bias-driven |cell bias|>.15: the file Fig. 6 reads), summary_c5_auc_by_map.csv, summary_c5_falsesafe.csv,
summary_c5_curvature_rule.csv, summary_c5_bound_tightness.csv."""
import glob
import os
import warnings

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

import sys
sys.path.insert(0, ".")
from gatelib import mechanisms as mechs

warnings.filterwarnings("ignore")
R = os.path.join(os.path.dirname(__file__), "..", "results")
df = pd.concat([pd.read_csv(f) for f in sorted(glob.glob(f"{R}/diag_*.csv"))], ignore_index=True)
MAPS = ["frac", "frac_quad", "count_dm", "both", "count", "frac_deg"]
THRS = (0.25, 0.15, 0.50)               # primary threshold first
SE_CUT = {0.25: 0.20, 0.15: 0.12, 0.50: 0.40}   # SE rule "1.96 SE < cut": cut = 0.8 x threshold
NB = 100                                 # cell-block bootstrap replicates for AUC
NBF = 2000                               # for the rates
CELL = ["graph", "mech", "dbar", "beta_deg", "p"]
df["cell"] = df.groupby(CELL).ngroup()
ncell = df.cell.max() + 1
idx_by = [np.where(df.cell.values == c)[0] for c in range(ncell)]
df["lbd"] = np.log(df.dbar)
df["pn"] = df.p
df["unc010"] = 1 - df.cov010
df["unc025"] = 1 - df.cov025
df["gap_"] = df.gap
for m in MAPS:
    df[f"lse__{m}"] = np.log(df[f"se__{m}"])
    df[f"llev__{m}"] = np.log(df[f"lev__{m}"])
    df[f"ldis__{m}"] = np.log(df[f"dis__{m}"] + 1e-6)
print("replicates", len(df), "cells", ncell, "graphs", sorted(df.graph.unique()), "mechanisms", sorted(df.mech.unique()))
print("share |err|>thr by map:", {m: {t: round(float((df[f"err__{m}"].abs() > t).mean()), 3) for t in THRS} for m in MAPS})


def sets_for(m):
    return {
        "trivial (mean degree, p)": ["lbd", "pn"],
        "bootstrap/HC SE only": [f"lse__{m}"],
        "trivial + SE": ["lbd", "pn", f"lse__{m}"],
        "leverage + endpoint coverage": [f"llev__{m}", "unc010", "unc025", "gap_"],
        "model disagreement": [f"ldis__{m}"],
        "disagreement + SE": [f"ldis__{m}", f"lse__{m}"],
        "all": ["lbd", "pn", f"lse__{m}", f"llev__{m}", "unc010", "unc025", "gap_", f"ldis__{m}"],
    }


def heldout_pred(cols, key, y):
    pred = np.full(len(df), np.nan)
    for g in df[key].unique():
        te = (df[key] == g).values
        if len(np.unique(y[~te])) < 2:
            continue
        clf = make_pipeline(StandardScaler(), LogisticRegression(C=1.0, max_iter=500))
        clf.fit(df.loc[~te, cols], y[~te])
        pred[te] = clf.predict_proba(df.loc[te, cols])[:, 1]
    return pred


rng = np.random.default_rng(0)
picks = [rng.integers(0, ncell, ncell) for _ in range(NB)]
rows = []
for m in MAPS:
    cb_m = df.groupby("cell")[f"err__{m}"].transform("mean").abs()   # |mean error over the cell's replicates|: the bias-driven target
    for tname, thr in [(t, h) for h in THRS for t in ("err", "cellbias")]:
        y = ((df[f"err__{m}"].abs() if tname == "err" else cb_m) > thr).astype(int).values
        tlabel = f"|err|>{thr}" if tname == "err" else f"|cell bias|>{thr}"
        for scheme, key in [("leave-one-mechanism-out", "mech"), ("leave-one-graph-out", "graph")]:
            for name, cols in sets_for(m).items():
                pred = heldout_pred(cols, key, y)
                ok = ~np.isnan(pred)
                auc = roc_auc_score(y[ok], pred[ok])
                bs = []
                for pk in picks:
                    ii = np.concatenate([idx_by[c] for c in pk])
                    ii = ii[ok[ii]]
                    if y[ii].min() == y[ii].max():
                        continue
                    bs.append(roc_auc_score(y[ii], pred[ii]))
                rows.append(dict(feature_map=m, target=tlabel, thr=thr, scheme=scheme, predictors=name, auc=auc,
                                 auc_lo=np.percentile(bs, 2.5), auc_hi=np.percentile(bs, 97.5), n=int(ok.sum()), base_rate=y.mean()))
    print("auc done", m, flush=True)
auc = pd.DataFrame(rows)
auc.to_csv(f"{R}/summary_c5_auc_by_map.csv", index=False)
auc[(auc.feature_map == "frac") & (auc.target.isin(["|err|>0.25", "|cell bias|>0.15"]))].drop(columns="feature_map").to_csv(f"{R}/summary_c5_auc.csv", index=False)
pd.set_option("display.width", 250)
print(auc[(auc.thr == 0.25) & auc.target.str.startswith("|err")].pivot_table(index=["scheme", "predictors"], columns="feature_map", values="auc").round(3).to_string())
print("\nAUC of the SE alone, by threshold")
print(auc[auc.predictors == "bootstrap/HC SE only"].pivot_table(index=["target", "scheme", "thr"], columns="feature_map", values="auc").round(3).to_string())
print("AUC of trivial (mean degree, p), by threshold")
print(auc[auc.predictors == "trivial (mean degree, p)"].pivot_table(index=["target", "scheme", "thr"], columns="feature_map", values="auc").round(3).to_string())

# ---------------------------------------------------------------- abstention rules
cellsum = df.groupby("cell").size().values


def rate_ci(safe, bad, label, extra):
    """false-safe = P(bad | called safe), share safe = P(safe); bootstrap over cells (replicates inside a cell are correlated)."""
    ns = np.bincount(df.cell.values, weights=safe.astype(float), minlength=ncell)
    nb = np.bincount(df.cell.values, weights=(safe & bad).astype(float), minlength=ncell)
    tot = cellsum.astype(float)
    rr = np.random.default_rng(1)
    fs, sh = [], []
    for _ in range(NBF):
        pk = rr.integers(0, ncell, ncell)
        s, b = ns[pk].sum(), nb[pk].sum()
        sh.append(s / tot[pk].sum())
        if s > 0:
            fs.append(b / s)
    r = dict(rule=label, n=int(safe.sum()), frac_of_all=safe.mean(), frac_of_all_lo=np.percentile(sh, 2.5), frac_of_all_hi=np.percentile(sh, 97.5),
             false_safe=(safe & bad).sum() / max(1, safe.sum()) if safe.sum() else np.nan,
             false_safe_lo=np.percentile(fs, 2.5) if len(fs) > 50 else np.nan, false_safe_hi=np.percentile(fs, 97.5) if len(fs) > 50 else np.nan,
             cells_with_safe_call=int((ns > 0).sum()))
    r.update(extra)
    return r


def heldout_cut(vals, mask_tr_base, key, q):
    """per held-out group, cut = (1-q) quantile of `vals` among SE-precise replicates of the OTHER groups"""
    cut = np.full(len(df), np.nan)
    for g in df[key].unique():
        te = (df[key] == g).values
        tr = vals[(~te) & mask_tr_base]
        cut[te] = np.quantile(tr, 1 - q) if len(tr) else np.nan   # no SE-precise replicate elsewhere: nothing is called safe
    return cut


# curvature bounds B = max |h''| of the mechanism's exposure-response in F (per unit), by numerical differences
Btrue = {mn: mechs.curvature_bound(mn) for mn in sorted(df.mech.unique())}
print("\ncurvature bounds B = max|h''| in F:", {k: round(v, 3) for k, v in Btrue.items()})
fsrows, crows = [], []
for thr in THRS:
    se_cut = SE_CUT[thr]
    for m in MAPS:
        err = df[f"err__{m}"].abs().values
        bad = err > thr
        se_safe = (1.96 * df[f"se__{m}"].values) < se_cut
        base = dict(feature_map=m, thr=thr, heldout="NA")
        fsrows.append(rate_ci(np.ones(len(df), bool), bad, "no rule (every estimate called safe)", base))
        fsrows.append(rate_ci(se_safe, bad, f"SE says precise (1.96 SE < {se_cut})", base))
        dis = df[f"dis__{m}"].values
        for q in (0.10, 0.25):
            for scheme, key in [("leave-one-mechanism-out", "mech"), ("leave-one-graph-out", "graph")]:
                cut = heldout_cut(dis, se_safe, key, q)
                fsrows.append(rate_ci(se_safe & (dis <= cut), bad,
                                      f"SE precise AND max model disagreement below the (1-{q:.2f}) quantile of the other groups' SE-precise replicates",
                                      dict(base, heldout=scheme)))
            cut = np.quantile(dis[se_safe], 1 - q) if se_safe.any() else np.nan
            fsrows.append(rate_ci(se_safe & (dis <= cut), bad, f"SE precise AND max model disagreement below the (1-{q:.2f}) quantile of the same replicates (in-sample, not held out)",
                                  dict(base, heldout="in-sample")))
    # curvature-bound rule on the fraction map: S_B = (B/2) [(1-qlo)^2 + qhi^2], qlo/qhi = 1%/99% quantile of the realised F
    # (a linear working model fitted by least squares interpolates h at two points inside the support, so the extrapolation error
    # at 1 is at most (B/2)(1-x1)(1-x2) <= (B/2)(1-qlo)^2; at 0 at most (B/2) qhi^2)
    err = df["err__frac"].abs().values
    bad = err > thr
    se_safe = (1.96 * df["se__frac"].values) < se_cut
    SB = 0.5 * ((1 - df.qlo.values) ** 2 + df.qhi.values ** 2)
    Bm = df.mech.map(Btrue).values
    for mult in (1.0, 2.0, 0.5):
        score = mult * Bm * SB
        safe = score < thr
        base = dict(feature_map="frac", thr=thr, heldout="NA")
        fsrows.append(rate_ci(safe, bad, f"curvature-bound rule: B x S < {thr}, B = {mult:g} x true", base))
        fsrows.append(rate_ci(safe & se_safe, bad, f"curvature-bound rule (B = {mult:g} x true) AND SE precise", base))
        for mn in sorted(df.mech.unique()):
            sel = (df.mech == mn).values
            crows.append(dict(thr=thr, B_mult=mult, mech=mn, B=mult * Btrue[mn], n=int(sel.sum()), share_called_safe=safe[sel].mean(),
                              false_safe=(safe & bad)[sel].sum() / max(1, safe[sel].sum()) if safe[sel].sum() else np.nan,
                              mean_score=score[sel].mean(), share_bad=bad[sel].mean()))
fs = pd.DataFrame(fsrows)
fs.to_csv(f"{R}/summary_c5_falsesafe.csv", index=False)
print("\nfalse-safe rates with cell-clustered 95% intervals (primary threshold .25)")
print(fs[(fs.thr == 0.25) & (fs.feature_map.isin(["frac", "count_dm", "count"]))][["feature_map", "rule", "heldout", "n", "frac_of_all", "frac_of_all_lo", "frac_of_all_hi", "false_safe", "false_safe_lo", "false_safe_hi"]].round(3).to_string())
cr = pd.DataFrame(crows)
cr.to_csv(f"{R}/summary_c5_curvature_rule.csv", index=False)
print("\ncurvature-bound rule by mechanism (threshold .25)")
print(cr[cr.thr == 0.25].pivot_table(index="mech", columns="B_mult", values=["share_called_safe", "false_safe", "mean_score"]).round(3).to_string())

# tightness of the bound: S_B x B vs the realised cell bias (mean error of the fraction map over the cell's replicates)
cb = df.groupby(CELL).agg(bias=("err__frac", "mean"), sd=("err__frac", "std"), qlo=("qlo", "mean"), qhi=("qhi", "mean")).reset_index()
cb["B"] = cb.mech.map(Btrue)
cb["bound"] = cb.B * 0.5 * ((1 - cb.qlo) ** 2 + cb.qhi ** 2)
cb["abs_bias"] = cb.bias.abs()
cb["bound_over_abs_bias"] = cb.bound / cb.abs_bias
cb["bound_holds"] = cb.abs_bias <= cb.bound + 2 * cb.sd / np.sqrt(100)
cb.to_csv(f"{R}/summary_c5_bound_tightness.csv", index=False)
print("\nbound tightness (cells with B>0): median bound/|bias|", cb[cb.B > 0].bound_over_abs_bias.median().round(1), "| share of cells where |bias| <= bound (+2 MC SE):",
      cb[cb.B > 0].bound_holds.mean().round(3), "| cells with B=0 and |bias|>.15:", int(((cb.B == 0) & (cb.abs_bias > 0.15)).sum()), "of", int((cb.B == 0).sum()))
print(cb[cb.B > 0].groupby(["mech", "dbar"]).agg(bound=("bound", "median"), abs_bias=("abs_bias", "median")).round(2).to_string())
