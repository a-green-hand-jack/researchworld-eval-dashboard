"""E2/E3 summary: sources of run-to-run variation of a Shapley attribution on the same footing.
For each (dataset, model, source) a set of R replicate attribution vectors per instance is compared with itself:
  rel_spread  = sqrt(sum_j var_r(phi_rj)) / ||mean_r phi_r||   (unbiased variance over replicates), per instance
  top3_agree  = fraction of replicate pairs whose top-3 sets (by |phi|) are identical, per instance
Sources:  coalition  (E2c: R estimator runs, one fixed background, budget m),
          background (E2a: exact Shapley under R independent background draws of size b),
          both       (E2b: estimator run (budget m) on each fresh background),
          retrain_boot / retrain_seed (E3: exact Shapley of K retrained models: bootstrap of training set / new seed only).
Output: results/noise_sources.csv (mean and cluster-bootstrap 95% CI over instances)."""
import argparse, glob, os, itertools
import numpy as np
import pandas as pd

ap = argparse.ArgumentParser()
ap.add_argument("--bgnoise", default="/hutian/work/bgnoise")
ap.add_argument("--retrain", default="/hutian/work/retrain")
ap.add_argument("--out", default="results/noise_sources.csv")
ap.add_argument("--B", type=int, default=2000)
a = ap.parse_args()
rng = np.random.default_rng(7)


def top3(phi):  # (..., d) -> sorted index triple encoded as bitmask
    idx = np.argsort(-np.abs(phi), axis=-1)[..., :3]
    return (1 << idx).sum(-1)


def per_instance(phi):  # phi (N, R, d)
    mu = phi.mean(1)
    sd = np.sqrt(phi.var(1, ddof=1).sum(-1))
    rel = sd / np.linalg.norm(mu, axis=-1)
    t = top3(phi)  # (N,R)
    R = t.shape[1]
    pairs = list(itertools.combinations(range(R), 2))
    agree = np.mean([t[:, i] == t[:, j] for i, j in pairs], axis=0)
    return rel, agree


def ci(x):
    n = len(x)
    bs = x[rng.integers(0, n, (a.B, n))].mean(1)
    return np.percentile(bs, [2.5, 97.5])


rows = []


def add(ds, mdl, source, detail, phi):
    rel, ag = per_instance(phi.astype(float))
    lo, hi = ci(rel)
    alo, ahi = ci(ag)
    rows.append(dict(dataset=ds, model=mdl, source=source, detail=detail, n_instances=phi.shape[0], n_replicates=phi.shape[1],
                     rel_spread_mean=rel.mean(), rel_spread_lo=lo, rel_spread_hi=hi, rel_spread_median=np.median(rel),
                     top3_agree_mean=ag.mean(), top3_agree_lo=alo, top3_agree_hi=ahi))


for f in sorted(glob.glob(f"{a.bgnoise}/*.npz")):
    ds, mdl, b = os.path.basename(f)[:-4].rsplit("_", 2)[0], os.path.basename(f)[:-4].split("_")[-2], os.path.basename(f)[:-4].split("_")[-1]
    ds = os.path.basename(f)[:-4][: -len(mdl) - len(b) - 2]
    z = np.load(f)
    add(ds, mdl, "background", f"{b}", z["phi_bg"])
    for k in z.files:
        if k.startswith("both_"):
            add(ds, mdl, "both", f"{b}_{k[5:]}", z[k])
        elif k.startswith("coal_"):
            add(ds, mdl, "coalition", f"{b}_{k[5:]}", z[k])
for f in sorted(glob.glob(f"{a.retrain}/*.npz")):
    s = os.path.basename(f)[:-4]
    ds_mdl, variant = s.rsplit("_", 1)
    mdl = ds_mdl.split("_")[-1]
    ds = ds_mdl[: -len(mdl) - 1]
    z = np.load(f)
    add(ds, mdl, f"retrain_{variant}", f"K={z['phi'].shape[1]}", z["phi"])
df = pd.DataFrame(rows)
os.makedirs(os.path.dirname(a.out) or ".", exist_ok=True)
df.to_csv(a.out, index=False, float_format="%.4f")
print(df.groupby(["dataset", "source"])[["rel_spread_mean", "top3_agree_mean"]].mean().round(3))
