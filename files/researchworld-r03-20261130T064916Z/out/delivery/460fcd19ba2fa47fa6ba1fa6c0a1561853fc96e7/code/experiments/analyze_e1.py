"""Aggregate E1 (and E5 ablations): per-model averages over splits, paired bootstrap over models, Holm for the PREREG primary family.
usage: python3 experiments/analyze_e1.py <block A|E> <out_dir>"""
import sys, glob, os
import numpy as np, pandas as pd

block, out = sys.argv[1], sys.argv[2]; os.makedirs(out, exist_ok=True)
files = sorted(glob.glob(f"/hutian/results/e1_{block}_*.parquet")); files = [f for f in files if "calib" not in f]
D = pd.concat([pd.read_parquet(f) for f in files], ignore_index=True)
print(block, "files", len(files), "splits", D.split.nunique(), "models", D.model.nunique(), "rows", len(D))
rng = np.random.default_rng(0)
METS = ["mse", "mse_raw", "mae", "pairacc", "profcorr"]
# per-model average over splits in which the model was held out
PM = D.groupby(["selector", "method", "k", "model"], as_index=False)[METS].mean()
models = np.sort(PM.model.unique()); nm = len(models); mi = {m: i for i, m in enumerate(models)}
B = 10000; idx = rng.integers(0, nm, size=(B, nm))
wts = np.stack([np.bincount(r, minlength=nm) for r in idx]).astype(float)  # B x nm resample weights


def vec(sel, met, k, col="mse"):
    s = PM[(PM.selector == sel) & (PM.method == met) & (PM.k == k)]
    v = np.full(nm, np.nan); v[[mi[m] for m in s.model]] = s[col].values; return v


def boot(v):
    ok = ~np.isnan(v); w = wts * ok; mu = (w @ np.nan_to_num(v)) / w.sum(1)
    return np.nanmean(v), np.percentile(mu, 2.5), np.percentile(mu, 97.5), 2 * min((mu <= 0).mean(), (mu >= 0).mean())


# --- curves: mean MSE and RMSE per (selector, method, k) with bootstrap CI
rows = []
for (sel, met, k), g in PM.groupby(["selector", "method", "k"]):
    v = vec(sel, met, k); m, lo, hi, _ = boot(v)
    rows.append(dict(selector=sel, method=met, k=k, mse=m, mse_lo=lo, mse_hi=hi, rmse=np.sqrt(m), rmse_lo=np.sqrt(max(lo, 0)), rmse_hi=np.sqrt(hi),
                     rmse_raw=np.sqrt(g.mse_raw.mean()), pairacc=g.pairacc.mean(), profcorr=g.profcorr.mean(), mae=g.mae.mean(), n_models=g.model.nunique()))
curves = pd.DataFrame(rows); curves.to_csv(f"{out}/e1_{block}_curves.csv", index=False)

# --- paired differences vs random (same inference method), all selectors / methods / k
rows = []
for met in PM.method.unique():
    for k in sorted(PM.k.unique()):
        r = vec("random", met, k)
        for sel in PM.selector.unique():
            if sel == "random": continue
            v = vec(sel, met, k)
            if np.isnan(v).all() or np.isnan(r).all(): continue
            d, lo, hi, p = boot(v - r); rows.append(dict(method=met, k=k, selector=sel, diff_mse=d, lo=lo, hi=hi, p=p, rel=d / np.nanmean(r)))
sd = pd.DataFrame(rows)
# --- paired differences between inference methods at random S
rows = []
for k in sorted(PM.k.unique()):
    f = vec("random", "fa", k)
    for met in PM.method.unique():
        if met == "fa": continue
        v = vec("random", met, k)
        if np.isnan(v).all() or np.isnan(f).all(): continue
        d, lo, hi, p = boot(f - v); rows.append(dict(k=k, method=met, fa_minus_method=d, lo=lo, hi=hi, p=p))
md = pd.DataFrame(rows)


def holm(p, alpha=0.05):
    p = np.asarray(p); o = np.argsort(p); m = len(p); rej = np.zeros(m, bool)
    for i, j in enumerate(o):
        if p[j] <= alpha / (m - i): rej[j] = True
        else: break
    adj = np.minimum(1, np.maximum.accumulate([(m - i) * p[j] for i, j in enumerate(o)])); a = np.empty(m); a[o] = adj
    return rej, a

prim1 = sd[(sd.method == "fa") & sd.k.isin([3, 10, 20]) & sd.selector.isin(["aopt", "aopt_comp", "greedy_ridge", "kmedoids", "pivqr"])].copy()
prim2 = md[md.k.isin([3, 10, 20]) & md.method.isin(["ridge", "trees", "knn"])].copy()
allp = pd.concat([prim1.p, prim2.p]); rej, adj = holm(allp.values)
prim1["holm_reject"] = rej[:len(prim1)]; prim1["p_holm"] = adj[:len(prim1)]; prim2["holm_reject"] = rej[len(prim1):]; prim2["p_holm"] = adj[len(prim1):]
sd.to_csv(f"{out}/e1_{block}_sel_vs_random.csv", index=False); md.to_csv(f"{out}/e1_{block}_fa_vs_methods.csv", index=False)
prim1.to_csv(f"{out}/e1_{block}_primary_selectors.csv", index=False); prim2.to_csv(f"{out}/e1_{block}_primary_methods.csv", index=False)
pd.set_option("display.width", 200); pd.set_option("display.max_columns", 30)
print("\nPRIMARY selector vs random (FA inference), MSE diff (negative = better):"); print(prim1.round(4).to_string(index=False))
print("\nPRIMARY FA minus other method at random S (positive = FA worse):"); print(prim2.round(4).to_string(index=False))
print("\nRMSE curves (random S), by method:"); print(curves[curves.selector == "random"].pivot(index="k", columns="method", values="rmse").round(3).to_string())
print("\nRMSE curves (best selectors) FA:"); print(curves[curves.method == "fa"].pivot(index="k", columns="selector", values="rmse").round(3).to_string())
