"""E1 post-hoc additions: (a) paired FA-minus-method contrasts at a chosen selector (default aopt_comp; same bootstrap over held-out
models as analyze_e1.py, so selector=random reproduces e1_<block>_fa_vs_methods.csv); (b) FA nominal-90%/50% interval coverage by k and selector.
usage: python3 experiments/analyze_e1_contrast.py <block A|E> <out_dir> [selector=aopt_comp]"""
import sys, glob, os
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(__file__))
from common import holm

block, out = sys.argv[1], sys.argv[2]; SEL = sys.argv[3] if len(sys.argv) > 3 else "aopt_comp"; os.makedirs(out, exist_ok=True)
files = [f for f in sorted(glob.glob(f"/hutian/results/e1_{block}_*.parquet")) if "calib" not in f]
D = pd.concat([pd.read_parquet(f) for f in files], ignore_index=True)
PM = D.groupby(["selector", "method", "k", "model"], as_index=False)["mse"].mean()
models = np.sort(PM.model.unique()); nm = len(models); mi = {m: i for i, m in enumerate(models)}
rng = np.random.default_rng(0); idx = rng.integers(0, nm, size=(10000, nm))
wts = np.stack([np.bincount(r, minlength=nm) for r in idx]).astype(float)


def vec(sel, met, k):
    s = PM[(PM.selector == sel) & (PM.method == met) & (PM.k == k)]
    v = np.full(nm, np.nan); v[[mi[m] for m in s.model]] = s.mse.values; return v


def boot(v):
    ok = ~np.isnan(v); w = wts * ok; mu = (w @ np.nan_to_num(v)) / w.sum(1)
    return np.nanmean(v), np.percentile(mu, 2.5), np.percentile(mu, 97.5), 2 * min((mu <= 0).mean(), (mu >= 0).mean())


rows = []
for k in sorted(PM.k.unique()):
    f = vec(SEL, "fa", k)
    for met in PM.method.unique():
        if met == "fa": continue
        v = vec(SEL, met, k)
        if np.isnan(v).all() or np.isnan(f).all(): continue
        d, lo, hi, p = boot(f - v); rows.append(dict(k=k, method=met, fa_minus_method=d, lo=lo, hi=hi, p=p, mse_fa=np.nanmean(f), mse_method=np.nanmean(v), n_models=int((~np.isnan(f - v)).sum())))
md = pd.DataFrame(rows)
fam = md.k.isin([3, 10, 20]) & md.method.isin(["ridge", "knn", "trees"])
md["p_holm"] = np.nan; md["holm_reject"] = pd.Series([pd.NA] * len(md), dtype="boolean")
rej, adj = holm(md.p[fam].values); md.loc[fam, "p_holm"] = adj; md.loc[fam, "holm_reject"] = rej
tag = "" if SEL == "random" else "_" + SEL.replace("_", "")
md.to_csv(f"{out}/e1_{block}_fa_vs_methods{tag}.csv", index=False)
print(block, SEL, "models", nm, "files", len(files)); print(md[fam].round(4).to_string(index=False))

# (b) in-distribution FA interval coverage (per-split values from the E1 calibration files)
C = pd.concat([pd.read_parquet(f) for f in sorted(glob.glob(f"/hutian/results/e1_{block}_*_calib.parquet"))], ignore_index=True)
rows = []
for (sel, k), g in C.groupby(["selector", "k"]):
    g = g.sort_values("split"); r = dict(selector=sel, k=k, n_splits=len(g))
    for c in ["cov90", "cov50", "z_rms", "width90"]:
        v = g[c].values; mu = v[np.random.default_rng(1).integers(0, len(v), size=(10000, len(v)))].mean(1)
        r[c] = v.mean(); r[c + "_lo"] = np.percentile(mu, 2.5); r[c + "_hi"] = np.percentile(mu, 97.5)
    rows.append(r)
cov = pd.DataFrame(rows); cov.to_csv(f"{out}/e1_{block}_coverage.csv", index=False)
print(cov[cov.selector.isin(["random", "aopt_comp"])].pivot(index="k", columns="selector", values="cov90").round(3).to_string())
