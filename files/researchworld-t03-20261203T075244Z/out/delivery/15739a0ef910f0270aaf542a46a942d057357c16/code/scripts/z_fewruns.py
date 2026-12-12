"""E4 add-on: can the noise-normalised top-3 gap be estimated from only r runs?  diagnostics.py computes z_runs from all R=30 runs; here
z is computed from disjoint groups of r runs (r = 3, 5, 10): D_i = |phi_hat_i|_(3) - |phi_hat_i|_(4) for the r runs of a group,
z = mean(D) / sd(D) (ddof=1) -- no reference.  Target: the instance fails the rank criterion (P_run[top-3 == exact] < 0.9 over all 30 runs).
Score = -z, AUC over (instance, group) items of non-tied instances, per (model, explainer, budget) configuration, pooled over model seeds.
Output results/e4_gap_auc_fewruns_{dataset}.csv (columns as e4_gap_auc, plus r_runs; no bootstrap)."""
import argparse, glob, os, re, sys
import numpy as np
import pandas as pd
from scipy.stats import rankdata
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from shapreli.metrics import topk_mask, valid_topk

ap = argparse.ArgumentParser()
ap.add_argument("--dataset", required=True)
ap.add_argument("--cache", default="/hutian/work/cache")
ap.add_argument("--raw", nargs="+", default=["/hutian/work/raw", "/hutian/work/raw_e4"])
ap.add_argument("--out", default="results")
ap.add_argument("--ests", nargs="+", default=["kernel", "permutation", "leverage"])
a = ap.parse_args()
ref = {os.path.basename(f)[len(a.dataset) + 1:-4]: np.load(f)["phi"] for f in glob.glob(f"{a.cache}/{a.dataset}_s*_*.npz")}
files = {}
for f in [g for r_ in a.raw for g in glob.glob(f"{r_}/{a.dataset}_*_m*.npz")]:
    est, m = re.match(rf".*/{a.dataset}_(.+)_m(\d+)\.npz", f).groups()
    files[(est, int(m))] = f


def auc(score, bad):
    n1 = bad.sum()
    n0 = len(bad) - n1
    if n1 == 0 or n0 == 0:
        return np.nan
    r = rankdata(score)
    return (r[bad].sum() - n1 * (n1 + 1) / 2) / (n1 * n0)


rows = []
for (est, m), f in sorted(files.items()):
    if est not in a.ests:
        continue
    z = np.load(f)
    ph, cfgs = z["phi_hat"].astype(float), [str(c) for c in z["configs"]]
    per = {}
    for c, cfg in enumerate(cfgs):
        phi = ref[cfg]
        N, R, d = ph[c].shape
        s = -np.sort(-np.abs(ph[c]), axis=-1)
        D = s[..., 2] - s[..., 3]
        p = (topk_mask(ph[c], 3) == topk_mask(phi, 3)[:, None, :]).all(-1).mean(1)
        per[cfg] = (D, p, valid_topk(phi, 3))
    for model in sorted({k.split("_")[1] for k in per}):
        for r in (3, 5, 10):
            sc, bad = [], []
            for cfg in [k for k in per if k.split("_")[1] == model]:
                D, p, ok = per[cfg]
                G = D.shape[1] // r
                Dg = D[:, :G * r].reshape(len(D), G, r)
                zz = Dg.mean(2) / np.maximum(Dg.std(2, ddof=1), 1e-12)
                sc.append((-zz)[ok].ravel())
                bad.append(np.repeat((p < 0.9)[ok][:, None], G, 1).ravel())
            sc, bad = np.concatenate(sc), np.concatenate(bad)
            rows.append(dict(dataset=a.dataset, model=model, explainer=est, budget=m, r_runs=r, n=len(sc), base_rate=bad.mean(), auc=auc(sc, bad)))
out = pd.DataFrame(rows)
out.to_csv(f"{a.out}/e4_gap_auc_fewruns_{a.dataset}.csv", index=False, float_format="%.5g")
print(out.groupby(["explainer", "r_runs"]).auc.agg(["mean", "min"]).round(3))
